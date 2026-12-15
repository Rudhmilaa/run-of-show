#!/usr/bin/env bash
# Start the API and the browser app together.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  if command -v python3.11 >/dev/null 2>&1; then
    python3.11 -m venv "$ROOT/.venv"
  else
    python3 -m venv "$ROOT/.venv"
  fi
  "$ROOT/.venv/bin/pip" install -r "$ROOT/backend/requirements.txt"
fi

if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
  npm install --prefix "$ROOT/frontend"
fi

cleanup() {
  trap - EXIT INT TERM
  kill 0
}
trap cleanup EXIT INT TERM

(cd "$ROOT/backend" && "$ROOT/.venv/bin/python" -m uvicorn app.main:app --port 8000) &
(cd "$ROOT/frontend" && npm run dev -- --host 127.0.0.1 --port 5173) &
wait
