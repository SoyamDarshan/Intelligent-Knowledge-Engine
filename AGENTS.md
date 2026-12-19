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
- `app/services/chunking` strategies import only the standard library and each other. Two exceptions: `registry.py` reads `app.core.settings.chunking`, and `recursive.py` uses `langchain.text_splitter`.
- Only `app/core/settings` reads `os.environ` or `os.getenv`. One known exception: `services/llm_providers/shared/__init__.py` checks provider API keys that way. It is listed with its reason in `ENV_ALLOWLIST` (`backend/tests/architecture/boundary_rules.py`); the suite fails once the exception is no longer needed, so remove the entry when you fix it.

## Configuration

All configuration lives in `backend/app/core/settings/`, one module per concern, exposed as `settings`. Read values as `settings.<group>.<field>`.

| Group | Variables |
|---|---|
| app | `PROJECT_NAME`, `REDIS_URL` |
| vector store | `QDRANT_HOST`, `QDRANT_PORT`, `QDRANT_COLLECTION` |
| embeddings | `EMBEDDING_MODEL`, `EMBEDDING_DIMENSION` |
| chunking | `CHUNKING_STRATEGY`, `CHUNKING_MAX_CHARS`, `CHUNKING_OVERLAP_CHARS` |
| retrieval | `RETRIEVAL_LIMIT`, `RETRIEVAL_SCORE_THRESHOLD`, `RETRIEVAL_EXPAND_SECTION` (reserved, no effect yet) |
| LLM | `DEFAULT_MODEL`, `OLLAMA_BASE_URL`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` |
| book store | `BOOKS_QDRANT_URL`, `BOOKS_OLLAMA_URL`, `BOOKS_COLLECTION`, `BOOKS_DATA_DIR`, `BOOKS_EMBEDDING_MODEL`, `BOOKS_EMBEDDING_DIMENSION`, `BOOKS_PIECE_CHARS`, `BOOKS_SECTION_CHARS`, `BOOKS_RESULT_CHARS`, `BOOKS_MIN_SIMILARITY`, `BOOKS_BATCH_SIZE` |

- To add a setting: add a field to the right module (or a new module and a field on `Settings` in `__init__.py`), give it a default that keeps current behaviour, add validation limits, add the variable to the table above, and add tests in `backend/tests/settings/`.
- Existing variable names are the deployment contract (docker-compose, `.env`). Do not rename them without a migration note.
- Values are validated when the app starts, but a misspelt variable name is silently ignored.
- Changing `EMBEDDING_MODEL` changes the vector size, so it needs a new Qdrant collection.

## Chunking

Strategies live in `backend/app/services/chunking/` and are chosen by `CHUNKING_STRATEGY`:

- `recursive` (default): LangChain's recursive splitter; the same chunks uploads produced before chunking was configurable.
- `fixed`: plain character windows, a simple baseline.
- `section`: splits Markdown at headings and packs whole sentences; code fences and tables are never split.

To add a strategy:

1. Add a module in `app/services/chunking/` with a class taking `(max_chars, overlap_chars)` and a `chunk(document) -> list[Chunk]` method. Standard library only.
2. Register it in `registry.py` and add its name to `ChunkingStrategy` in `app/core/settings/chunking.py`. A test fails if the two disagree.
3. Add tests in `backend/tests/services/chunking/`. The contract test in `test_chunk_registry.py` runs for every registered name automatically.
4. Document it in the list above.

Every chunk carries `section_id` (`<source>:p<page>:s<ordinal>`), `heading` and `chunk_index`. Ingestion stores them in the vector payload and derives point ids from them, so changing the id format means re-ingesting. Re-ingesting a source replaces its chunks.

## Book store

`python backend/ike.py ingest|search|books|remove|update|figures|page-image` loads books and searches them; code in `app/services/bookstore/` and `app/cli/`. Its output is a contract with Study Coach: `docs/book-store.md`. It has its own Qdrant collection and keeps the text in `books.db` under `BOOKS_DATA_DIR`, with a copy of the vectors so a lost Qdrant volume needs no re-embedding. Figure descriptions
(`app/services/bookstore/figures/`) are pieces with a negative position: search uses them to
find a page and returns that page's own text. Changing its model, piece size or text extraction means loading every book again.

## Testing

Run from `backend/`:

- `pytest -q` (settings are in `pytest.ini` only; a `[tool.pytest.ini_options]` block in `pyproject.toml` would be ignored)
- `ruff check .` and `ruff format --check .`
- `mypy app --ignore-missing-imports --explicit-package-bases` (it reports 8 known errors in `chat.py`, `ingest.py` and `llm_providers/shared` at the time of writing; do not add new ones)

Rules:

- Unit tests must not need Qdrant, Ollama or the network. Use fakes (see `tests/services/ingestion/conftest.py`).
- Tests mirror the source layout, and test file names must be unique across the tree because test folders have no `__init__.py`.
- When behaviour changes, change its test in the same commit and say so in the commit message. `test_ingest_characterization.py` pins existing ingestion behaviour.

## Working Agreements for Agents

- Edit freely: `backend/app/`, `backend/tests/`, and this file.
- Ask first: dependency or version changes (`requirements.txt`, `pyproject.toml`), `docker-compose.yml`, Dockerfiles, `frontend/`, CI or pre-commit configuration, environment variable names, public endpoint paths or response shapes, and Qdrant payload field names or the point id format (which need a re-ingest).
- Never: commit `.env` files or secrets, skip hooks (`--no-verify`), push or force-push unless asked, or rewrite history.
- Commits: `type(scope): outcome`, subject at most 72 characters, a body covering the behaviour change, the problem and the approach. One logical change per commit, together with its tests.

## Retrieval eval

Run `python -m evals.run` (and `--mode vector`) from `backend/` before and after changing the
embedding model, its prompts, piece or section sizes, text extraction or ranking. It needs the
real books loaded, Qdrant and Ollama, and compares with `backend/evals/baseline-<mode>.json`;
`--save` replaces the baseline. The `figure` questions ask about a diagram on one page; they
measure finding that page, not whether a description of the diagram is right. To try a change
that needs re-embedding, set `BOOKS_COLLECTION`
and `BOOKS_DATA_DIR` to new values, `ingest` there, and run the eval with the same values, so
the working store is not touched. The prompts are `_FORMATS` in
`app/services/bookstore/vectors.py`; a changed document format needs a new store.
