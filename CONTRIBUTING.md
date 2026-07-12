# Contributing

Thank you for helping improve Invoice OCR Extractor.

## Before opening a pull request

1. Keep all documentation, interface text, comments, and test names in English.
2. Never add real invoices, credentials, exports, provider logs, or customer data.
   Use only the fictional public fixtures in `evals/fixtures/`.
3. Preserve the architecture boundary: a vision-capable model creates the faithful
   document transcript and route; LangExtract performs the final field extraction.
4. Do not add PaddleOCR, Poppler, Conda, or vendor YAML templates from the private
   legacy project.
5. Run the local checks:

```bash
uv sync --group dev
uv run pytest -m "not live"
uv run ruff check .
uv run ruff format --check .
```

## Changes that call a provider

Live calls are opt-in. Use only the public synthetic PDF and PNG, configure a
credential locally, and run:

```bash
uv run python evals/run_synthetic_validation.py
```

Do not commit `.env`, test exports, or generated evaluation reports.

## Provider support

Provider changes must document the required credential and any provider-specific
settings in `docs/PROVIDERS.md`. They must keep the installer interactive,
avoid printing secrets, and pass the synthetic validation with the supported route.
