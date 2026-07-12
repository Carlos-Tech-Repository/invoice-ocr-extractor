#!/usr/bin/env bash
set -u

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
PORT="${INVOICE_OCR_PORT:-8099}"
APP_URL="http://127.0.0.1:${PORT}"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
cd "$PROJECT_ROOT"

show_error() {
  local message="$1"
  osascript -e "display alert \"Invoice OCR Extractor\" message \"${message//\"/\\\"}\" as critical" || true
  printf '%s\n' "$message" >&2
}

if [ ! -f .env ]; then
  show_error "No .env was found. Run setup.sh from the project folder first."
  exit 1
fi
if ! command -v uv >/dev/null 2>&1; then
  show_error "uv was not found. Run setup.sh from the project folder first."
  exit 1
fi

mkdir -p logs
if ! curl --fail --silent --max-time 2 "$APP_URL/health" >/dev/null 2>&1; then
  nohup uv run --no-sync uvicorn backend.main:app --host 127.0.0.1 --port "$PORT" \
    > logs/invoice-ocr.log 2>&1 &
  ready=0
  for _attempt in $(seq 1 15); do
    sleep 1
    if curl --fail --silent --max-time 2 "$APP_URL/health" >/dev/null 2>&1; then
      ready=1
      break
    fi
  done
  if [ "$ready" -ne 1 ]; then
    show_error "The local app did not start. Read logs/invoice-ocr.log in the project folder."
    exit 1
  fi
fi

open "$APP_URL/"
