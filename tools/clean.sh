#!/bin/sh
# Remove temporary files, caches and intermediate builds.
cd "$(dirname "$0")/.." || exit 1
find . -path ./.git -prune -o -type d \( -name __pycache__ -o -name .cache -o -name tmp -o -name build -o -name .pytest_cache \) -print -exec rm -rf {} + 2>/dev/null
find . -path ./.git -prune -o -type f \( -name '*.tmp' -o -name '*.bak' -o -name '*.orig' -o -name '*.pyc' -o -name '.DS_Store' -o -name '~$*' \) -print -delete 2>/dev/null
exit 0
