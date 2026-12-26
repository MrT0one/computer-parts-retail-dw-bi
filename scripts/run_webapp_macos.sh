#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -f "$ROOT/.env" ]; then
  set -a
  source "$ROOT/.env"
  set +a
fi

[ -d "$ROOT/.venv" ] || python3 -m venv "$ROOT/.venv"
source "$ROOT/.venv/bin/activate"
python -c "import flask, psycopg2, werkzeug" 2>/dev/null || pip install -q -r "$ROOT/requirements.txt"

echo "http://127.0.0.1:8000"
(for i in $(seq 1 60); do curl -s http://127.0.0.1:8000 >/dev/null 2>&1 && open "http://127.0.0.1:8000" >/dev/null 2>&1 && break; sleep 1; done) &
lsof -ti:8000 | xargs kill -9 2>/dev/null || true
python "$ROOT/webapp/app.py"
