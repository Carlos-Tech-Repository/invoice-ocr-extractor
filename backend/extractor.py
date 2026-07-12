"""LangExtract configuration for grounded bookkeeping fields and line items."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Protocol

import langextract as lx
from langextract.factory import ModelConfig

from .config import Settings
from .errors import ExtractionError
from .schema import HEADER_EXTRACTED_FIELDS, LINE_ITEM_EXTRACTION_FIELDS

INVOICE_PROMPT = (
    """Extract bookkeeping fields from this financial-document
transcript. Copy values exactly from the transcript: do not translate, calculate,
standardize, infer, or fill missing fields. Return only the permitted fields.

Header-field rules:
- vendor_name is the issuer/supplier charging for the document, never the Bill To or
  Ship To party. recipient_name is the Bill To/customer/recipient.
- invoice_number is an explicit invoice, bill, tax-invoice, or receipt number. Never
  use a transaction ID, payment-gateway ID, account number, order number, or PO as
  invoice_number.
- invoice_date is an explicit invoice/bill/issue date; do not use a service, order,
  payment, delivery, admission, or transaction date as a substitute.
- total_amount is the gross document total before payments, credits, or the remaining
  balance. amount_paid is an explicit paid/credited/applied amount. amount_due is the
  remaining payable balance. Do not substitute one for another.
- Treat labels such as Credit Applied, Credit Used, Payment Received, Paid Amount, and
  Advance Payment as amount_paid when they explicitly state a monetary amount.
- payment_status may be PAID, UNPAID, or PARTIALLY PAID only when the transcript
  explicitly states that status or establishes it with a paid/credit amount and a
  zero/non-zero amount due. Do not guess a status when those facts are absent.
- shipping_amount is an explicit shipping/freight/delivery charge. service_fee_amount
  is an explicit service, handling, convenience, processing, or surcharge fee.
- tax_rate is an explicit document-level percentage such as VAT 5% or Sales Tax 8.25%.
  tax_amount is the document-level tax total, not a tax amount from one line item.
- description_summary is the primary item, service, or charge description as a short
  source phrase; it is not an invented summary.
- payment_status must be an explicit source label such as PAID, UNPAID, or PARTIALLY
  PAID. Leave it absent when only an amount is shown.

Line-item rules:
- Emit each repeated line_item_* field once per true billable line, in the same order
  the lines appear. Do not emit subtotal, tax, total, payment, balance, or blank rows
  as line items.
- Keep each item field grounded in the source; leave an individual line field absent
  instead of copying a value from another line.

Permitted header fields: """
    + ", ".join(HEADER_EXTRACTED_FIELDS)
    + ".\nPermitted line-item fields: "
    + ", ".join(LINE_ITEM_EXTRACTION_FIELDS)
    + "."
)

EXAMPLES = [
    lx.data.ExampleData(
        text=(
            "ACME OFFICE SUPPLIES LLC\n"
            "Tax ID: 45-6789012\n"
            "Invoice #INV-2024-0042\n"
            "Invoice Date: March 15, 2024\n"
            "Due Date: April 14, 2024\n"
            "Bill To: Northwind Operations\n"
            "PO Number: PO-9981\n"
            "Terms: Net 30\n"
            "Printer paper 2 reams $20.00 $40.00\n"
            "Ink cartridge 1 each $5.00 $5.00\n"
            "Subtotal $45.00\nSales Tax 8.25% $3.71\n"
            "Invoice Total $48.71 USD\nAmount Paid $0.00\nAmount Due $48.71"
        ),
        extractions=[
            lx.data.Extraction("vendor_name", "ACME OFFICE SUPPLIES LLC"),
            lx.data.Extraction("vendor_tax_id", "45-6789012"),
            lx.data.Extraction("invoice_number", "INV-2024-0042"),
            lx.data.Extraction("invoice_date", "March 15, 2024"),
            lx.data.Extraction("due_date", "April 14, 2024"),
            lx.data.Extraction("recipient_name", "Northwind Operations"),
            lx.data.Extraction("po_number", "PO-9981"),
            lx.data.Extraction("payment_terms", "Net 30"),
            lx.data.Extraction("currency", "USD"),
            lx.data.Extraction("subtotal", "$45.00"),
            lx.data.Extraction("tax_amount", "$3.71"),
            lx.data.Extraction("tax_rate", "8.25%"),
            lx.data.Extraction("total_amount", "$48.71"),
            lx.data.Extraction("amount_paid", "$0.00"),
            lx.data.Extraction("amount_due", "$48.71"),
            lx.data.Extraction("description_summary", "Printer paper"),
            lx.data.Extraction("line_description", "Printer paper"),
            lx.data.Extraction("line_quantity", "2"),
            lx.data.Extraction("line_unit", "reams"),
            lx.data.Extraction("line_unit_price", "$20.00"),
            lx.data.Extraction("line_total", "$40.00"),
            lx.data.Extraction("line_description", "Ink cartridge"),
            lx.data.Extraction("line_quantity", "1"),
            lx.data.Extraction("line_unit", "each"),
            lx.data.Extraction("line_unit_price", "$5.00"),
            lx.data.Extraction("line_total", "$5.00"),
        ],
    ),
    lx.data.ExampleData(
        text=(
            "RIVERSIDE CAFE\nReceipt 5829\n04/22/2024 13:45\n"
            "Coffee $3.50\nSandwich $12.00\nSubtotal $15.50\nTax $1.47\n"
            "Total $16.97 CAD\nPaid $16.97\nBalance $0.00\nStatus: PAID"
        ),
        extractions=[
            lx.data.Extraction("vendor_name", "RIVERSIDE CAFE"),
            lx.data.Extraction("invoice_number", "5829"),
            lx.data.Extraction("invoice_date", "04/22/2024"),
            lx.data.Extraction("currency", "CAD"),
            lx.data.Extraction("subtotal", "$15.50"),
            lx.data.Extraction("tax_amount", "$1.47"),
            lx.data.Extraction("total_amount", "$16.97"),
            lx.data.Extraction("amount_paid", "$16.97"),
            lx.data.Extraction("amount_due", "$0.00"),
            lx.data.Extraction("payment_status", "PAID"),
            lx.data.Extraction("description_summary", "Coffee"),
            lx.data.Extraction("line_description", "Coffee"),
            lx.data.Extraction("line_total", "$3.50"),
            lx.data.Extraction("line_description", "Sandwich"),
            lx.data.Extraction("line_total", "$12.00"),
        ],
    ),
]


@dataclass(frozen=True)
class ExtractionResult:
    fields: dict[str, str]
    warnings: list[str]
    model: str
    line_items: list[dict[str, str]] = field(default_factory=list)


class FieldExtractor(Protocol):
    def extract(self, transcript: str) -> ExtractionResult:
        """Extract grounded bookkeeping fields from a vision transcript."""


def _line_items_from_values(values: dict[str, list[str]]) -> tuple[list[dict[str, str]], list[str]]:
    count = max((len(items) for items in values.values()), default=0)
    if not count:
        return [], []
    warnings: list[str] = []
    non_empty_lengths = {field: len(items) for field, items in values.items() if items}
    lengths = set(non_empty_lengths.values())
    if len(lengths) > 1:
        warnings.append("Line-item field counts differ; review line-item alignment.")

    items: list[dict[str, str]] = []
    for index in range(count):
        item = {
            field.removeprefix("line_"): values[field][index] if index < len(values[field]) else ""
            for field in LINE_ITEM_EXTRACTION_FIELDS
        }
        if item["description"] or item["total"] or item["subtotal_or_amount"]:
            items.append(item)
    return items, warnings


class LangExtractInvoiceExtractor:
    def __init__(self, settings: Settings):
        self.settings = settings

    def extract(self, transcript: str) -> ExtractionResult:
        try:
            result = self._run(transcript)
        except Exception as exc:
            raise ExtractionError(
                f"LangExtract could not extract the bookkeeping fields: {type(exc).__name__}."
            ) from exc

        fields: dict[str, str] = {}
        line_values: dict[str, list[str]] = defaultdict(list)
        warnings: list[str] = []
        allowed_headers = set(HEADER_EXTRACTED_FIELDS)
        allowed_lines = set(LINE_ITEM_EXTRACTION_FIELDS)
        for extraction in result.extractions:
            field_name = getattr(extraction, "extraction_class", None)
            value = getattr(extraction, "extraction_text", None)
            if not field_name or not value:
                continue
            value = str(value).strip()
            if field_name in allowed_headers and field_name not in fields:
                fields[field_name] = value
            elif field_name in allowed_lines:
                line_values[field_name].append(value)
            else:
                continue
            if getattr(extraction, "char_interval", None) is None:
                warnings.append(f"{field_name} could not be grounded in the transcript.")

        line_items, line_warnings = _line_items_from_values(line_values)
        warnings.extend(line_warnings)
        if not fields:
            warnings.append(
                "No bookkeeping fields were found. Review the document and transcript quality."
            )
        return ExtractionResult(
            fields=fields,
            line_items=line_items,
            warnings=list(dict.fromkeys(warnings)),
            model=self.settings.extraction_model,
        )

    def _run(self, transcript: str):
        common = {
            "text_or_documents": transcript,
            "prompt_description": INVOICE_PROMPT,
            "examples": EXAMPLES,
            "max_workers": 1,
        }
        if self.settings.provider == "gemini":
            return lx.extract(
                **common,
                model_id=self.settings.extraction_model,
                api_key=self.settings.api_key,
            )

        config = ModelConfig(
            model_id=self.settings.extraction_model,
            provider="openai",
            provider_kwargs={
                "api_key": self.settings.api_key,
                "base_url": self.settings.openai_base_url,
            },
        )
        return lx.extract(**common, config=config)
