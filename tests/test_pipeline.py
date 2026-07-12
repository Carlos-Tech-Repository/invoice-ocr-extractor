from backend.extractor import ExtractionResult
from backend.pipeline import InvoicePipeline, normalize_fields
from backend.vision import DocumentRoute, VisionResult


class FakeVision:
    def read(self, document: bytes, filename: str, media_type: str) -> VisionResult:
        assert document == b"document bytes"
        assert filename == "invoice.pdf"
        assert media_type == "application/pdf"
        return VisionResult("ACME\nTotal $48.71", "fake-vision")


class FakeExtractor:
    def extract(self, transcript: str) -> ExtractionResult:
        assert "Total" in transcript
        return ExtractionResult(
            fields={
                "vendor_name": "ACME",
                "invoice_date": "March 15, 2024",
                "total_amount": "$48.71",
            },
            warnings=["invoice_date could not be grounded in the transcript."],
            model="fake-extractor",
        )


def test_pipeline_runs_vision_then_langextract_and_normalizes():
    result = InvoicePipeline(FakeVision(), FakeExtractor()).process(
        b"document bytes", "invoice.pdf", "application/pdf"
    )
    assert result.row["source_file"] == "invoice.pdf"
    assert result.row["vendor_name"] == "ACME"
    assert result.row["invoice_date"] == "2024-03-15"
    assert result.row["total_amount"] == 48.71
    assert result.vision_model == "fake-vision"
    assert result.extraction_model == "fake-extractor"


def test_normalize_preserves_ambiguous_numeric_dates_and_empty_fields():
    row = normalize_fields(
        {"invoice_date": "03/04/2026", "total_amount": "(1,200.50)"}, "receipt.jpg"
    )
    assert row["invoice_date"] == "03/04/2026"
    assert row["total_amount"] == -1200.5
    assert row["vendor_name"] == ""


def test_pipeline_flags_multi_invoice_packets_without_merging_them():
    class RoutedVision:
        def read(self, document: bytes, filename: str, media_type: str) -> VisionResult:
            return VisionResult(
                transcript="Invoice packet",
                model="fake-vision",
                route=DocumentRoute(
                    document_type="invoice",
                    is_invoice_or_bill=True,
                    is_multi_invoice_packet=True,
                    review_note="Separate invoices before posting.",
                ),
            )

    class LinesExtractor:
        def extract(self, transcript: str) -> ExtractionResult:
            return ExtractionResult(
                fields={"invoice_number": "INV-42"},
                line_items=[
                    {
                        "description": "Consulting",
                        "quantity": "2",
                        "unit_price": "$50",
                        "total": "$100",
                    }
                ],
                warnings=[],
                model="fake-extractor",
            )

    result = InvoicePipeline(RoutedVision(), LinesExtractor()).process(
        b"x", "packet.pdf", "application/pdf"
    )
    assert result.row["document_type"] == "invoice"
    assert result.row["is_multi_invoice_packet"] is True
    assert result.row["invoice_number"] == ""
    assert "Multiple invoices detected" in " ".join(result.warnings)
    assert result.line_items == []
