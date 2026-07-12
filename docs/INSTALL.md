# Manual installation

This guide is for a person installing without Codex, Claude Code, or another coding
agent. A coding agent should follow [`AGENTS.md`](../AGENTS.md) instead.

## macOS

From Terminal in the repository folder:

```bash
./setup.sh
```

## Windows

From PowerShell in the repository folder:

```powershell
.\setup.ps1
```

## What setup does

1. Installs `uv` only if it is missing.
2. Installs Python 3.12 and runtime dependencies. Development/test packages are not
   part of normal installation.
3. Asks for provider, model, and the provider's required local credential.
4. Creates local `.env` configuration without displaying the credential.
5. Runs the public synthetic PDF and PNG validation. This makes two small provider
   calls and may incur a small cost.
6. Creates **Invoice OCR Extractor** on the Desktop.

After setup, double-click that Desktop launcher. It opens the browser UI at
`http://127.0.0.1:8099`.

An agent that already asked the user for provider/model can avoid asking twice by
passing those values to setup. The credential still remains a private prompt:

```bash
./setup.sh --provider openrouter --vision-model google/gemini-2.5-flash
```

## Change a provider or model

Re-run the installer with `--force`:

```bash
./setup.sh --force
```

```powershell
.\setup.ps1 --force
```

Read [PROVIDERS.md](PROVIDERS.md) before selecting a route not listed by the
installer. If you move the installed project folder, run setup again to recreate the
Desktop launcher with the correct path.
