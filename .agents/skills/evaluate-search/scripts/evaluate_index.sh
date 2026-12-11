#!/usr/bin/env bash
# Evaluates one index with the project's relevance evaluator, on a private API.
#
# Usage:   evaluate_index.sh <references.json> [storage_dir] [top_k]
#   references.json  reference cases (see docs/core/model-and-retrieval-choices.md)
#   storage_dir      index to evaluate (default: storage)
#   top_k            cutoff for Hit@k and MRR@k (default: 5)
#
# Starts uvicorn on a free local port with PDF_SEARCH_STORAGE_DIR=<storage_dir>,
# waits until GET /health answers "ok", runs scripts/evaluate_relevance.py, then
# stops the server. An API you already run elsewhere is left untouched.
# Exit: the evaluator's exit code, or 2 when the API never became ready.

set -u

if [ $# -lt 1 ] || [ $# -gt 3 ]; then
  echo "Usage: evaluate_index.sh <references.json> [storage_dir] [top_k]" >&2
  exit 2
fi

# Resolve the references before moving to the repository root.
references="$(cd "$(dirname "$1")" 2>/dev/null && pwd)/$(basename "$1")"
storage_dir="${2:-storage}"
top_k="${3:-5}"
if [ ! -f "$references" ]; then
  echo "References file not found: $1" >&2
  exit 2
fi

# The repository root is four levels above this script: .agents/skills/<skill>/scripts/.
repo_root="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$repo_root" || exit 2

port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"
base_url="http://127.0.0.1:$port"
log="$(mktemp "${TMPDIR:-/tmp}/evaluate-index.XXXXXX")"

PDF_SEARCH_STORAGE_DIR="$storage_dir" uv run uvicorn app.api.main:app \
  --host 127.0.0.1 --port "$port" >"$log" 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null; wait "$server_pid" 2>/dev/null' EXIT

# Loading the model and the index takes 10 to 30 seconds on a laptop CPU;
# 180 seconds leaves room for a first run that still has to read the model files.
ready_timeout_seconds=180
status=""
for _ in $(seq 1 "$ready_timeout_seconds"); do
  if ! kill -0 "$server_pid" 2>/dev/null; then
    echo "The API stopped during startup. Last log lines:" >&2
    tail -n 30 "$log" >&2
    exit 2
  fi
  status="$(curl -s "$base_url/health" 2>/dev/null |
    python3 -c 'import json, sys; print(json.load(sys.stdin).get("status", ""))' 2>/dev/null)"
  if [ "$status" = "ok" ] || [ "$status" = "unavailable" ]; then
    break
  fi
  sleep 1
done

if [ "$status" != "ok" ]; then
  echo "The API did not become ready (status: ${status:-no answer}). /health says:" >&2
  curl -s "$base_url/health" >&2
  echo >&2
  echo "Last log lines ($log):" >&2
  tail -n 30 "$log" >&2
  exit 2
fi

echo "Index: $storage_dir | references: $references | top_k: $top_k"
# A document_name missing from the index always counts as a miss: name it, so
# a typo in the references is not read as a search failure.
python3 - "$references" "$storage_dir/metadata.json" <<'PY'
import json, sys
references, metadata = (json.load(open(p, encoding='utf-8')) for p in sys.argv[1:])
indexed = {passage['document_name'] for passage in metadata}
for name in sorted({case.get('document_name') for case in references} - indexed):
    print(f'WARNING: document_name not in the index, its cases will miss: {name}')
PY
uv run python scripts/evaluate_relevance.py "$references" --base-url "$base_url" --top-k "$top_k"
