"""Create a small Desktop launcher that points back to this installed project."""

from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DESKTOP = Path(os.environ.get("INVOICE_OCR_DESKTOP_DIR", Path.home() / "Desktop")).expanduser()


def main() -> None:
    DESKTOP.mkdir(exist_ok=True)
    if os.name == "nt":
        destination = DESKTOP / "Invoice OCR Extractor.bat"
        destination.write_text(
            f'@echo off\r\ncall "{PROJECT_ROOT / "launch.bat"}"\r\n',
            encoding="utf-8",
        )
    else:
        destination = DESKTOP / "Invoice OCR Extractor.command"
        destination.write_text(
            f"#!/usr/bin/env bash\nexec {shlex.quote(str(PROJECT_ROOT / 'launch.command'))}\n",
            encoding="utf-8",
        )
        destination.chmod(0o755)
    print(f"Desktop launcher created: {destination}")


if __name__ == "__main__":
    if sys.platform not in {"darwin", "win32"}:
        raise SystemExit("Desktop launcher generation supports macOS and Windows only.")
    main()
