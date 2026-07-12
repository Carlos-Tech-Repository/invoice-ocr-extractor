# Instructions for coding agents

Read this entire file before installing, changing, or running the project. These
instructions are intentionally explicit so that a minimally capable coding agent can
complete a safe local installation.

## Objective

Install a small local macOS/Windows application for a bookkeeper. The bookkeeper
must be able to double-click **Invoice OCR Extractor** on the Desktop and use the
browser UI without returning to a terminal.

Every document must follow this pipeline:

1. A vision-capable model reads the PDF, JPG, JPEG, or PNG and returns a faithful
   transcript plus document-routing metadata.
2. LangExtract performs the final header and line-item extraction from that
   transcript.
3. The app returns reviewable rows and an Excel download.

## Mandatory installation procedure

Follow these steps in order. Do not skip a step.

1. Identify macOS or Windows and run `setup.sh` or `setup.ps1` from the repository
   root only after you know whether the requested provider is already supported.
2. Explain briefly that uploaded documents are sent to the selected AI provider.
3. Ask the user for all three configuration choices:
   - AI provider;
   - vision model (and, only if they want a different one, extraction model);
   - the minimum credential mechanism required by that provider.
4. Suggest, but do not silently select, either `google/gemini-2.5-flash` through
   OpenRouter or `gemini-2.5-flash` through Google AI Studio.
5. If the provider is not `gemini`, `openrouter`, or the documented
   `openai_compatible` contract, follow the provider adaptation protocol below
   before running setup.
6. Never print, paste into chat, commit, or log a credential. The normal installer
   prompts privately and writes only local `.env` configuration.
7. Pass the chosen provider/model to setup so it does not ask the bookkeeper twice.
   For example: `./setup.sh --provider openrouter --vision-model
   google/gemini-2.5-flash`. Setup asks privately only for the credential. On
   Windows, use the same arguments with `./setup.ps1` in PowerShell.
8. Run setup. It automatically runs `evals/run_synthetic_validation.py` for both
   included fixtures. It is a real provider call and may incur a small cost. It must
   pass before the installer creates the Desktop launcher.
9. Confirm that the Desktop launcher opens `http://127.0.0.1:8099` and that the
   `/health` endpoint is healthy.
10. Tell the user that `evals/run_stress_test.py` is optional and was not run unless
   they explicitly asked for it.

## Provider adaptation protocol

The user may select any provider or model, but do not falsely claim that every API
works without an adapter.

- `gemini` and `openrouter` are implemented provider routes.
- `openai_compatible` is a best-effort route for endpoints that accept the required
  Chat Completions image/PDF input and work with LangExtract's OpenAI-compatible
  configuration.
- For a provider not covered by those routes (for example AWS Bedrock), inspect its
  current official documentation, add a small `VisionReader` adapter and the needed
  LangExtract model configuration, keep credentials local, add unit tests, and run
  the synthetic PDF-and-image validation.
- AWS and similar providers can require a region and credential profile or role,
  rather than a single API key. Ask only for the required credential mechanism.
- A provider/model is not considered installed until both public synthetic fixtures
  pass. Do not change the invoice schema or UI merely to hide a provider failure.

Read [docs/PROVIDERS.md](docs/PROVIDERS.md) before changing provider code.

## Architecture boundaries

This public project deliberately does **not** include a local OCR stack, PaddleOCR,
Poppler runtime dependency, Conda, vendor YAML templates, or any legacy pipeline.
Do not add them unless the user explicitly approves an architectural migration.

Keep `backend/schema.py` as the source of truth for field order and labels. Return a
result for every uploaded file; one provider error must not cancel the batch. Preserve
ambiguous numeric slash dates instead of guessing locale.

## Testing rules

- Unit tests: `uv sync --group dev` then `uv run pytest -m "not live"`.
- Synthetic installation validation: `uv run --no-sync python
  evals/run_synthetic_validation.py`. It calls the configured provider on one public
  PDF and one public PNG.
- Stress test: run only when the user explicitly asks, with `--confirm-live-run`.
  It is never part of setup or GitHub Actions.
- Never use real invoices, R2/Cloudflare samples, user exports, or private data in
  public tests or CI.

## Secrets and release hygiene

- Never print, copy into source, commit, or log API keys.
- `.env`, exports, uploads, logs, reports, transcripts, screenshots with financial
  data, and all private sample directories stay out of Git.
- `Legacy/` remains a private local archive and is not source material for the
  public repository.
- Before publishing, create a fresh Git history containing only the cleaned public
  tree. Do not publish the current legacy repository history.

## Code quality

Run the non-live test suite and Ruff after changes. Keep provider errors actionable
without embedding raw provider responses or credentials. Update README and provider
documentation whenever installation behavior changes.
