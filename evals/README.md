# Optional evaluation suite

This folder is deliberately separate from normal installation. `setup.sh` and
`setup.ps1` run only the small synthetic validation (one PDF and one PNG), then
create the Desktop launcher. They do **not** run the stress test.

## Public fixtures and expected output

`fixtures/synthetic_invoice.pdf` and `fixtures/synthetic_invoice.png` contain the
same one-page fictional invoice. They have no real people, companies, addresses,
or transactions. `expected/synthetic_invoice.expected.json` documents the expected
invoice header and line item.

The installation validation calls the configured provider twice, once per format:

```bash
uv run --no-sync python evals/run_synthetic_validation.py
```

It verifies the complete path: provider credential, PDF/image vision, transcript,
LangExtract extraction, normalization, and expected bookkeeping values. It makes
real provider calls and can incur a small cost.

## Optional stress test

Run this only when evaluating a provider/model change or batch behavior. It sends
an HTTP batch of 20 synthetic documents (alternating PDF and PNG) through the same
`/extract` endpoint used by the browser UI:

```bash
uv sync --group dev
uv run python evals/run_stress_test.py --count 20 --confirm-live-run
```

The command records only a compact synthetic summary under `evals/reports/`, which
is ignored by Git. It verifies row count, per-file status, preserved input order,
Excel creation, and elapsed time. It is never part of setup or GitHub Actions.
