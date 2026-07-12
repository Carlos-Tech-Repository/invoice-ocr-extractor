"""Optional live batch evaluation. It never runs during setup or CI."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import logging
import time
import warnings
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

import backend.main as main


EVALS_ROOT = Path(__file__).resolve().parent
FIXTURES = EVALS_ROOT / "fixtures"

logging.getLogger("absl").setLevel(logging.ERROR)
warnings.filterwarnings(
    "ignore",
    message=r"With 'config', schema constraints are still applied via examples.*",
    category=UserWarning,
)


def main_test() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=20, help="documents to send in one HTTP batch")
    parser.add_argument(
        "--confirm-live-run",
        action="store_true",
        help="required because this makes real provider calls and may incur cost",
    )
    args = parser.parse_args()
    if not args.confirm_live_run:
        raise SystemExit("Refusing to make provider calls. Re-run with --confirm-live-run.")
    if args.count < 1 or args.count > 50:
        raise SystemExit("--count must be between 1 and 50.")

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    report_directory = EVALS_ROOT / "reports" / f"stress-{timestamp}"
    exports_directory = report_directory / "exports"
    exports_directory.mkdir(parents=True)
    main.EXPORTS_DIR = exports_directory
    files = []
    for index in range(1, args.count + 1):
        if index % 2:
            suffix, media_type = ".pdf", "application/pdf"
        else:
            suffix, media_type = ".png", "image/png"
        source = FIXTURES / f"synthetic_invoice{suffix}"
        files.append(
            ("files", (f"synthetic-invoice-{index:03d}{suffix}", source.read_bytes(), media_type))
        )

    started = time.monotonic()
    # LangExtract renders per-document progress intended for notebooks. The stress
    # script reports one compact result instead of a noisy 20-document transcript.
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        with TestClient(main.app) as client:
            response = client.post("/extract", files=files)
    elapsed_seconds = round(time.monotonic() - started, 2)
    response.raise_for_status()
    body = response.json()
    expected_sources = [Path(item[1][0]).stem for item in files]
    actual_sources = [Path(str(row["source_file"])).stem for row in body.get("rows", [])]
    summary = {
        "submitted": args.count,
        "rows": len(body.get("rows", [])),
        "line_items": len(body.get("line_items", [])),
        "ok": sum(item.get("status") == "ok" for item in body.get("results", [])),
        "error": sum(item.get("status") == "error" for item in body.get("results", [])),
        "selected_order_preserved": expected_sources == actual_sources,
        "elapsed_seconds": elapsed_seconds,
        "xlsx_created": bool(body.get("download_url")),
    }
    (report_directory / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if not (
        summary["rows"] == args.count
        and summary["ok"] == args.count
        and summary["error"] == 0
        and summary["selected_order_preserved"]
        and summary["xlsx_created"]
    ):
        raise SystemExit(f"Stress test failed. Read {report_directory / 'summary.json'}")
    print("STRESS_TEST_COMPLETE " + json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main_test()
