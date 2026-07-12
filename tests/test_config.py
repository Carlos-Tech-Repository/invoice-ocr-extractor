import pytest

import backend.config as config
from backend.config import ConfigurationError, Settings


def test_settings_require_explicit_provider_and_vision_model(monkeypatch):
    monkeypatch.setattr(config, "load_env", lambda: None)
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("VISION_MODEL", raising=False)
    with pytest.raises(ConfigurationError, match="LLM_PROVIDER is required"):
        config.get_settings()


def test_openai_compatible_route_has_local_base_url():
    settings = Settings(
        provider="openai_compatible",
        vision_model="vision-model",
        extraction_model="extraction-model",
        gemini_api_key=None,
        openrouter_api_key=None,
        openrouter_pdf_engine=None,
        max_upload_bytes=1,
        max_batch_files=1,
        max_batch_bytes=1,
        batch_concurrency=1,
        export_ttl_seconds=1,
        openai_compatible_api_key="test-key",
        openai_compatible_base_url="https://provider.example/v1/",
    )
    assert settings.api_key == "test-key"
    assert settings.openai_base_url == "https://provider.example/v1"
