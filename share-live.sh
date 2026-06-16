#!/bin/bash
# Share your local site with anyone on the internet (while this script runs).
# Usage: ./share-live.sh
#
# Important: old links stop working when you close this script. Always share
# the NEW link printed each time you run it.

set -e
cd "$(dirname "$0")"

PORT="${PORT:-5001}"

if [ ! -d "venv" ]; then
  echo "Creating virtual environment..."
  python3 -m venv venv
fi

source venv/bin/activate
pip install -q -r requirements.txt

echo ""
echo "Starting The Odd Foundation on port $PORT..."

if lsof -i :"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port $PORT is already in use — using the existing server."
else
  HOST=127.0.0.1 FLASK_DEBUG=0 python3 run.py &
  APP_PID=$!
  sleep 2
fi

cleanup() {
  if [ -n "${APP_PID:-}" ]; then
    kill "$APP_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

echo ""
echo "=============================================="
echo "  Keep this window open while others visit."
echo "  Close it and the public link will die."
echo "=============================================="
echo ""

if command -v cloudflared >/dev/null 2>&1; then
  echo "Using Cloudflare Tunnel (no IP verification page)."
  echo "Your public link will appear below in a few seconds:"
  echo ""
  cloudflared tunnel --url "http://127.0.0.1:$PORT"
elif command -v npx >/dev/null 2>&1; then
  echo "Using localtunnel."
  echo "If you see 'bad tunnel', this link expired — run ./share-live.sh again."
  echo "Each visitor may need to enter their public IP on the warning page."
  echo ""
  npx --yes localtunnel --port "$PORT" --local-host 127.0.0.1
else
  echo "Install Node.js or cloudflared for a public link."
  echo "Local site: http://127.0.0.1:$PORT"
  wait "${APP_PID:-$$}"
fi
