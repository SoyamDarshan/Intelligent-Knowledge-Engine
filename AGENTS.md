## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

For any codebase task, apply the global Codex `graphify-first` skill first: if `graphify-out/graph.json` is missing, map the repo; if it already exists, run `graphify update .`.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Before any plan or implementation, walk the graph for the feature area: reuse existing modules/services/patterns, place new code in the community that already owns the concern, and avoid new coupling that bypasses established layers. Prefer extending shared nodes over parallel implementations.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- Never commit `graphify-out/`. It is gitignored by default. Do not `git add` or force-add anything under that directory.

## Code Structure Guidelines

### File Size Limit
 - **Max 700 lines per file** — If a file exceeds 700 lines, split it into smaller, focused modules.
 - Prefer vertical slicing (by feature/responsibility) over horizontal (by type).
 - Each file should have a single, clear purpose.

### Module File Count Threshold
 - **Max 10 files per module/directory** — If a directory contains more than 10 files, evaluate whether to:
   1. Create submodules (subdirectories) grouped by domain/concern
   2. Consolidate related files into larger, cohesive modules
   3. Extract shared utilities to a common package
 - This applies to both source code and test directories.
 - Example: `llm_providers/` with 4 providers × 4 files each = 16 files → consider submodules per provider (already done) or a `shared/` subpackage for base classes.

### Enforcement
 - Run `wc -l` on changed files during PR review
 - Use `find <dir> -name "*.py" | wc -l` to count files per module
 - Prefer proactive refactoring over reactive fixes
 - These two limits are also enforced by the test suite (`backend/tests/architecture/`), not only in review.

## Architecture Boundaries

Enforced by `backend/tests/architecture/`. If you change a rule here, change the test in the same commit; a test checks that the numbers in this file match the code.

Dependencies point one way: `app/api` -> `app/services` -> `app/core/settings`.

- `app/core/settings` imports nothing else from `app` (only the standard library, pydantic and pydantic-settings).
- `app/services` never imports `app/api`.
- `app/api` never imports `qdrant_client`, `litellm` or `langchain*` directly; it goes through a service.
- There is one retrieval engine, the book store (`app/services/bookstore/`). The command line (`app/cli`) and the web app (`app/api`, through `bookstore/library.py`) both use it, so an upload and `ike.py ingest` load a file the same way. Do not add a second ingestion or vector-store path.
- Only `app/core/settings` reads `os.environ` or `os.getenv`. One known exception: `services/llm_providers/shared/__init__.py` checks provider API keys that way. It is listed with its reason in `ENV_ALLOWLIST` (`backend/tests/architecture/boundary_rules.py`); the suite fails once the exception is no longer needed, so remove the entry when you fix it.

## Configuration

All configuration lives in `backend/app/core/settings/`, one module per concern, exposed as `settings`. Read values as `settings.<group>.<field>`.

| Group | Variables |
|---|---|
| app | `PROJECT_NAME`, `REDIS_URL` (nothing reads `REDIS_URL` since the old pipeline went) |
| LLM | `DEFAULT_MODEL`, `OLLAMA_BASE_URL`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` (all but the last are for chat only, and the last is for the answer test; `DEFAULT_MODEL` is the Ollama model, default `qwen3.5:9b`; `OLLAMA_BASE_URL` defaults to the Ollama on the same machine) |
| book store | `BOOKS_QDRANT_URL`, `BOOKS_OLLAMA_URL`, `BOOKS_COLLECTION`, `BOOKS_DATA_DIR`, `BOOKS_EMBEDDING_MODEL`, `BOOKS_EMBEDDING_DIMENSION`, `BOOKS_PIECE_CHARS`, `BOOKS_SECTION_CHARS`, `BOOKS_RESULT_CHARS`, `BOOKS_MIN_SIMILARITY`, `BOOKS_BATCH_SIZE` |

- To add a setting: add a field to the right module (or a new module and a field on `Settings` in `__init__.py`), give it a default that keeps current behaviour, add validation limits, add the variable to the table above, and add tests in `backend/tests/settings/`.
- Existing variable names are the deployment contract (docker-compose, `.env`). Do not rename them without a migration note.
- Values are validated when the app starts, but a misspelt variable name is silently ignored.
- Changing `BOOKS_EMBEDDING_MODEL` changes the vectors, so it needs a new store (see Retrieval eval).
- The `QDRANT_*`, `EMBEDDING_*`, `CHUNKING_*` and `RETRIEVAL_*` variables were removed with the old upload pipeline on 2026-12-18; they are ignored if still set.

## Book store

`python backend/ike.py ingest|search|books|remove|update|figures|page-image|check-quotes|install-skill` loads books and searches them; code in `app/services/bookstore/` and `app/cli/`. Its output is a contract with Study Coach: `docs/book-store.md`. It has its own Qdrant collection and keeps the text in `books.db` under `BOOKS_DATA_DIR`, with a copy of the vectors so a lost Qdrant volume needs no re-embedding. Figure descriptions
(`app/services/bookstore/figures/`) are pieces with a negative position: search uses them to
find a page and returns that page's own text. Changing its model, piece size or text extraction means loading every book again.

`check-quotes <file.md>` compares the footnotes of an explanation with the stored book text (`app/services/explanations/`). `install-skill` copies `skills/ike-explain/` to `~/.claude/skills/`; run it again after changing those files.

The web app uses the same store through `app/services/bookstore/library.py`. `/api/chat` answers
from `search` results and returns them in the `X-Sources` header, numbered as the answer cites
them. A follow-up question is first rewritten by the chat model so that it stands on its own
(`app/services/follow_up.py`); when that changes it, `X-Searched-For` holds what was searched. The
model gets the last three turns. `/api/ingest` saves an upload in `BOOKS_DATA_DIR/uploads/` and loads it as a background job
(`GET /api/ingest/<job_id>` gives its status); uploads load one at a time and jobs live in memory only.

## Testing

Run from `backend/`, after `uv sync` (packages are pinned in `uv.lock`; add one with `uv add`):

- `uv run pytest -q` (settings are in `pytest.ini` only; a `[tool.pytest.ini_options]` block in `pyproject.toml` would be ignored)
- `uv run ruff check .` and `uv run ruff format --check .`
- `uv run mypy app --ignore-missing-imports --explicit-package-bases` (it reports 4 known errors in `llm_providers/shared` at the time of writing; do not add new ones)

Rules:

- Unit tests must not need Qdrant, Ollama or the network. Use fakes (see `tests/book_fakes.py`).
- Tests mirror the source layout, and test file names must be unique across the tree because test folders have no `__init__.py`.
- When behaviour changes, change its test in the same commit and say so in the commit message.

## Working Agreements for Agents

- Edit freely: `backend/app/`, `backend/tests/`, and this file.
- Ask first: dependency or version changes (`pyproject.toml`, `uv.lock`), `docker-compose.yml`, Dockerfiles, `frontend/`, CI or pre-commit configuration, environment variable names, public endpoint paths or response shapes, and Qdrant payload field names or the point id format (which need a re-ingest).
- Never: commit `.env` files or secrets, skip hooks (`--no-verify`), push or force-push unless asked, or rewrite history.
- Commits: `type(scope): outcome`, subject at most 72 characters, a body covering the behaviour change, the problem and the approach. One logical change per commit, together with its tests.

## Retrieval eval

Run `uv run python -m evals.run` (and `--mode vector`) from `backend/` before and after changing the
embedding model, its prompts, piece or section sizes, text extraction or ranking. It needs the
real books loaded, Qdrant and Ollama, and compares with `backend/evals/baseline-<mode>.json`;
`--save` replaces the baseline. The `figure` questions ask about a diagram on one page; they
measure finding that page, not whether a description of the diagram is right. To try a change
that needs re-embedding, set `BOOKS_COLLECTION`
and `BOOKS_DATA_DIR` to new values, `ingest` there, and run the eval with the same values, so
the working store is not touched. The prompts are `_FORMATS` in
`app/services/bookstore/vectors.py`; a changed document format needs a new store.

### Answer test

`evals.run` above scores finding the page; `evals.answers` scores the written answer. From `backend/`,
with the books loaded and Qdrant and Ollama running:

```
uv run python -m evals.answers --model ollama/qwen3.5:9b --model openrouter/<id> --judge openrouter/<id> --limit 2
```

- Every model is asked for a fixed JSON shape, which Ollama enforces. All answers come first, then all marks, so a local model is loaded once.
- Answer keys: `BOOKS_DATA_DIR/answer-eval/keys.md`, a `## question` line then `- point` lines. When a question has one, the judge marks correctness against it. Drafts need the owner's correction. After editing a key, delete `records.jsonl` (or change `--judge`) to have answers marked again.
- `--model` (repeatable) is a model under test; `--judge` marks the answers and must not be one of them. Ids are LiteLLM's, and must start with `ollama/` or `openrouter/`.
- `openrouter/` models need `OPENROUTER_API_KEY` in `backend/.env` of the checkout you run from (a git worktree has its own). The passages (book text) are sent to them, with `data_collection` set to `deny`; `--pin MODEL=PROVIDER` also fixes the provider. These calls cost money, so try `--limit` (first N questions of each group) before a full run.
- Records, `report.txt` and `review.md` are written to `BOOKS_DATA_DIR/answer-eval/`. They hold book text: never commit them; only the scores may be committed.
- A stopped run resumes. Failed calls are retried; an answer already saved is only re-judged, also after changing `--judge`. Delete `records.jsonl` to start over, which is needed after changing the prompts, search or the books. `--report-only` rebuilds the report without asking anything.
- A `review.md` that differs is never overwritten: the new sheet is `review-2.md`, and so on. Check 20 marks by hand before believing the numbers.
- Ollama cloud models (a tag ending in `cloud`) are refused: they would send the book text off the machine.
- `trusted` is the share of answers marked correct with every quote found and every claim supported; failed and unjudged answers count against it. `cost` is the tested model's, `judge_cost` the judge's.
- Only 85 questions have reference pages, a small sample: a measured 95% still means roughly 88-98%.
- Changing `--judge` pays for judging every saved answer again. A judge reply that cannot be read is left unjudged and is not retried.
