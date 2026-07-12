"""FastAPI entrypoint for the local invoice-to-Excel application."""

from __future__ import annotations

import asyncio
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .config import PROJECT_ROOT, get_settings
from .errors import AppError, UnsupportedDocumentError
from .extractor import LangExtractInvoiceExtractor
from .pipeline import InvoicePipeline, ProcessedDocument
from .to_excel import rows_to_xlsx
from .vision import build_vision_reader

FRONTEND_DIR = PROJECT_ROOT / "frontend"
EXPORTS_DIR = PROJECT_ROOT / "exports"
EXPORTS_DIR.mkdir(exist_ok=True)

MEDIA_TYPES_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}

app = FastAPI(title="Invoice OCR Extractor", version="0.2.0")


@dataclass(frozen=True)
class PreparedUpload:
    index: int
    filename: str
    media_type: str
    content: bytes


def build_pipeline() -> InvoicePipeline:
    settings = get_settings()
    return InvoicePipeline(
        vision_reader=build_vision_reader(settings),
        extractor=LangExtractInvoiceExtractor(settings),
    )


def _media_type(filename: str) -> str:
    media_type = MEDIA_TYPES_BY_EXTENSION.get(Path(filename).suffix.lower())
    if not media_type:
        allowed = ", ".join(sorted(MEDIA_TYPES_BY_EXTENSION))
        raise UnsupportedDocumentError(f"Unsupported file type. Use one of: {allowed}.")
    return media_type


async def _read_upload(upload: UploadFile, max_bytes: int) -> tuple[str, str, bytes]:
    filename = Path(upload.filename or "document").name
    media_type = _media_type(filename)
    content = await upload.read(max_bytes + 1)
    if not content:
        raise UnsupportedDocumentError(f"'{filename}' is empty.")
    if len(content) > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise UnsupportedDocumentError(f"'{filename}' is larger than the {limit_mb} MB limit.")
    return filename, media_type, content


def cleanup_exports(ttl_seconds: int) -> None:
    cutoff = time.time() - ttl_seconds
    for path in EXPORTS_DIR.glob("*.xlsx"):
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
        except OSError:
            continue


async def _process_prepared_upload(
    prepared: PreparedUpload, pipeline: InvoicePipeline, semaphore: asyncio.Semaphore
) -> tuple[int, ProcessedDocument | None, dict[str, object]]:
    try:
        async with semaphore:
            processed = await run_in_threadpool(
                pipeline.process, prepared.content, prepared.filename, prepared.media_type
            )
        result = {
            "source_file": prepared.filename,
            "status": "ok",
            "warnings": processed.warnings,
            "vision_model": processed.vision_model,
            "extraction_model": processed.extraction_model,
            "transcript_chars": processed.transcript_chars,
            "line_items_count": len(processed.line_items),
        }
        return prepared.index, processed, result
    except AppError as exc:
        return (
            prepared.index,
            None,
            {
                "source_file": prepared.filename,
                "status": "error",
                "error": str(exc),
                "warnings": [],
            },
        )
    except Exception as exc:  # safeguard one bad provider response from aborting a batch
        return (
            prepared.index,
            None,
            {
                "source_file": prepared.filename,
                "status": "error",
                "error": f"Could not process this document ({type(exc).__name__}).",
                "warnings": [],
            },
        )


@app.get("/health")
def health() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "provider": settings.provider}


@app.post("/extract")
async def extract(files: list[UploadFile] = File(...)) -> dict:
    settings = get_settings()
    if len(files) > settings.max_batch_files:
        raise HTTPException(
            status_code=413,
            detail=f"Upload at most {settings.max_batch_files} documents in one batch.",
        )

    cleanup_exports(settings.export_ttl_seconds)
    read_errors: dict[int, dict[str, object]] = {}
    prepared_uploads: list[PreparedUpload] = []
    total_bytes = 0
    try:
        for index, upload in enumerate(files):
            filename = Path(upload.filename or "document").name
            try:
                filename, media_type, content = await _read_upload(
                    upload, settings.max_upload_bytes
                )
                total_bytes += len(content)
                if total_bytes > settings.max_batch_bytes:
                    limit_mb = settings.max_batch_bytes // (1024 * 1024)
                    raise HTTPException(
                        status_code=413,
                        detail=f"This batch is larger than the {limit_mb} MB total limit.",
                    )
                prepared_uploads.append(PreparedUpload(index, filename, media_type, content))
            except AppError as exc:
                read_errors[index] = {
                    "source_file": filename,
                    "status": "error",
                    "error": str(exc),
                    "warnings": [],
                }
    finally:
        for upload in files:
            await upload.close()

    pipeline = build_pipeline()
    semaphore = asyncio.Semaphore(settings.batch_concurrency)
    outcomes = await asyncio.gather(
        *(_process_prepared_upload(prepared, pipeline, semaphore) for prepared in prepared_uploads)
    )
    processed_by_index = {index: (processed, result) for index, processed, result in outcomes}

    rows: list[dict[str, object]] = []
    line_items: list[dict[str, object]] = []
    results: list[dict[str, object]] = []
    for index, upload in enumerate(files):
        if index in read_errors:
            results.append(read_errors[index])
            continue
        processed, result = processed_by_index[index]
        results.append(result)
        if processed is not None:
            rows.append(processed.row)
            line_items.extend(processed.line_items)

    download_url = None
    if rows:
        token = f"{uuid.uuid4().hex}.xlsx"
        rows_to_xlsx(rows, line_items, EXPORTS_DIR / token)
        download_url = f"/download/{token}"
    return {
        "rows": rows,
        "line_items": line_items,
        "results": results,
        "download_url": download_url,
    }


@app.get("/download/{token}")
def download(token: str):
    settings = get_settings()
    cleanup_exports(settings.export_ttl_seconds)
    path = EXPORTS_DIR / os.path.basename(token)
    if not path.is_file() or path.suffix != ".xlsx":
        raise HTTPException(status_code=404, detail="The export was not found or has expired.")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="invoices.xlsx",
    )


if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
