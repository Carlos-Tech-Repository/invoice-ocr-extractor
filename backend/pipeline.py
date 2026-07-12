"""Vision-to-LangExtract pipeline and conservative bookkeeping normalization."""

from __future__ import annotations

import datetime as dt
import os
import re
from dataclasses import dataclass, field

from .extractor import FieldExtractor
from .schema import (
    AMOUNT_FIELDS,
    DATE_FIELDS,
    FIELD_ORDER,
    LINE_ITEM_AMOUNT_FIELDS,
    LINE_ITEM_FIELD_ORDER,
)
from .vision import DocumentRoute, VisionReader


@dataclass(frozen=True)
class ProcessedDocument:
    row: dict[str, object]
    warnings: list[str]
    vision_model: str
    extraction_model: str
    transcript_chars: int
    line_items: list[dict[str, object]] = field(default_factory=list)


class InvoicePipeline:
    def __init__(self, vision_reader: VisionReader, extractor: FieldExtractor):
        self.vision_reader = vision_reader
        self.extractor = extractor

    def process(self, document: bytes, filename: str, media_type: str) -> ProcessedDocument:
        vision = self.vision_reader.read(document, filename, media_type)
        extracted = self.extractor.extract(vision.transcript)
        # Preserve the document and its review flag, but never collapse multiple
        # invoices into fabricated header values or one combined item list.
        if vision.route.is_multi_invoice_packet:
            row = normalize_fields({}, filename, vision.route)
            line_items: list[dict[str, object]] = []
        else:
            row = normalize_fields(extracted.fields, filename, vision.route)
            line_items = normalize_line_items(extracted.line_items, row)
        warnings = list(extracted.warnings)
        if not vision.route.is_invoice_or_bill:
            warnings.append(f"Routed as '{vision.route.document_type}', not an invoice or bill.")
        if vision.route.is_multi_invoice_packet:
            warnings.append("Multiple invoices detected; do not treat this upload as one invoice.")
        if vision.route.review_note:
            warnings.append(vision.route.review_note)
        return ProcessedDocument(
            row=row,
            line_items=line_items,
            warnings=list(dict.fromkeys(warnings)),
            vision_model=vision.model,
            extraction_model=extracted.model,
            transcript_chars=len(vision.transcript),
        )


def normalize_fields(
    raw: dict[str, object], source_file: str, route: DocumentRoute | None = None
) -> dict[str, object]:
    """Map LangExtract fields and vision routing to Excel-safe values without inference."""
    row: dict[str, object] = {key: "" for key in FIELD_ORDER}
    row["source_file"] = os.path.basename(source_file)
    route = route or DocumentRoute()
    row.update(
        {
            "document_type": route.document_type,
            "is_invoice_or_bill": route.is_invoice_or_bill,
            "is_multi_invoice_packet": route.is_multi_invoice_packet,
            "review_notes": route.review_note,
        }
    )
    for key, value in raw.items():
        if key in row:
            row[key] = _coerce(key, value)
    return row


def normalize_line_items(
    raw_items: list[dict[str, str]], invoice_row: dict[str, object]
) -> list[dict[str, object]]:
    normalized: list[dict[str, object]] = []
    for index, raw in enumerate(raw_items, start=1):
        item: dict[str, object] = {key: "" for key in LINE_ITEM_FIELD_ORDER}
        item["source_file"] = invoice_row["source_file"]
        item["invoice_number"] = invoice_row["invoice_number"]
        item["line_number"] = index
        field_map = {
            "description": "description",
            "item_code": "item_code",
            "quantity": "quantity",
            "unit": "unit",
            "unit_price": "unit_price",
            "subtotal_or_amount": "line_subtotal_or_amount",
            "tax_rate": "tax_rate",
            "tax_amount": "tax_amount",
            "discount_amount": "discount_amount",
            "total": "line_total",
        }
        for extracted_field, output_field in field_map.items():
            value = raw.get(extracted_field, "")
            item[output_field] = _coerce_line_item(output_field, value)
        if (
            item["description"] or item["line_total"] or item["line_subtotal_or_amount"]
        ) and not _is_summary_line(item["description"]):
            normalized.append(item)
    return normalized


def _is_summary_line(description: object) -> bool:
    """Reject financial-summary rows that should remain in the invoice header."""
    text = re.sub(r"[^a-z0-9]+", " ", str(description or "").lower()).strip()
    summary_prefixes = (
        "subtotal",
        "tax",
        "vat",
        "total",
        "amount due",
        "balance due",
        "balance",
        "amount paid",
        "payment",
        "credit applied",
        "discount",
        "shipping",
        "freight",
        "delivery",
        "service fee",
        "handling",
        "surcharge",
    )
    return any(text == prefix or text.startswith(f"{prefix} ") for prefix in summary_prefixes)


def _coerce(key: str, value: object) -> object:
    if value is None or value == "":
        return ""
    if key in AMOUNT_FIELDS:
        return _to_amount(value)
    if key in DATE_FIELDS:
        return _to_iso_date(value)
    if key == "currency":
        return str(value).strip().upper()
    return str(value).strip()


def _coerce_line_item(key: str, value: object) -> object:
    if value is None or value == "":
        return ""
    if key in LINE_ITEM_AMOUNT_FIELDS:
        return _to_amount(value)
    return str(value).strip()


def _to_amount(value: object) -> object:
    if isinstance(value, (int, float)):
        return value
    text = str(value).strip().replace("(", "-").replace(")", "")
    match = re.search(r"[-+]?\d{1,3}(?:,\d{3})*(?:\.\d+)?|[-+]?\d+(?:\.\d+)?", text)
    if not match:
        return str(value).strip()
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return str(value).strip()


def _to_iso_date(value: object) -> str:
    """Normalize only unambiguous dates; numeric slash dates remain source-faithful."""
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    text = str(value).strip()
    for pattern in ("%Y-%m-%d", "%Y/%m/%d", "%b %d, %Y", "%B %d, %Y"):
        try:
            return dt.datetime.strptime(text, pattern).date().isoformat()
        except ValueError:
            pass
    return text
