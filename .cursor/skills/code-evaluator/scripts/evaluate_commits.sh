#!/bin/bash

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
echo "   Atomic Commit Evaluation"
echo "==========================================="
echo ""

# Get last 3 commits
commits=$(git log --oneline -3 --pretty=format:"%H|%s")

echo "$commits" | while IFS='|' read -r hash message; do
    echo "Commit: $hash"
    echo "Message: $message"
    
    # Check conventional commit format
    if echo "$message" | grep -qE '^(feat|fix|refactor|test|chore|docs|style|perf|build|ci|revert)(\(.+\))?: .+'; then
        echo -e "   $PASS - Conventional commit format"
    else
        echo -e "   $FAIL - Not conventional commit format"
    fi
    
    # Check file count
    file_count=$(git show --name-only --pretty=format:"" "$hash" | grep -v '^$' | wc -l)
    if [ "$file_count" -le 50 ]; then
        echo -e "   $PASS - File count: $file_count (limit: 50)"
    else
        echo -e "   $WARN - File count: $file_count (limit: 50)"
    fi
    
    # Check if tests pass at this commit
    echo "   Testing commit..."
    git stash -q 2>/dev/null || true
    git checkout -q "$hash" 2>/dev/null
    if cd backend && python -m pytest tests/ -q 2>&1 | grep -q "passed"; then
        echo -e "   $PASS - Tests pass at this commit"
    else
        echo -e "   $FAIL - Tests FAIL at this commit"
    fi
    cd "$PROJECT_ROOT"
    git checkout -q main 2>/dev/null
    git stash pop -q 2>/dev/null || true
    
    echo ""
done

echo "==========================================="
echo "   Commit Evaluation Complete"
echo "==========================================="
