"""Vision adapters that transcribe and route financial documents in one call."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Protocol

import httpx

from .config import Settings
from .errors import VisionError

DOCUMENT_TYPES = {
    "invoice",
    "receipt",
    "credit_note",
    "purchase_order",
    "statement",
    "table",
    "form",
    "letter",
    "other",
}

VISION_PROMPT = """Read this financial document carefully and return JSON only, with
exactly these keys:
{
  "transcript": "faithful plain-text transcription of all visible and embedded content",
  "document_type": "one of invoice, receipt, credit_note, purchase_order, statement, table, form, letter, other",
  "is_invoice_or_bill": true,
  "is_multi_invoice_packet": false,
  "review_note": "short note only when a human should review a special case"
}

For transcript, preserve original reading order as much as possible. Include headers,
line-item tables, totals, taxes, currencies, identifiers, dates, terms, and footer
text. Do not translate, calculate, normalize, or omit financial content. Use
"[illegible]" only for text that cannot be read.

For routing, classify what is visually present. Set is_multi_invoice_packet=true when
the file contains more than one distinct invoice or bill; do not collapse them into
one. A checkout/order summary is not an invoice unless it is explicitly issued as a
bill or invoice. Never put personal addresses, payment instructions, or values in
review_note unless they are needed to explain why the document needs review."""


@dataclass(frozen=True)
class DocumentRoute:
    document_type: str = "other"
    is_invoice_or_bill: bool = False
    is_multi_invoice_packet: bool = False
    review_note: str = ""


@dataclass(frozen=True)
class VisionResult:
    transcript: str
    model: str
    route: DocumentRoute = DocumentRoute()


class VisionReader(Protocol):
    def read(self, document: bytes, filename: str, media_type: str) -> VisionResult:
        """Return a source-faithful transcript and document routing metadata."""


def _coerce_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes"}


def _parse_vision_payload(content: object) -> tuple[str, DocumentRoute]:
    """Parse a structured vision response, preserving a useful fallback transcript."""
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") if isinstance(part, dict) else str(part) for part in content
        )
    text = str(content or "").strip()
    if not text:
        return "", DocumentRoute(review_note="Vision model returned no content.")

    candidate = text
    if candidate.startswith("```"):
        candidate = candidate.split("\n", 1)[-1]
        candidate = candidate.rsplit("```", 1)[0].strip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        return text, DocumentRoute(
            review_note="Routing metadata was unavailable; review the document type."
        )

    transcript = str(payload.get("transcript") or "").strip()
    if not transcript:
        return "", DocumentRoute(review_note="Vision JSON did not include a transcript.")
    document_type = str(payload.get("document_type") or "other").strip().lower()
    if document_type not in DOCUMENT_TYPES:
        document_type = "other"
    route = DocumentRoute(
        document_type=document_type,
        is_invoice_or_bill=_coerce_bool(payload.get("is_invoice_or_bill")),
        is_multi_invoice_packet=_coerce_bool(payload.get("is_multi_invoice_packet")),
        review_note=str(payload.get("review_note") or "").strip(),
    )
    return transcript, route


class GeminiVisionReader:
    def __init__(self, settings: Settings):
        self.settings = settings

    def read(self, document: bytes, filename: str, media_type: str) -> VisionResult:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=self.settings.api_key)
            response = client.models.generate_content(
                model=self.settings.vision_model,
                contents=[
                    VISION_PROMPT,
                    types.Part.from_bytes(data=document, mime_type=media_type),
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0,
                    max_output_tokens=32768,
                ),
            )
            transcript, route = _parse_vision_payload(response.text)
        except Exception as exc:
            raise VisionError(f"Gemini could not read '{filename}': {type(exc).__name__}.") from exc
        if not transcript:
            raise VisionError(f"Gemini returned no readable text for '{filename}'.")
        return VisionResult(transcript=transcript, model=self.settings.vision_model, route=route)


class OpenAICompatibleVisionReader:
    """Chat Completions-compatible vision reader used by OpenRouter and similar APIs."""

    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def endpoint(self) -> str:
        return f"{self.settings.openai_base_url}/chat/completions"

    def read(self, document: bytes, filename: str, media_type: str) -> VisionResult:
        data_url = f"data:{media_type};base64,{base64.b64encode(document).decode('ascii')}"
        if media_type == "application/pdf":
            file_part = {"type": "file", "file": {"filename": filename, "file_data": data_url}}
        else:
            file_part = {"type": "image_url", "image_url": {"url": data_url}}

        payload: dict = {
            "model": self.settings.vision_model,
            "messages": [
                {"role": "user", "content": [{"type": "text", "text": VISION_PROMPT}, file_part]}
            ],
            "temperature": 0,
            # A short default response truncates the JSON transcript for long PDFs.
            "max_tokens": 32768,
            "response_format": {"type": "json_object"},
        }
        if (
            self.settings.provider == "openrouter"
            and media_type == "application/pdf"
            and self.settings.openrouter_pdf_engine
        ):
            payload["plugins"] = [
                {
                    "id": "file-parser",
                    "pdf": {"engine": self.settings.openrouter_pdf_engine},
                }
            ]

        last_error = "no usable assistant message"
        for _attempt in range(2):
            try:
                response = httpx.post(
                    self.endpoint,
                    headers={
                        "Authorization": f"Bearer {self.settings.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                    timeout=120,
                )
                response.raise_for_status()
                body = response.json()
                choices = body.get("choices") or []
                message = choices[0].get("message") if choices else None
                if not isinstance(message, dict):
                    last_error = "provider returned no assistant message"
                    continue
                transcript, route = _parse_vision_payload(message.get("content"))
                if transcript:
                    return VisionResult(
                        transcript=transcript, model=self.settings.vision_model, route=route
                    )
                last_error = "provider returned no readable text"
            except httpx.HTTPStatusError as exc:
                last_error = f"HTTP {exc.response.status_code}"
            except Exception as exc:
                last_error = type(exc).__name__
        provider_label = "OpenRouter" if self.settings.provider == "openrouter" else "provider"
        raise VisionError(f"{provider_label} could not read '{filename}': {last_error}.")


class OpenRouterVisionReader(OpenAICompatibleVisionReader):
    """Backward-compatible named reader for the tested OpenRouter path."""


def build_vision_reader(settings: Settings) -> VisionReader:
    if settings.provider == "gemini":
        return GeminiVisionReader(settings)
    if settings.provider == "openrouter":
        return OpenRouterVisionReader(settings)
    return OpenAICompatibleVisionReader(settings)
