import json
from pathlib import Path

from evals.run_synthetic_validation import validate_result


EXPECTED_PATH = (
    Path(__file__).resolve().parents[1] / "evals" / "expected" / "synthetic_invoice.expected.json"
)


def test_public_synthetic_expected_output_validates_canonical_row():
    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))
    row = dict(expected["header"])
    line_items = [
        {
            "description": "Monthly bookkeeping consultation",
            "quantity": "1",
            "unit_price": 1200.0,
            "line_total": 1200.0,
        }
    ]
    assert validate_result(row, line_items, expected) == []


def test_public_synthetic_expected_output_reports_a_missing_total():
    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))
    row = dict(expected["header"])
    row["total_amount"] = ""
    assert any("total_amount" in error for error in validate_result(row, [], expected))
