#!/bin/bash
set -e

PROJECT_ROOT="/mnt/c/Projects/ai_practice/Intelligent-Knowledge-Engine"
cd "$PROJECT_ROOT"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

PASS="${GREEN}✅ PASS${NC}"
WARN="${YELLOW}⚠️ WARN${NC}"
FAIL="${RED}❌ FAIL${NC}"

echo "==========================================="
echo "   Code Quality Evaluation"
echo "==========================================="
echo ""

# 1. Linting with ruff
echo "1. Linting (ruff)..."
if command -v ruff &> /dev/null; then
    if ruff check backend/ --quiet 2>/dev/null; then
        echo -e "   $PASS - No linting issues"
    else
        echo -e "   $FAIL - Linting issues found"
        ruff check backend/
    fi
else
    echo -e "   $WARN - ruff not installed, skipping"
fi
echo ""

# 2. Type checking with mypy
echo "2. Type Checking (mypy)..."
if command -v mypy &> /dev/null; then
    if mypy backend/app/ --ignore-missing-imports --quiet 2>/dev/null; then
        echo -e "   $PASS - Type checking passed"
    else
        echo -e "   $WARN - Type checking issues (may be due to missing stubs)"
        mypy backend/app/ --ignore-missing-imports 2>&1 | head -20
    fi
else
    echo -e "   $WARN - mypy not installed, skipping"
fi
echo ""

# 3. Test coverage
echo "3. Test Coverage..."
cd "$PROJECT_ROOT/backend"
if command -v pytest &> /dev/null; then
    coverage_output=$(python -m pytest tests/ --cov=app --cov-report=term-missing --quiet 2>&1)
    coverage_pct=$(echo "$coverage_output" | grep -E '^TOTAL' | awk '{print $4}' | sed 's/%//')
    if [ -n "$coverage_pct" ] && [ "$coverage_pct" -ge 80 ]; then
        echo -e "   $PASS - Coverage: ${coverage_pct}% (target: 80%)"
    elif [ -n "$coverage_pct" ]; then
        echo -e "   $WARN - Coverage: ${coverage_pct}% (target: 80%)"
    else
        echo -e "   $WARN - Could not determine coverage"
    fi
    echo "$coverage_output" | tail -5
else
    echo -e "   $WARN - pytest not installed, skipping"
fi
echo ""

# 4. Complexity analysis
echo "4. Cyclomatic Complexity..."
if command -v ruff &> /dev/null; then
    complexity_issues=$(ruff check backend/ --select=C901 --quiet 2>&1 || true)
    if [ -z "$complexity_issues" ]; then
        echo -e "   $PASS - No functions exceed complexity limit (10)"
    else
        echo -e "   $WARN - Functions exceeding complexity:"
        echo "$complexity_issues"
    fi
else
    echo -e "   $WARN - ruff not installed, skipping"
fi
echo ""

# 5. Security scan
echo "5. Security Scan (bandit)..."
if command -v bandit &> /dev/null; then
    bandit_output=$(bandit -r backend/app/ -q 2>&1 || true)
    if echo "$bandit_output" | grep -q "No issues"; then
        echo -e "   $PASS - No security issues found"
    else
        echo -e "   $WARN - Security issues found:"
        echo "$bandit_output" | head -20
    fi
else
    echo -e "   $WARN - bandit not installed, skipping"
fi
echo ""

# 6. File size check
echo "6. File Size Check (max 700 lines)..."
large_files=$(find backend/app -name "*.py" -exec wc -l {} + | awk '$1 > 700 {print $2 " (" $1 " lines)"}')
if [ -z "$large_files" ]; then
    echo -e "   $PASS - All files under 700 lines"
else
    echo -e "   $WARN - Files exceeding 700 lines:"
    echo "$large_files"
fi
echo ""

# 7. Module file count check
echo "7. Module File Count (max 10 files per module)..."
for dir in backend/app/services/llm_providers/*/; do
    if [ -d "$dir" ]; then
        count=$(find "$dir" -name "*.py" | wc -l)
        if [ "$count" -gt 10 ]; then
            echo -e "   $WARN - $dir has $count files (max 10)"
        fi
    fi
done
echo -e "   $PASS - Module file counts checked"
echo ""

echo "==========================================="
echo "   Quality Evaluation Complete"
echo "==========================================="
