#!/usr/bin/env bash
# Run the pinned hook entry points directly in the installed CI environment.
set -euo pipefail
mapfile -d '' files < <(git diff --cached --name-only --diff-filter=ACMR -z -- . ':!dev/log/**')
if (("${#files[@]}")); then
  trailing-whitespace-fixer "${files[@]}"
  end-of-file-fixer "${files[@]}"
  check-added-large-files "${files[@]}"
  check-merge-conflict "${files[@]}"
  mixed-line-ending --fix=lf "${files[@]}"
  for file in "${files[@]}"; do
    case "$file" in
      *.yaml|*.yml) check-yaml "$file" ;;
      *.json) check-json "$file" ;;
    esac
  done
fi
git ls-files -z '*.cpp' '*.hpp' '*.h' '*.c' ':!docs/case-studies/**' ':!dev/log/**' |
  xargs -0 -r clang-format --dry-run -Werror
pre-commit validate-config
python3 scripts/check_file_size.py
git diff --cached --check
python3 -m pytest -q scripts/tests
