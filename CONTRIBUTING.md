# Contributing to AURON MCP

Thanks for your interest in contributing.

## Before you start

- Read `README.md` and `docs/ARCHITECTURE.md`.
- Read `AGENTS.md` if present on your branch (it contains repo-specific rules).
- Do not include secrets, real tokens, or real customer/tenant data in issues, PRs, tests, or docs.

## Development setup

Requirements:
- Python 3.10+ (project metadata currently declares `>=3.10`; CI/compatibility matrix should be verified).

```bash
git clone https://github.com/alexandevs2309/auron-mcp.git
cd auron-mcp
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Optional extras:
```bash
pip install -e ".[dev,otel]"
```

## Running checks

```bash
python -m ruff check src tests
python -m pytest -q
```

If a test requires an optional extra, document it in the PR.

## Project rules (important)

- Never trust model-supplied tenant/user/role identity.
- Keep RBAC fail-closed.
- Keep `AURON_MCP_READ_ONLY=true` as the safe default.
- Do not leak tokens, secrets, upstream bodies, or stack traces to MCP clients.
- For new MCP tools: add server registration, tool logic, permission mapping, adapter/backend contract verification, and tests (including tenant isolation/RBAC where applicable).

## Pull requests

- Keep changes small and focused.
- Explain the problem, risk, and verification.
- Add or update tests for behavior changes.
- Do not claim unsupported platforms/features/certifications.
- Do not add artificial stars/forks/issues/comments.

## Security issues

Do not report vulnerabilities in public issues. See `SECURITY.md`.
