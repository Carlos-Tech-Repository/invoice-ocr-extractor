"""Run the configured live provider on the tiny public PDF and image fixtures."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import logging
import re
import warnings
from decimal import Decimal, InvalidOperation
from pathlib import Path

from backend.main import build_pipeline


EVALS_ROOT = Path(__file__).resolve().parent
FIXTURES = EVALS_ROOT / "fixtures"
EXPECTED_PATH = EVALS_ROOT / "expected" / "synthetic_invoice.expected.json"
MEDIA_TYPES = {
    "pdf": ("synthetic_invoice.pdf", "application/pdf"),
    "image": ("synthetic_invoice.png", "image/png"),
}
AMOUNT_FIELDS = {"subtotal", "tax_amount", "total_amount", "amount_due", "unit_price", "line_total"}

logging.getLogger("absl").setLevel(logging.ERROR)
warnings.filterwarnings(
    "ignore",
    message=r"With 'config', schema constraints are still applied via examples.*",
    category=UserWarning,
)


def _text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _amount(value: object) -> Decimal | None:
    if value in {None, ""}:
        return None
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value)).quantize(Decimal("0.01"))
    matched = re.search(r"[-+]?\d{1,3}(?:,\d{3})*(?:\.\d+)?|[-+]?\d+(?:\.\d+)?", str(value))
    if not matched:
        return None
    try:
        return Decimal(matched.group(0).replace(",", "")).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def validate_result(
    row: dict[str, object], line_items: list[dict[str, object]], expected: dict[str, object]
) -> list[str]:
    errors: list[str] = []
    header = expected["header"]
    for field in expected["required_validation_fields"]:
        actual = row.get(field, "")
        target = header[field]
        if field in AMOUNT_FIELDS:
            if _amount(actual) != _amount(target):
                errors.append(f"{field}: expected {target!r}, received {actual!r}")
        elif isinstance(target, bool):
            if actual is not target:
                errors.append(f"{field}: expected {target!r}, received {actual!r}")
        elif _text(target) not in _text(actual):
            errors.append(f"{field}: expected {target!r}, received {actual!r}")

    expected_line = expected["line_items"][0]
    matches = [
        item
        for item in line_items
        if _text(expected_line["description"]) in _text(item.get("description", ""))
    ]
    if not matches:
        errors.append("line item: expected description was not found")
        return errors
    line = matches[0]
    for field, target in expected_line.items():
        actual = line.get(field, "")
        if field in AMOUNT_FIELDS:
            if _amount(actual) != _amount(target):
                errors.append(f"line item {field}: expected {target!r}, received {actual!r}")
        elif _text(target) not in _text(actual):
            errors.append(f"line item {field}: expected {target!r}, received {actual!r}")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=["pdf", "image", "both"], default="both")
    args = parser.parse_args()
    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))
    formats = list(MEDIA_TYPES) if args.format == "both" else [args.format]
    pipeline = build_pipeline()
    failures: list[str] = []
    for fixture_type in formats:
        filename, media_type = MEDIA_TYPES[fixture_type]
        # LangExtract prints a progress renderer intended for notebooks. The installer
        # should report only the concise PASS/FAIL outcome to the bookkeeper.
        with contextlib.redirect_stdout(io.StringIO()):
            result = pipeline.process((FIXTURES / filename).read_bytes(), filename, media_type)
        errors = validate_result(result.row, result.line_items, expected)
        if errors:
            failures.extend(f"{filename}: {error}" for error in errors)
            print(f"FAIL {filename}: {len(errors)} mismatch(es)")
        else:
            print(f"PASS {filename}: vision + LangExtract + expected bookkeeping fields")
    if failures:
        print("Synthetic validation failed. The model/provider may be incompatible or need tuning.")
        for failure in failures:
            print(f"- {failure}")
        raise SystemExit(1)
    print("Synthetic validation passed for every requested fixture.")


if __name__ == "__main__":
    main()
