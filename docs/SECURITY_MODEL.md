# Security Model (main)

This document describes the security model as implemented on `main` and notes known gaps.

## Trust boundaries

- **MCP client/model**: untrusted for identity/tenant/role/permissions.
- **AURON MCP server**: enforces tool-level policy, read-only/write controls, error normalization.
- **AURON backend API**: source of truth for authenticated identity and final authorization/business rules.

## Identity

- `IdentityProvider` resolves identity via adapter calls to:
  - `auth_verify()` (`/api/auth/verify/`)
  - `tenant_current()` (`/api/tenants/current/`)
- Identity is cached in memory (TTL configurable).
- No tenant/user/role is accepted from model tool arguments.

## Authorization (RBAC)

- `PolicyEngine` is fail-closed.
- Unknown roles resolve to no permissions (`policy/roles.py`).
- Superuser has explicit bypass in policy; backend still enforces its own authorization.
- Tool handlers call `_guard()` before adapter reads/writes.

## Tenant isolation

- Tenant is derived from authenticated identity, not model input.
- HTTP adapter does not send tenant selector headers/params to backend.
- Policy denies cross-tenant requests when a different tenant is requested.
- Known `main` gap: write control stores (confirmation/idempotency) are not tenant-scoped in memory stores (see SF-CRIT-01). PR #1 addresses this in staging.

## Controlled writes

For high-impact writes:
1. Preview tool issues confirmation token bound to operation + payload hash.
2. Execute tool requires `confirmation_token` + `idempotency_key`.
3. Server enforces `AURON_MCP_READ_ONLY=true` default.
4. Idempotency store returns cached result for repeated key.

Known `main` gap: confirmation is consumed before idempotency lookup (SF-CRIT-02). PR #1 fixes order.

## Error handling / data minimization

- `errors.normalize_error()` maps exceptions to safe categories.
- `secrets.redact()` redacts configured secrets from surfaced details.
- Stack traces/upstream bodies/tokens must not be returned to model.

## Transport security (HTTP)

- Streamable HTTP endpoint uses DNS rebinding protection defaults for localhost.
- Request metadata/header validation for MCP protocol version/method/name.
- 405 for non-POST on MCP endpoint; 413 for oversized body.
- Optional static bearer token or OAuth.

## OAuth (main)

- In-memory OAuth provider/verifier (`MemoryAuthServer`).
- Startup fails when OAuth enabled with shipped default secret.
- Limitation: in-memory state is not multi-replica safe on main.

## Audit/logging

- JSONL audit events record trace/user/tenant/tool/outcome/duration.
- Structured JSON logs redact configured secrets.
- Limitation: audit logger uses `print()` (stdout) by default; stdio transport safety should be tightened.

## Known limits

- No DGII e-CF submission/certification claim.
- Central audit sink is stub on main.
- Redis/distributed state not functional on main (staging PR #1 adds support).
- No real Redis/AURON backend integration validation performed in this audit.
