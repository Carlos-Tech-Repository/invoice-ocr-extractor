$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Installing uv..."
    irm https://astral.sh/uv/install.ps1 | iex
    $env:Path = "$HOME\.local\bin;$env:Path"
}

uv python install 3.12
uv sync --python 3.12 --no-dev
uv run --no-sync python scripts/configure.py @args
uv run --no-sync python evals/run_synthetic_validation.py
uv run --no-sync python scripts/create_desktop_launcher.py

Write-Host ""
Write-Host "Setup complete. Double-click 'Invoice OCR Extractor.bat' on your Desktop."
