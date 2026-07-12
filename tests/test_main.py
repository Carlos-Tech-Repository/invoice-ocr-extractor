from fastapi.testclient import TestClient

import backend.main as main
from backend.config import Settings
from backend.pipeline import ProcessedDocument


class FakePipeline:
    def process(self, document: bytes, filename: str, media_type: str) -> ProcessedDocument:
        assert filename == "invoice.pdf"
        return ProcessedDocument(
            row={"source_file": filename, "vendor_name": "ACME", "total_amount": 48.71},
            warnings=[],
            vision_model="fake-vision",
            extraction_model="fake-extractor",
            transcript_chars=20,
        )


def fake_settings() -> Settings:
    return Settings(
        provider="gemini",
        vision_model="fake-vision",
        extraction_model="fake-extractor",
        gemini_api_key=None,
        openrouter_api_key=None,
        openrouter_pdf_engine="native",
        max_upload_bytes=1024 * 1024,
        max_batch_files=50,
        max_batch_bytes=10 * 1024 * 1024,
        batch_concurrency=3,
        export_ttl_seconds=3600,
    )


def test_extract_returns_rows_results_and_download(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "EXPORTS_DIR", tmp_path)
    monkeypatch.setattr(main, "get_settings", fake_settings)
    monkeypatch.setattr(main, "build_pipeline", lambda: FakePipeline())
    client = TestClient(main.app)

    response = client.post(
        "/extract",
        files=[("files", ("invoice.pdf", b"%PDF-1.4", "application/pdf"))],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["rows"][0]["vendor_name"] == "ACME"
    assert body["results"][0]["status"] == "ok"
    download = client.get(body["download_url"])
    assert download.status_code == 200


def test_extract_returns_a_per_file_error_without_crashing(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "EXPORTS_DIR", tmp_path)
    monkeypatch.setattr(main, "get_settings", fake_settings)
    client = TestClient(main.app)

    response = client.post(
        "/extract",
        files=[("files", ("unsupported.txt", b"not an invoice", "text/plain"))],
    )
    assert response.status_code == 200
    assert response.json()["rows"] == []
    assert response.json()["results"][0]["status"] == "error"
