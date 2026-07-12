from openpyxl import load_workbook

from backend.to_excel import rows_to_xlsx


def test_rows_to_xlsx_writes_canonical_headers_and_money(tmp_path):
    output = rows_to_xlsx(
        [{"source_file": "a.pdf", "vendor_name": "ACME", "total_amount": 48.71}],
        tmp_path / "invoices.xlsx",
    )
    workbook = load_workbook(output)
    sheet = workbook.active
    assert sheet["A1"].value == "Source File"
    assert sheet["E2"].value == "ACME"
    total_column = next(cell.column for cell in sheet[1] if cell.value == "Invoice Total")
    assert sheet.cell(row=2, column=total_column).value == 48.71
    assert sheet.cell(row=2, column=total_column).number_format == "#,##0.00"


def test_rows_to_xlsx_adds_normalized_line_items_sheet(tmp_path):
    output = rows_to_xlsx(
        [{"source_file": "a.pdf", "invoice_number": "INV-1"}],
        [
            {
                "source_file": "a.pdf",
                "invoice_number": "INV-1",
                "line_number": 1,
                "description": "Paper",
                "line_total": 12.5,
            }
        ],
        tmp_path / "invoices.xlsx",
    )
    workbook = load_workbook(output)
    sheet = workbook["Line Items"]
    assert sheet["A1"].value == "Source File"
    assert sheet["D2"].value == "Paper"
    assert sheet["M2"].value == 12.5
    assert sheet["M2"].number_format == "#,##0.00"
