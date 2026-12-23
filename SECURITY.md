# Security Policy

## Supported versions

This project is currently in active development. Security fixes are handled on the default branch and relevant release/staging branches when applicable.

| Version/branch | Supported |
|---|---|
| `main` | Best effort |
| Latest release/staging PR branch | Best effort |

## Reporting a vulnerability

Please **do not open a public GitHub issue for a suspected security vulnerability**.

Instead, report it privately to the maintainers:

- Preferred: GitHub private vulnerability reporting (if enabled for this repository).
- Fallback: contact the repository owner via GitHub (`@alexandevs2309`) and request a private channel.

Include, when possible:
- Affected component/file/path.
- Impact and threat scenario.
- Reproduction steps or proof of concept (use synthetic data only).
- Suggested mitigation.

We will acknowledge receipt when possible and work on a fix/mitigation. Do not include real credentials, tokens, personal data, or production tenant data in reports.

## Security model (summary)

- Identity is resolved from the AURON backend (`/api/auth/verify/` + `/api/tenants/current/`), not from model input.
- Tenant isolation is enforced by policy and by backend authorization; the MCP adapter must not send model-controlled tenant selectors.
- RBAC is fail-closed for unknown roles/permissions.
- `AURON_MCP_READ_ONLY=true` is the safe default.
- Controlled writes require preview/confirmation/idempotency controls as implemented.
- Errors returned to MCP clients are normalized/redacted.

See `docs/ARCHITECTURE.md` and `reports/SECURITY_FINDINGS.md` for details and known limitations.

## Known security limitations (current)

- `main` currently uses in-memory state for rate limit/confirmation/idempotency/OAuth; multi-replica deployments require the shared-state work present in PR #1 and real validation.
- Central audit sink is not a verified external integration on `main`.
- No claim of DGII e-CF certification/submission is made by this repository.

## Secrets

Never commit:
- `.env` files or real tokens.
- `~/.auron-mcp/session.json` session cookies.
- `audit.jsonl` or logs containing sensitive data.
- Real customer/tenant data.
