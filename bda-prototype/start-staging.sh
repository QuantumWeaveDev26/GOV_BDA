#!/usr/bin/env bash
# macOS / Linux counterpart of start-staging.ps1.
#   ./start-staging.sh --demo        local demo with the sample order (no sign-in)
#   ./start-staging.sh --test        install dependencies and run the test suite
#   ./start-staging.sh               signed-in staging server with MFA
# Options: --port N (default 8780), --state-dir PATH (default data/staging)
set -euo pipefail

cd "$(dirname "$0")"
PORT=8780
STATE_DIR="data/staging"
MODE="staging"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --demo) MODE="demo" ;;
    --test) MODE="test" ;;
    --port) PORT="$2"; shift ;;
    --state-dir) STATE_DIR="$2"; shift ;;
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

PYTHON=".staging-venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  python3 -m venv .staging-venv || { echo "Could not create the staging environment." >&2; exit 1; }
fi
"$PYTHON" -m pip install -r requirements-test.txt -c verified-versions.txt \
  || { echo "Could not install the verified dependencies." >&2; exit 1; }
npm ci --no-audit --no-fund || { echo "Could not install local OCR." >&2; exit 1; }

if [[ "$MODE" == "test" ]]; then
  exec "$PYTHON" -B -m unittest discover -s tests
fi

mkdir -p "$STATE_DIR"
if [[ "$MODE" == "demo" ]]; then
  echo "Local demo for public and sample orders only. Open http://127.0.0.1:$PORT/"
  exec "$PYTHON" -B server.py --port "$PORT" --register-db "$STATE_DIR/demo.sqlite3"
fi
exec "$PYTHON" -B server.py --require-mfa --port "$PORT" --pilot-db "$STATE_DIR/pilot.sqlite3" --source-dir "$STATE_DIR/orders"
