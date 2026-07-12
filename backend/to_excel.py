"""Excel writer: one document per row plus an optional normalized line-item sheet."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from .schema import (
    AMOUNT_FIELDS,
    COLUMN_LABELS,
    FIELD_ORDER,
    LINE_ITEM_AMOUNT_FIELDS,
    LINE_ITEM_COLUMN_LABELS,
    LINE_ITEM_FIELD_ORDER,
)

HEADER_FILL = PatternFill("solid", fgColor="047857")
HEADER_FONT = Font(bold=True, color="FFFFFF")


def _write_sheet(
    workbook: Workbook,
    title: str,
    rows: list[dict[str, object]],
    field_order: list[str],
    labels: dict[str, str],
    amount_fields: set[str],
) -> None:
    sheet = workbook.active if workbook.active.title == "Sheet" else workbook.create_sheet()
    sheet.title = title
    sheet.append([labels[field] for field in field_order])
    for cell in sheet[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL

    for item in rows:
        sheet.append([item.get(field, "") for field in field_order])

    for row in sheet.iter_rows(min_row=2):
        for index, field in enumerate(field_order, start=1):
            if field in amount_fields and isinstance(row[index - 1].value, (int, float)):
                row[index - 1].number_format = "#,##0.00"

    for column in sheet.columns:
        letter = column[0].column_letter
        width = min(max(len(str(cell.value or "")) for cell in column) + 2, 34)
        sheet.column_dimensions[letter].width = max(width, 12)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def rows_to_xlsx(
    rows: list[dict[str, object]],
    line_items: list[dict[str, object]] | str | Path | None = None,
    output_path: str | Path | None = None,
) -> Path:
    """Write `Invoices` plus `Line Items` when line items are available.

    The two-argument form remains supported for callers of the original public
    helper: ``rows_to_xlsx(rows, output_path)``.
    """
    if output_path is None:
        output_path = line_items
        line_items = []
    if output_path is None:
        raise ValueError("output_path is required")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    _write_sheet(workbook, "Invoices", rows, FIELD_ORDER, COLUMN_LABELS, AMOUNT_FIELDS)
    if isinstance(line_items, list) and line_items:
        _write_sheet(
            workbook,
            "Line Items",
            line_items,
            LINE_ITEM_FIELD_ORDER,
            LINE_ITEM_COLUMN_LABELS,
            LINE_ITEM_AMOUNT_FIELDS,
        )
    workbook.save(output)
    return output
