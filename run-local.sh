#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

cleanup() {
    echo ""
    echo "Shutting down..."
    # Kill uvicorn and any child processes
    if [ -n "$UVICORN_PID" ] && kill -0 "$UVICORN_PID" 2>/dev/null; then
        kill "$UVICORN_PID" 2>/dev/null
        wait "$UVICORN_PID" 2>/dev/null
    fi
    echo "Stopped."
    exit 0
}

trap cleanup SIGINT SIGTERM

# Load port from .env
PORT=$(grep -oP '^PORT=\K\d+' .env 2>/dev/null || echo "20130")
HOST=$(grep -oP '^HOST=\K[^\s]+' .env 2>/dev/null || echo "127.0.0.1")

echo "Starting myllmapi on http://${HOST}:${PORT}"
echo "Admin: http://${HOST}:${PORT}/admin"
echo "Press Ctrl+C to stop."

poetry run uvicorn app.main:app --host "$HOST" --port "$PORT" &
UVICORN_PID=$!

# Wait for uvicorn to exit (or be killed)
wait "$UVICORN_PID"
