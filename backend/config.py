"""Small, dependency-free configuration loader for local installs."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .errors import ConfigurationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_ROOT / ".env"


def load_env(path: Path = ENV_PATH) -> None:
    """Load a simple ``KEY=value`` .env file without overriding real env vars."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _positive_int(name: str, default: int) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a whole number.") from exc
    if value <= 0:
        raise ConfigurationError(f"{name} must be greater than zero.")
    return value


@dataclass(frozen=True)
class Settings:
    provider: str
    vision_model: str
    extraction_model: str
    gemini_api_key: str | None
    openrouter_api_key: str | None
    openrouter_pdf_engine: str | None
    max_upload_bytes: int
    max_batch_files: int
    max_batch_bytes: int
    batch_concurrency: int
    export_ttl_seconds: int
    openai_compatible_api_key: str | None = None
    openai_compatible_base_url: str | None = None

    @property
    def api_key(self) -> str:
        if self.provider == "gemini":
            key = self.gemini_api_key
            key_name = "GEMINI_API_KEY"
        elif self.provider == "openrouter":
            key = self.openrouter_api_key
            key_name = "OPENROUTER_API_KEY"
        elif self.provider == "openai_compatible":
            key = self.openai_compatible_api_key
            key_name = "OPENAI_COMPATIBLE_API_KEY"
        else:  # guarded in get_settings; keeps type checkers exhaustive
            raise ConfigurationError(f"Unsupported LLM_PROVIDER: {self.provider}")
        if not key:
            raise ConfigurationError(
                f"{key_name} is not set. Copy .env.example to .env and add your key."
            )
        return key

    @property
    def openai_base_url(self) -> str:
        """Base URL for a Chat Completions-compatible provider."""
        if self.provider == "openrouter":
            return "https://openrouter.ai/api/v1"
        if self.provider == "openai_compatible":
            if not self.openai_compatible_base_url:
                raise ConfigurationError(
                    "OPENAI_COMPATIBLE_BASE_URL is required for LLM_PROVIDER=openai_compatible."
                )
            return self.openai_compatible_base_url.rstrip("/")
        raise ConfigurationError(f"{self.provider} does not use an OpenAI-compatible base URL.")


def get_settings() -> Settings:
    load_env()
    provider = os.environ.get("LLM_PROVIDER", "").strip().lower()
    provider = {"google": "gemini"}.get(provider, provider)
    if provider not in {"gemini", "openrouter", "openai_compatible"}:
        raise ConfigurationError(
            "LLM_PROVIDER is required and must be 'gemini', 'openrouter', or "
            "'openai_compatible'. Read docs/PROVIDERS.md before configuring another provider."
        )

    vision_model = os.environ.get("VISION_MODEL", "").strip()
    if not vision_model:
        raise ConfigurationError(
            "VISION_MODEL is required. Choose a vision-capable model during setup."
        )
    upload_mb = _positive_int("MAX_UPLOAD_MB", 20)
    batch_upload_mb = _positive_int("MAX_BATCH_UPLOAD_MB", 100)
    batch_files = _positive_int("MAX_BATCH_FILES", 50)
    batch_concurrency = _positive_int("BATCH_CONCURRENCY", 3)
    export_hours = _positive_int("EXPORT_TTL_HOURS", 24)
    return Settings(
        provider=provider,
        vision_model=vision_model,
        extraction_model=os.environ.get("EXTRACTION_MODEL", vision_model).strip() or vision_model,
        gemini_api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"),
        openrouter_api_key=os.environ.get("OPENROUTER_API_KEY"),
        openrouter_pdf_engine=os.environ.get("OPENROUTER_PDF_ENGINE", "native").strip() or None,
        max_upload_bytes=upload_mb * 1024 * 1024,
        max_batch_files=batch_files,
        max_batch_bytes=batch_upload_mb * 1024 * 1024,
        batch_concurrency=batch_concurrency,
        export_ttl_seconds=export_hours * 60 * 60,
        openai_compatible_api_key=os.environ.get("OPENAI_COMPATIBLE_API_KEY"),
        openai_compatible_base_url=os.environ.get("OPENAI_COMPATIBLE_BASE_URL"),
    )
