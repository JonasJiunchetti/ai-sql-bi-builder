#!/usr/bin/env bash
# PostToolUse hook (Edit|Write|MultiEdit): after Claude edits a file under apps/api or apps/web,
# run that side's format check, lint, typecheck and the tests nearest to the file, inside the
# side's container (docs/foundations.md §2: no host toolchains). On failure it prints the output
# and exits 2, so Claude sees it and has to fix the file before moving on.
#
# The checks run in the git tree that holds the edited file, so a worktree uses its own stack.
# If the service is not running, a one-off container is used, like bin/dev does.
set -uo pipefail

file=$(jq -r '.tool_input.file_path // .tool_response.filePath // empty')
[[ -n "$file" && -f "$file" ]] || exit 0

root=$(git -C "$(dirname "$file")" rev-parse --show-toplevel 2>/dev/null) || exit 0
rel=${file#"$root"/}

case "$rel" in
  apps/api/*.py) side=api ;;
  apps/web/*.ts | apps/web/*.tsx | apps/web/*.js | apps/web/*.jsx | apps/web/*.css) side=web ;;
  *) exit 0 ;;
esac
in_side=${rel#apps/"$side"/}

if [[ ! -f "$root/.env" ]]; then
  echo "post-edit-check: $root has no .env, so the $side checks did not run (copy .env.example)." >&2
  exit 0
fi

# Nearest tests: the file itself when it is a test, else the tests of its module or feature.
tests=()
if [[ $side == api ]]; then
  case "$in_side" in
    tests/*/test_*.py) tests=("$in_side") ;;
    src/bibuilder/modules/*)
      mod=${in_side#src/bibuilder/modules/}
      mod=${mod%%/*}
      stem=${mod%s}
      for t in "$root"/apps/api/tests/{api,unit}/test_"$stem"*.py; do
        [[ -f "$t" ]] && tests+=("${t#"$root"/apps/api/}")
      done
      ;;
    src/bibuilder/core/*.py)
      name=$(basename "$in_side" .py)
      for t in "$root"/apps/api/tests/unit/test_"$name"*.py; do
        [[ -f "$t" ]] && tests+=("${t#"$root"/apps/api/}")
      done
      ;;
  esac
  # The pattern rules from .claude/skills/bibuilder-fastapi run on every API edit.
  patterns=tests/unit/test_api_patterns.py
  [[ -f "$root/apps/api/$patterns" && " ${tests[*]-} " != *" $patterns "* ]] && tests+=("$patterns")
else
  case "$in_side" in
    *.test.ts | *.test.tsx) tests=("$in_side") ;;
    src/*)
      dir=$(dirname "$in_side")
      [[ $dir == src/features/* ]] && dir=$(cut -d/ -f1-3 <<<"$dir")
      while IFS= read -r t; do tests+=("${t#"$root"/apps/web/}"); done < <(
        find "$root/apps/web/$dir" -name '*.test.ts' -o -name '*.test.tsx' 2>/dev/null | sort
      )
      ;;
  esac
fi

q() { printf '%q ' "$@"; }
step() { printf 'echo "== %s"; %s || rc=1; ' "$1" "$2"; }

script='rc=0; '
if [[ $side == api ]]; then
  script+=$(step "ruff check" "ruff check $(q "$in_side")")
  script+=$(step "ruff format --check" "ruff format --check $(q "$in_side")")
  script+=$(step "lint-imports" "lint-imports --cache-dir /home/app/.cache/import-linter")
  script+=$(step "mypy" "mypy")
  ((${#tests[@]})) && script+=$(step "pytest ${tests[*]}" "pytest -q -p no:cacheprovider $(q "${tests[@]}")")
else
  [[ $in_side != *.css ]] && script+=$(step "eslint" "npx eslint $(q "$in_side")")
  script+=$(step "prettier --check" "npx prettier --check $(q "$in_side")")
  script+=$(step "tsc" "npx tsc -b --noEmit")
  ((${#tests[@]})) && script+=$(step "vitest ${tests[*]}" "npx vitest run $(q "${tests[@]}")")
fi
script+='exit $rc'

cd "$root" || exit 0
if [[ -n "$(docker compose ps --status running -q "$side" 2>/dev/null)" ]]; then
  run=(docker compose exec -T "$side")
else
  run=(docker compose run --rm --no-deps -T "$side")
fi
[[ $side == web ]] && run+=(web-entrypoint)

if ! out=$("${run[@]}" sh -c "$script" 2>&1); then
  {
    echo "post-edit-check: $side checks failed after editing $rel. Fix them before going on."
    # Keep the section headers of the failing checks and the tail of the output.
    tail -n 120 <<<"$out"
  } >&2
  exit 2
fi
exit 0
