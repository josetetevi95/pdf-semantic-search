#!/usr/bin/env bash
# Runs the project's checks and prints one status line per check.
#
# Usage:   run_checks.sh [backend|frontend|all] [--slow]
#   scope    backend = ruff lint, ruff format check, pytest; frontend = ESLint, build;
#            all = both (default)
#   --slow   also run tests marked `slow` (they load the real embedding model)
#
# Output:  one line per check, "PASS", "FAIL" or "SKIP", then the end of the log of
#          each failed check. Full logs stay in the directory printed at the end.
# Exit:    0 when no check failed, 1 when at least one failed, 2 on bad usage.

set -u

scope="all"
run_slow=false
for arg in "$@"; do
  case "$arg" in
    backend | frontend | all) scope="$arg" ;;
    --slow) run_slow=true ;;
    *)
      echo "Unknown argument: $arg. Usage: run_checks.sh [backend|frontend|all] [--slow]" >&2
      exit 2
      ;;
  esac
done

# The repository root is four levels above this script: .agents/skills/verify-changes/scripts/.
repo_root="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$repo_root" || exit 2

log_dir="$(mktemp -d "${TMPDIR:-/tmp}/run-checks.XXXXXX")"
# Lines of log shown per failure: enough for the first errors and pytest's summary,
# short enough not to flood the agent's context. The full log stays in $log_dir.
tail_lines=40

failed=0
summary=()
failures=()

record() { # record <status> <name> <detail>
  summary+=("$(printf '%-4s  %-22s %s' "$1" "$2" "$3")")
}

run_check() { # run_check <name> <command...>; returns the command's exit code
  local name="$1"
  shift
  local log="$log_dir/$name.log"
  "$@" >"$log" 2>&1
  local code=$?
  if [ "$code" -eq 0 ]; then
    record PASS "$name" "$*"
  else
    failed=1
    record FAIL "$name" "$* (exit $code)"
    failures+=("$name")
  fi
  return "$code"
}

if [ "$scope" != "frontend" ]; then
  if ! command -v uv >/dev/null 2>&1; then
    failed=1
    record FAIL "backend" "uv is not installed: see https://docs.astral.sh/uv/"
  else
    # Concise output: one line per error, so every failing file shows in the log tail.
    run_check ruff uv run ruff check --output-format concise .
    run_check ruff-format uv run ruff format --check .

    # pytest may not be a declared dev dependency yet. Rather than stopping, run it in a
    # temporary environment (`--with`), which changes no project file, and say so.
    pytest_cmd=(uv run pytest)
    if ! uv run pytest --version >/dev/null 2>&1; then
      pytest_cmd=(uv run --with pytest --with httpx pytest)
      record NOTE "pytest" "not a dev dependency: ran with 'uv run --with pytest --with httpx'"
    fi
    marker=(-m "not slow")
    marker_text='-m "not slow"'
    if [ "$run_slow" = true ]; then
      marker=()
      marker_text=""
    fi

    log="$log_dir/pytest.log"
    "${pytest_cmd[@]}" ${marker[@]+"${marker[@]}"} >"$log" 2>&1
    code=$?
    # pytest exit code 5 means "no tests collected": not a failure, but not a pass either.
    if [ "$code" -eq 0 ]; then
      record PASS pytest "${pytest_cmd[*]} $marker_text"
    elif [ "$code" -eq 5 ]; then
      record SKIP pytest "no tests collected"
    else
      failed=1
      record FAIL pytest "${pytest_cmd[*]} (exit $code)"
      failures+=(pytest)
    fi
  fi
fi

if [ "$scope" != "backend" ]; then
  if ! command -v npm >/dev/null 2>&1; then
    failed=1
    record FAIL "frontend" "npm is not installed"
  elif [ ! -d app/frontend/node_modules ]; then
    record SKIP "frontend" "dependencies missing: run 'npm install' in app/frontend/"
  else
    run_check eslint npm --prefix app/frontend run --silent lint
    run_check build npm --prefix app/frontend run --silent build
  fi
fi

printf '%s\n' ${summary[@]+"${summary[@]}"}
for name in ${failures[@]+"${failures[@]}"}; do
  echo
  echo "----- $name: last $tail_lines lines (full log: $log_dir/$name.log) -----"
  tail -n "$tail_lines" "$log_dir/$name.log"
done
echo
echo "Logs: $log_dir"
exit "$failed"
