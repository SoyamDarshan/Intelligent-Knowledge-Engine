# Book store: commands, output and exit codes

Study Coach depends on this file. Change it only together with the code.

## Running

Run with the Python of `backend/.venv` (it holds the packages). Needs Ollama with `embeddinggemma` (for `ingest` and `search`) and a Qdrant server at
`http://localhost:6333`. Python 3.12 or later, on Windows or Linux x86-64 (see `environments` in `backend/pyproject.toml`).

```
python <repo>/backend/ike.py ingest <folder>...
python <repo>/backend/ike.py search "<topic>" [--limit 1-10] [--book <part of name>] [--around N] [--mode hybrid|vector]
python <repo>/backend/ike.py books
python <repo>/backend/ike.py remove "<book name or full path>"
python <repo>/backend/ike.py update "<book name or full path>" <new file>
python <repo>/backend/ike.py figures [--book "<name or full path>"] [--model <vision model>]
python <repo>/backend/ike.py page-image "<book name or full path>" <page>
```

`figures` also takes `--redo-pages 5,7,9-12` (with `--book`), `--redo-old-prompt`, `--redo-no-figure` and
`--backfill-only`; see "Figure records" below.

stdout is one JSON value in UTF-8. Progress and error messages go to stderr. A `.env` file in
the current folder is read, as everywhere in the engine.

## Setup

The packages are pinned in `backend/uv.lock`. From `backend/`:

```
uv sync
ollama pull embeddinggemma
ollama pull qwen3.5:9b      # only for `figures`
docker compose up -d qdrant
```

PyMuPDF is licensed AGPL; revisit that before distributing the engine or serving it to others.

## Exit codes

| Code | Meaning | stdout |
|---|---|---|
| 0 | Done. An empty list is a real result. | JSON |
| 1 | `ingest`: some files failed. `update`: the old book was kept. | JSON report |
| 2 | Wrong arguments, a missing folder or file, or no single book of that name. | empty |
| 3 | Store unusable: Qdrant or Ollama down, model missing, nothing loaded, or an unexpected error. | empty |

A caller must treat any code other than 0 from `search` or `books` as "no books", never as
"nothing found".

## `search`

A list, best first, `[]` when nothing matches:

```json
[{"book": "Designing Data-Intensive Applications", "year": 2017, "page": 41, "page_end": 43,
  "score": 0.03227, "text": "...", "figure_page": null}]
```

| Field | Type | Meaning |
|---|---|---|
| `book` | string | File name without extension |
| `year` | integer or null | Copyright year read from the book or its file name; may be wrong |
| `page` | integer | PDF page where `text` starts, counted from 1 (not the printed number) |
| `page_end` | integer | PDF page where `text` ends; a quote may be on any page in the range |
| `score` | number | Rank fusion score; only for ordering, not comparable between queries |
| `text` | string | A section, or the matching part of a long one |
| `figure_page` | integer or null | A figure on this PDF page matched. `text` is the page's own text, not a description of the figure: get the picture with `page-image` and read it |

Default `--limit` is 5, at most 10. Fewer results come back when the total text would pass
`BOOKS_RESULT_CHARS` (16000). Without `--book`, at most 2 results come from one book.
`--book` matches part of a book name, ignoring case. `--around N` adds N small pieces on each side.

When no passage reaches a similarity of `BOOKS_MIN_SIMILARITY` (0.4) the result is `[]`,
even if some words match.

## `books`

```json
[{"book": "name", "year": null, "pages": 300, "passages": 812}]
```

`passages` counts the small indexed pieces. Figure descriptions are counted too. A book with `0` had no extractable text.

## `ingest`

```json
{"loaded": ["name"], "skipped": ["name"], "without_text": ["name"],
 "failed": [{"file": "full path", "error": "why"}], "passages_added": 812,
 "missing_files": [{"book": "name", "file": "full path it was loaded from"}]}
```

`without_text` includes books whose fonts extract as unreadable symbols. Unchanged files are `skipped`; a changed file replaces its passages. `without_text` is listed on
every run. A failed file is retried on the next run.

`missing_files` lists every loaded book whose file is gone, whichever folders were given. They
stay searchable until removed with `remove`; nothing is deleted automatically, because an
unplugged drive looks the same as a deleted file. It does not change the exit code.

## `remove`

```json
{"removed": "name", "passages_removed": 812}
```

Deletes the book's text, keywords and vectors, compacts `books.db`, and leaves Qdrant to purge
the deleted vectors in the background (also after a file is replaced). The file is not touched, so a later `ingest` of
its folder loads (and embeds) it again; move or delete the file to keep it out.

## `update`

The `ingest` report plus `"removed": "old name"`, or `null` when the old book was kept: the new
file failed, had no text, or is the same book. The new file is loaded before the old one goes.
For a file changed in place, plain `ingest` is enough.

## `figures`

```json
{"described": 12, "no_figure": 1, "failed": [], "missing_files": []}
```

Looks at each PDF page that seems to hold a figure, has a local vision model describe it, and
indexes the description so `search` can find the page. Each page is looked at once; run it
again after loading books, and it continues where it stopped. About 2 seconds a page on a
12 GB graphics card. Descriptions get some connections wrong, so no command returns them.
`failed` items have `file`, `page` and `error`, are retried next run, and give exit code 1.

## `page-image`

```json
{"book": "name", "page": 41, "image": "full path of a PNG"}
```

Saves that PDF page under `BOOKS_DATA_DIR/pages`. Exit code 2 for an unknown book, a page
out of range, a missing file or a book that is not a PDF. Needs neither Ollama nor Qdrant.

## Figure records

Added alongside the commands above; nothing documented earlier changes. `search` and `page-image`
output is exactly as described, and `search` still never returns a description.

`books.db` has a table `figures`, created when the store is opened (an old store gets it with no
migration). It has one row per page the `figures` command judged: `status` (`described`,
`no_figure` or `failed`), `reason`, the visual description, the words printed on the picture, the
printed caption and number, the nearby text kept apart as `context` (never searched), the model, the
prompt version, the render DPI, the time, and `piece_id`, the row in `pieces` that `search` uses.
`idx` is 0 and `bbox` is empty: a row is a whole page for now. A described row has a piece, a
`no_figure` or `failed` row has none.

**Old stores.** The first `figures` run (or `figures --backfill-only`, which needs neither Ollama
nor Qdrant) writes one legacy row per existing description (prompt version `v1`, model empty) and
per page already judged no figure. It calls no model and changes neither `pieces` nor Qdrant, and a
second run writes nothing. `figures` output gains `backfilled` (legacy rows written) and `redone`
(pages looked at again).

**Verdict.** Only the exact answer `NONE` means no figure. An answer that starts with it or has it
in capitals elsewhere is stored as `failed` with a reason, not as a description, and is retried on
the next run (exit code 1, as for any failed page).

**Redo.** Redoing a page replaces its description in `books.db` and Qdrant; if the new answer is
`failed`, the old description stays. `--redo-pages` takes PDF pages and needs `--book`;
`--redo-old-prompt` takes every described page whose prompt version is not the current one (`v2`);
`--redo-no-figure` takes every page judged no figure. With any redo option only those pages are
looked at. A description is saved before it is embedded, so a failed embedding loses nothing: the
next run embeds it without calling the model.

**Changed books.** `ingest` of a changed file, and `update`, still start the new book without its
figure records (as they always did with its descriptions). The JSON output of `ingest` and `update`
now has `figure_records_dropped`, `{"book": records lost}`, only when something was lost.

**Prompt version 3 (the book's text goes with the image).** `v3` is selectable beside `v1` and `v2`
(`current` stays `v2`). For each page `figures/context.py` collects the page's own text plus
sentences naming the same figure number on the two pages either side (`figure-numbers`), or
sentences such as "the drawing above" or "the sketch on page N" (`pointer-phrases`), or, with
neither, the nearest text before and after (`nearby-text`). The book text is capped at 3200
characters. A page with fewer than 15 usable words, or mostly non-words (a noisy scan), gets no text
and is described with `v2`; the row says so in `reason`. v3 answers `SEEN` (the picture alone) and
`BOOK SAYS` (marked in the stored description as "The book text says"). If v3 answers `NONE`, the
page is asked again with `v2`, so a page counts as no figure only when both agree. The row keeps
`given_text` (what the model was told) and `text_source` (JSON: case, PDF pages, usable words,
whether it was cut). `evals/figure_pages_v3_comparison.md` has the 29-page comparison.

## Figure records, version 4 (the current prompt)

Nothing depends on a small model describing a picture well. A record holds:

- **Pointing text**, stored exactly (white space made single) in table `figure_text`, each piece
  with its PDF page and kind: `caption` (a sentence of the page that starts "Figure N"),
  `names-the-figure` (a sentence on the page or up to two pages either side that names the same
  figure number, or points by phrase: "the drawing above", "the sketch on page N"), and
  `nearby text` (the page's own text, and the last and first 600 characters of the pages
  around it). A "drawing above" on a neighbouring page may point at that page's drawing: the page
  number is there for the reader to judge. Flags: `no_pointing_text` (no caption and no sentence
  names the figure) and `noisy_text` (the text is mostly not words, a poor scan).
- **The picture**, saved under `<data dir>/figures/<book id>/`: `p0012.png` (the page; for a scan
  its own box) and `p0012_1.png`, `_2.png`... (crops, reading order) only where the PDF itself
  gives two or more separate pictures, with no other image over 1.5% of the page, no vector
  drawing and no overlap. Otherwise `crop_note` says why the whole page was kept ("a scanned page
  is one image" and so on). A wrong crop is worse than none. Removing a book removes its folder.
- **A label**, the only thing the model writes (prompt `v4`): number of pictures, kinds, figure
  number and the words printed on the pictures, copied. It is always marked "label for finding the
  page, not evidence". The model is told not to describe what the pictures show.
- Beside these, the old description columns stay as they were. The migration (`ALTER TABLE ...`
  for each new column) can be run again.

The embedded text of a figure is the caption and naming sentences plus the label (the page's own
words only when there is nothing else, cut at 800 characters). A figure hit in `search` has a
`figure` key (book, `pdf_page`, `printed_page`, `pointing_text`, `image`, `crops`, `label`, `flags`);
hits that are not figures are unchanged.

### `figure --book NAME --page N`

Prints the record of one PDF page (the same fields; `old_description` appears when an older
description is still stored). Exit 2 with `no figure record for page N of <book>; pages with
records: ...` when the page has none. `--book` (here and in `search`) answers `no book matches
'<name>'; close names: ...` instead of an empty result.

`figures --prompt v4` (the default) builds records; `--prompt v2` or `v3` keep the old behaviour.
`evals/figure_records_run.py` builds records for the 29 pages without touching `books.db`; its
output holds book text and goes outside the repository.
