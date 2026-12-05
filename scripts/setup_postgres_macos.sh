#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

for p in "/Library/PostgreSQL/18/bin" "/Library/PostgreSQL/17/bin" "/opt/homebrew/opt/postgresql@18/bin" "/opt/homebrew/opt/postgresql@17/bin" "/opt/homebrew/bin"; do
  if [ -x "$p/psql" ]; then
    export PATH="$p:$PATH"
    break
  fi
done

if ! command -v psql >/dev/null 2>&1; then
  echo "[LOI] Khong tim thay psql. Hay cai PostgreSQL 17/18 hoac them vao PATH."
  exit 1
fi

export PAGER=cat

if [ -f "$PROJECT_ROOT/.env" ]; then
  set -a
  source "$PROJECT_ROOT/.env"
  set +a
fi

PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"
PGUSER="${PGUSER:-postgres}"
PGDATABASE="${PGDATABASE:-retail_dw}"

if [ -z "${PGPASSWORD:-}" ]; then
  printf "Nhap mat khau PostgreSQL (user %s): " "$PGUSER"
  read -rs PGPASSWORD
  echo
  export PGPASSWORD
  cat > "$PROJECT_ROOT/.env" <<ENVEOF
PGHOST=$PGHOST
PGPORT=$PGPORT
PGUSER=$PGUSER
PGPASSWORD=$PGPASSWORD
PGDATABASE=$PGDATABASE
ENVEOF
fi

export PGHOST PGPORT PGUSER PGPASSWORD PGDATABASE

if ! pg_isready -h "$PGHOST" -p "$PGPORT" >/dev/null 2>&1; then
  echo "[LOI] PostgreSQL chua chay tai $PGHOST:$PGPORT. Hay khoi dong PostgreSQL truoc."
  exit 1
fi

EXISTS=$(psql -P pager=off -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$PGDATABASE'")
if [ "$EXISTS" != "1" ]; then
  psql -P pager=off -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d postgres -c "CREATE DATABASE \"$PGDATABASE\";"
fi

[ -d "$PROJECT_ROOT/.venv" ] || python3 -m venv "$PROJECT_ROOT/.venv"
"$PROJECT_ROOT/.venv/bin/pip" install -q -r "$PROJECT_ROOT/requirements.txt"
"$PROJECT_ROOT/.venv/bin/python" "$PROJECT_ROOT/scripts/download_olist.py"
echo "Hoan tat nap bo du lieu Olist vao PostgreSQL ($PGHOST:$PGPORT / $PGDATABASE)."
