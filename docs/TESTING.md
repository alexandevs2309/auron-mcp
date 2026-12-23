# Testing

## Current baseline (main, 2026-12-23)

See `reports/TEST_RESULTS.md` for exact command outputs.

Baseline summary on `main` (`94b4938`):
- `ruff check src tests`: **FAIL** (1 import-order issue in `tests/test_stdio_end_to_end.py`).
- `pytest -q` without OTel extra: **collection error** (`tests/test_otel.py` imports `opentelemetry.sdk` at module import).
- `pytest -q` with `[dev,otel]`: **2 failed, 142 passed, 23 warnings**.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,otel]"
```

## Run

```bash
python -m ruff check src tests
python -m pytest -q
```

## Test categories present

- Unit/integration-style tests for tools, policy, context, config, audit, errors.
- Security tests: RBAC, tenant isolation, prompt injection, HTTP transport validation.
- OAuth tests.
- Write-flow tests (preview/confirm/idempotency/read-only).
- OTel tests (require otel extra).
- Stdio end-to-end test (spawns server process).

## Known test gaps / reproducibility issues

- `tests/test_stdio_end_to_end.py` hardcodes `.venv/bin/auron-mcp` path (environment fragile).
- `tests/test_otel.py` is not skip-safe when OTel extra is missing.
- OAuth challenge expectation may diverge from installed MCP SDK behavior (observed with `mcp 2.4.1`).
- No real Redis integration tests on `main` (Redis backend not implemented on main).
- No real AURON backend E2E tests in this environment.

## Not executed in this audit

- Redis real multi-instance/concurrency/failover tests (BLOCKED).
- Load tests (`pytest -m load`) (not run).
- Real backend AURON E2E (BLOCKED).
