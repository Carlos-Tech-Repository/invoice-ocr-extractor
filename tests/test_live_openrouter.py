"""Opt-in OpenRouter validation using the public PDF and image fixtures."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from backend.config import Settings
from backend.extractor import LangExtractInvoiceExtractor
from backend.pipeline import InvoicePipeline
from backend.vision import OpenRouterVisionReader


FIXTURES = Path(__file__).resolve().parents[1] / "evals" / "fixtures"


@pytest.mark.live
@pytest.mark.parametrize(
    ("filename", "media_type"),
    [
        ("synthetic_invoice.pdf", "application/pdf"),
        ("synthetic_invoice.png", "image/png"),
    ],
)
def test_openrouter_public_fixture_to_langextract_pipeline(filename, media_type):
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        pytest.skip("OPENROUTER_API_KEY is not set")

    settings = Settings(
        provider="openrouter",
        vision_model=os.environ.get("VISION_MODEL", "google/gemini-2.5-flash"),
        extraction_model=os.environ.get("EXTRACTION_MODEL", "google/gemini-2.5-flash"),
        gemini_api_key=None,
        openrouter_api_key=api_key,
        openrouter_pdf_engine=os.environ.get("OPENROUTER_PDF_ENGINE", "native"),
        max_upload_bytes=20 * 1024 * 1024,
        max_batch_files=50,
        max_batch_bytes=100 * 1024 * 1024,
        batch_concurrency=3,
        export_ttl_seconds=3600,
    )
    pipeline = InvoicePipeline(
        OpenRouterVisionReader(settings), LangExtractInvoiceExtractor(settings)
    )
    fixture = FIXTURES / filename
    result = pipeline.process(fixture.read_bytes(), fixture.name, media_type)

    assert result.row["vendor_name"] == "NORTHWIND DEMO SUPPLIES"
    assert result.row["invoice_number"] == "DEMO-2026-001"
    assert result.row["total_amount"] == 1260.0
