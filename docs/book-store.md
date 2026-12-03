# Book store: commands, output and exit codes

Study Coach depends on this file. Change it only together with the code.

## Running

Run with the Python of `backend/.venv` (it holds the packages). Needs Ollama with `embeddinggemma` (for `ingest` and `search`) and a Qdrant server at
`http://localhost:6333`. Python 3.11 or later.

```
python <repo>/backend/ike.py ingest <folder>...
python <repo>/backend/ike.py search "<topic>" [--limit 1-10] [--book <part of name>] [--around N] [--mode hybrid|vector]
python <repo>/backend/ike.py books
python <repo>/backend/ike.py remove "<book name or full path>"
python <repo>/backend/ike.py update "<book name or full path>" <new file>
python <repo>/backend/ike.py figures [--book "<name or full path>"] [--model <vision model>]
python <repo>/backend/ike.py page-image "<book name or full path>" <page>
```

stdout is one JSON value in UTF-8. Progress and error messages go to stderr. A `.env` file in
the current folder is read, as everywhere in the engine.

## Setup

`requirements.txt` as a whole does not resolve today, and its `pydantic==2.5.3` fails on
Python 3.12.4 or later. The commands need only these, from `backend/`:

```
uv venv .venv
uv pip install -p .venv pymupdf==2.2 qdrant-client==1.7.0 httpx==0.26.0 pydantic==2.7.4 pydantic-settings==2.1.0 langchain==0.1.0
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
