"""Create a local .env without printing or storing credentials anywhere else."""

from __future__ import annotations

import argparse
import getpass
import os
import stat
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_ROOT / ".env"
PROVIDERS = {"openrouter", "gemini", "openai_compatible"}


def _required(value: str, label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise SystemExit(f"{label} is required.")
    if "\n" in cleaned or "\r" in cleaned:
        raise SystemExit(f"{label} cannot contain a line break.")
    return cleaned


def _ask(label: str, suggestion: str | None = None, secret: bool = False) -> str:
    suffix = f" (suggested: {suggestion})" if suggestion else ""
    reader = getpass.getpass if secret else input
    return _required(reader(f"{label}{suffix}: "), label)


def _provider_suggestion(provider: str) -> str | None:
    if provider == "openrouter":
        return "google/gemini-2.5-flash"
    if provider == "gemini":
        return "gemini-2.5-flash"
    return None


def _build_values(args: argparse.Namespace) -> dict[str, str]:
    non_interactive = args.non_interactive
    provider = args.provider
    if not provider and not non_interactive:
        print("Choose a provider. Recommended profile: OpenRouter + google/gemini-2.5-flash.")
        provider = _ask("Provider (openrouter, gemini, or openai_compatible)")
    provider = _required(provider or "", "Provider").lower()
    if provider not in PROVIDERS:
        raise SystemExit(
            "This installer has no adapter for that provider yet. Ask the coding agent to follow "
            "docs/PROVIDERS.md, add and validate the adapter, then run setup again."
        )

    suggestion = _provider_suggestion(provider)
    vision_model = args.vision_model
    if not vision_model and not non_interactive:
        vision_model = _ask("Vision model", suggestion)
    vision_model = _required(vision_model or "", "Vision model")
    extraction_model = (args.extraction_model or "").strip() or vision_model

    api_key = ""
    base_url = (args.base_url or "").strip()
    if non_interactive:
        if not args.api_key_env:
            raise SystemExit("--api-key-env is required with --non-interactive.")
        api_key = _required(os.environ.get(args.api_key_env, ""), args.api_key_env)
    elif provider == "openrouter":
        api_key = _ask("OPENROUTER_API_KEY", secret=True)
    elif provider == "gemini":
        api_key = _ask("GEMINI_API_KEY", secret=True)
    else:
        base_url = _ask("OpenAI-compatible base URL (for example https://host/v1)")
        api_key = _ask("OPENAI_COMPATIBLE_API_KEY", secret=True)

    values = {
        "LLM_PROVIDER": provider,
        "VISION_MODEL": vision_model,
        "EXTRACTION_MODEL": extraction_model,
        "MAX_UPLOAD_MB": "20",
        "MAX_BATCH_UPLOAD_MB": "100",
        "MAX_BATCH_FILES": "50",
        "BATCH_CONCURRENCY": "3",
        "EXPORT_TTL_HOURS": "24",
    }
    if provider == "openrouter":
        values["OPENROUTER_API_KEY"] = api_key
        values["OPENROUTER_PDF_ENGINE"] = "native"
    elif provider == "gemini":
        values["GEMINI_API_KEY"] = api_key
    else:
        values["OPENAI_COMPATIBLE_API_KEY"] = api_key
        values["OPENAI_COMPATIBLE_BASE_URL"] = _required(base_url, "OpenAI-compatible base URL")
    return values


def _write_env(values: dict[str, str]) -> None:
    lines = [
        "# Local configuration created by scripts/configure.py. Never commit this file.",
        "# Credentials are intentionally not echoed by this installer.",
    ]
    lines.extend(f"{key}={value}" for key, value in values.items())
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if os.name != "nt":
        ENV_PATH.chmod(stat.S_IRUSR | stat.S_IWUSR)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="replace an existing .env")
    parser.add_argument("--non-interactive", action="store_true")
    parser.add_argument("--provider", choices=sorted(PROVIDERS))
    parser.add_argument("--vision-model")
    parser.add_argument("--extraction-model")
    parser.add_argument("--base-url")
    parser.add_argument(
        "--api-key-env",
        help="environment-variable name to read only in non-interactive mode; never put a key on CLI",
    )
    args = parser.parse_args()
    if ENV_PATH.exists() and not args.force:
        print("Using existing .env. Re-run with --force only when deliberately changing providers.")
        return
    _write_env(_build_values(args))
    print("Local provider configuration saved. The API key was not displayed.")


if __name__ == "__main__":
    main()
