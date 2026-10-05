---
name: code-evaluator
description: Evaluate code changes for refactoring opportunities and improvements. Checks against project guidelines (file size limits, module structure, naming conventions) and identifies code quality issues. Use when reviewing recent changes, before commits, or when asked to evaluate code quality.
---

# Code Evaluator

## Purpose

This skill analyzes code changes in the repository and evaluates them for:
- Compliance with project structure guidelines (AGENTS.md)
- Refactoring opportunities
- Code quality improvements
- Potential bugs or anti-patterns

## When to Use

- After making significant code changes
- Before committing or creating a PR
- When asked "evaluate this code" or "review my changes"
- Periodic code quality audits

## Evaluation Criteria

### 1. File Size Limits (AGENTS.md)
- **Max 700 lines per file** — Flag files exceeding this limit
- Suggest vertical slicing (by feature/responsibility) over horizontal
- Each file should have a single, clear purpose

### 2. Module File Count (AGENTS.md)
- **Max 10 files per module/directory** — Flag directories with >10 files
- Suggest: submodules by domain, consolidate related files, or extract shared utilities

### 3. Code Quality Checks
- **Single Responsibility**: Classes/functions do one thing well
- **DRY**: No duplicated logic across files
- **Coupling**: Low coupling, high cohesion
- **Naming**: Clear, consistent naming conventions
- **Error Handling**: Proper exception handling, not bare except
- **Type Hints**: Consistent type annotations

### 4. Architecture Patterns
- **Layer separation**: Business logic separate from infrastructure
- **Dependency direction**: Dependencies point inward (domain → infrastructure)
- **Shared code**: Reuse existing modules/services over parallel implementations
- **Factory/Registry patterns**: Used appropriately for provider/plugin systems

### 5. Test Coverage
- Tests exist for new functionality
- Tests follow project conventions (pytest, fixtures in conftest.py)
- Edge cases covered

## Workflow

### Step 1: Identify Changed Files
```bash
# Get recently modified files
git diff --name-only HEAD~5..HEAD
# Or check working tree changes
git status --short
```

### Step 2: Analyze Each File
For each changed file:
1. Count lines (`wc -l`)
2. Check module directory file count (`find <dir> -name "*.py" | wc -l`)
3. Read file content for quality analysis
4. Check for TODO/FIXME comments

### Step 3: Cross-File Analysis
- Check for duplicate code across changed files
- Verify imports follow project conventions
- Ensure new code integrates with existing patterns

### Step 4: Generate Report
Output structured report with:
- 🔴 **Critical**: Must fix (violates guidelines, potential bugs)
- 🟡 **Warning**: Should fix (code quality, maintainability)
- 🟢 **Suggestion**: Consider improving (nice-to-have)
- ✅ **Pass**: Meets all criteria

## Output Format

```markdown
## Code Evaluation Report

### File: path/to/file.py
- Lines: 850 (exceeds 700 limit) 🔴
- Module file count: 12 (exceeds 10 limit) 🟡
- Issues found:
  - [🔴] File exceeds 700 lines — split into smaller modules
  - [🟡] Duplicate validation logic in lines 45-60 and 200-215
  - [🟢] Consider extracting shared logic to utils/

### Module: path/to/module/
- File count: 12 (exceeds 10 limit) 🟡
- Recommendation: Create submodules by domain

### Summary
- Critical: 1
- Warnings: 2
- Suggestions: 1
- Files reviewed: 5
```

## Examples

### Example 1: Evaluate recent changes
```
User: "Evaluate my recent changes"
Agent: Runs git diff, analyzes each changed file, outputs report
```

### Example 2: Evaluate specific file
```
User: "Check if backend/app/services/llm.py needs refactoring"
Agent: Analyzes that specific file against criteria
```

### Example 3: Pre-commit check
```
User: "Pre-commit review"
Agent: Analyzes all staged/unstaged changes
```

## Project-Specific Context

This project (Intelligent-Knowledge-Engine) has:
- **Backend**: FastAPI with LiteLLM for LLM providers
- **Structure**: `backend/app/services/llm_providers/shared/` for shared code
- **Config**: Pydantic Settings in `backend/app/core/config.py`
- **Tests**: pytest with fixtures in `backend/tests/conftest.py`
- **Guidelines**: AGENTS.md with 700-line file limit, 10-file module limit

## Helper Commands

```bash
# Count lines in a file
wc -l path/to/file.py

# Count Python files in a module
find backend/app/services/llm_providers -name "*.py" | wc -l

# Find files > 700 lines
find backend -name "*.py" -exec wc -l {} + | awk '$1 > 700'

# Find modules with > 10 files
for d in backend/app/*/; do count=$(find "$d" -name "*.py" | wc -l); if [ $count -gt 10 ]; then echo "$d: $count files"; fi; done
```
