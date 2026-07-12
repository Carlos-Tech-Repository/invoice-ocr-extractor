#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi

uv python install 3.12
uv sync --python 3.12 --no-dev
uv run --no-sync python scripts/configure.py "$@"
uv run --no-sync python evals/run_synthetic_validation.py
uv run --no-sync python scripts/create_desktop_launcher.py

echo
echo "Setup complete. Double-click 'Invoice OCR Extractor.command' on your Desktop."
