# Provider and model configuration

The application has no automatic provider/model default. A coding agent must ask the
user which provider and vision-capable model they want, then configure only the
credential mechanism that provider requires.

## Included routes

| Route | Configuration | Notes |
| --- | --- | --- |
| `openrouter` | `OPENROUTER_API_KEY`, model IDs such as `google/gemini-2.5-flash` | Recommended starting route because it can expose multiple models through one credential. |
| `gemini` | `GEMINI_API_KEY`, model IDs such as `gemini-2.5-flash` | Direct Google AI Studio route. |
| `openai_compatible` | `OPENAI_COMPATIBLE_API_KEY`, `OPENAI_COMPATIBLE_BASE_URL`, model IDs | Best effort only. The endpoint must accept the Chat Completions image/PDF contract used in `backend/vision.py`. |

Model names are suggestions, not promises of availability. Check the provider's
current documentation and account access before saving configuration.

## Required capabilities

A candidate configuration must be able to:

1. accept PDF, PNG, JPG, and JPEG document input;
2. return a faithful enough transcript to preserve table rows, amounts, dates, and
   identifiers;
3. return structured routing metadata;
4. run LangExtract for final fields; and
5. pass `evals/run_synthetic_validation.py` for both the PDF and PNG fixture.

## Adding another provider

For a provider without an included route, do not put its key into an unrelated
environment variable and hope an existing adapter works. Instead:

1. Read the provider's current official vision/PDF and authentication documentation.
2. Add a narrow `VisionReader` adapter in `backend/vision.py`.
3. Add the matching LangExtract configuration in `backend/extractor.py`.
4. Extend `Settings` and `scripts/configure.py` with the provider's local credential
   requirements. AWS commonly needs a region plus a local credential profile/role.
5. Add mocked unit tests. Do not add live credentials to tests or CI.
6. Run the synthetic PDF-and-image validation with the user's local credential.
7. Document the route here only after it passes.

The vision and extraction models may be different. If the user does not request a
different extraction model, use the selected vision model for both stages.
