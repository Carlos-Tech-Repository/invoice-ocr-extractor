"""Canonical bookkeeping schema shared by the extractor, API and Excel writer."""

# `Invoices` always has one row per uploaded document. Routing fields come from
# the vision stage; every financial field is extracted by LangExtract.
FIELD_ORDER = [
    "source_file",
    "document_type",
    "is_invoice_or_bill",
    "is_multi_invoice_packet",
    "vendor_name",
    "vendor_tax_id",
    "recipient_name",
    "recipient_tax_id",
    "ship_to_name",
    "invoice_number",
    "invoice_date",
    "due_date",
    "service_period_start",
    "service_period_end",
    "po_number",
    "order_number",
    "supplier_reference",
    "account_number",
    "payment_terms",
    "currency",
    "subtotal",
    "discount_amount",
    "shipping_amount",
    "service_fee_amount",
    "tax_amount",
    "tax_rate",
    "total_amount",
    "amount_paid",
    "amount_due",
    "payment_status",
    "description_summary",
    "review_notes",
]

# These are final fields produced by LangExtract. Do not put routing decisions
# here: document classification is intentionally made by the vision stage.
HEADER_EXTRACTED_FIELDS = [
    field
    for field in FIELD_ORDER
    if field
    not in {
        "source_file",
        "document_type",
        "is_invoice_or_bill",
        "is_multi_invoice_packet",
        "review_notes",
    }
]

# Repeated extractions are aligned by appearance order into the `Line Items`
# sheet. A document with no detected line items still appears in `Invoices`.
LINE_ITEM_EXTRACTION_FIELDS = [
    "line_description",
    "line_item_code",
    "line_quantity",
    "line_unit",
    "line_unit_price",
    "line_subtotal_or_amount",
    "line_tax_rate",
    "line_tax_amount",
    "line_discount_amount",
    "line_total",
]

EXTRACTED_FIELDS = HEADER_EXTRACTED_FIELDS + LINE_ITEM_EXTRACTION_FIELDS

LINE_ITEM_FIELD_ORDER = [
    "source_file",
    "invoice_number",
    "line_number",
    "description",
    "item_code",
    "quantity",
    "unit",
    "unit_price",
    "line_subtotal_or_amount",
    "tax_rate",
    "tax_amount",
    "discount_amount",
    "line_total",
]

COLUMN_LABELS = {
    "source_file": "Source File",
    "document_type": "Document Type",
    "is_invoice_or_bill": "Is Invoice / Bill",
    "is_multi_invoice_packet": "Multiple Invoices Detected",
    "vendor_name": "Supplier / Vendor",
    "vendor_tax_id": "Supplier Tax ID",
    "recipient_name": "Bill To / Recipient",
    "recipient_tax_id": "Recipient Tax ID",
    "ship_to_name": "Ship To",
    "invoice_number": "Invoice / Bill Number",
    "invoice_date": "Invoice / Bill Date",
    "due_date": "Due Date",
    "service_period_start": "Service Period Start",
    "service_period_end": "Service Period End",
    "po_number": "PO Number",
    "order_number": "Order Number",
    "supplier_reference": "Supplier Reference",
    "account_number": "Account Number",
    "payment_terms": "Payment Terms",
    "currency": "Currency",
    "subtotal": "Subtotal",
    "discount_amount": "Discount",
    "shipping_amount": "Shipping",
    "service_fee_amount": "Service Fee / Surcharge",
    "tax_amount": "Tax Amount",
    "tax_rate": "Tax Rate",
    "total_amount": "Invoice Total",
    "amount_paid": "Amount Paid / Credit Applied",
    "amount_due": "Amount Due",
    "payment_status": "Payment Status",
    "description_summary": "Primary Description",
    "review_notes": "Review Notes",
}

LINE_ITEM_COLUMN_LABELS = {
    "source_file": "Source File",
    "invoice_number": "Invoice / Bill Number",
    "line_number": "Line #",
    "description": "Description",
    "item_code": "Item Code",
    "quantity": "Quantity",
    "unit": "Unit",
    "unit_price": "Unit Price",
    "line_subtotal_or_amount": "Line Amount Before Tax",
    "tax_rate": "Line Tax Rate",
    "tax_amount": "Line Tax Amount",
    "discount_amount": "Line Discount",
    "line_total": "Line Total",
}

AMOUNT_FIELDS = {
    "subtotal",
    "discount_amount",
    "shipping_amount",
    "service_fee_amount",
    "tax_amount",
    "total_amount",
    "amount_paid",
    "amount_due",
}
LINE_ITEM_AMOUNT_FIELDS = {
    "unit_price",
    "line_subtotal_or_amount",
    "tax_amount",
    "discount_amount",
    "line_total",
}
DATE_FIELDS = {"invoice_date", "due_date", "service_period_start", "service_period_end"}
