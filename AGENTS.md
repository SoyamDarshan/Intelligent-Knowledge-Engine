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
