#!/bin/sh
set -e

python - <<'PY'
import os
import socket
import time

host = os.getenv("DB_HOST", "db")
port = int(os.getenv("DB_PORT", "5432"))
for attempt in range(60):
    try:
        with socket.create_connection((host, port), timeout=2):
            break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit(f"Database {host}:{port} tidak siap.")
PY

flask --app wsgi init-db

if [ "${MYVENTORY_SEED:-true}" = "true" ]; then
    flask --app wsgi seed
fi

exec "$@"
