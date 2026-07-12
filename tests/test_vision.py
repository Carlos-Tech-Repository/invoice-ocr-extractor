from backend.vision import _parse_vision_payload


def test_structured_vision_payload_preserves_transcript_and_route():
    transcript, route = _parse_vision_payload(
        '{"transcript":"Invoice #42\\nTotal $10", "document_type":"invoice", '
        '"is_invoice_or_bill":true, "is_multi_invoice_packet":false, "review_note":""}'
    )
    assert transcript == "Invoice #42\nTotal $10"
    assert route.document_type == "invoice"
    assert route.is_invoice_or_bill is True


def test_unstructured_vision_payload_keeps_text_and_flags_review():
    transcript, route = _parse_vision_payload("Invoice #42\nTotal $10")
    assert transcript == "Invoice #42\nTotal $10"
    assert route.document_type == "other"
    assert "Routing metadata" in route.review_note
