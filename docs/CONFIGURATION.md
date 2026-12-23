# Configuration (main)

This document describes environment variables read by `auron_mcp.config.Settings.from_env()` on `main`.

> Note: PR #1 (`staging/release-2026-11-21`) adds Redis-related settings. This page reflects `main` unless stated.

## Core

| Variable | Default | Description |
|---|---|---|
| `AURON_MCP_NAME` | `AURON MCP` | Server name. |
| `AURON_MCP_TRANSPORT` | `stdio` | `stdio` or `streamable-http`. |
| `AURON_MCP_READ_ONLY` | `true` | Blocks controlled writes when true. Keep true by default. |
| `AURON_ADAPTER` | `http` | `http` (real AURON API) or `mock` (local deterministic). |
| `AURON_API_BASE_URL` | empty | Required when adapter is `http`. |
| `AURON_API_TOKEN` | empty | Optional Bearer token for backend API auth. |
| `AURON_AUDIT_LOG_PATH` | empty | JSONL audit log path (optional). |
| `AURON_RATE_LIMIT_MAX_CALLS` | `30` | Max calls per window (per user/tool in main). |
| `AURON_RATE_LIMIT_WINDOW_SECONDS` | `60` | Rate limit window seconds. |
| `AURON_HTTP_TIMEOUT_SECONDS` | `15` | Upstream HTTP timeout. |
| `AURON_IDENTITY_CACHE_TTL` | `300` | Identity cache TTL seconds. |
| `AURON_ALLOW_SUPERUSER_NO_TENANT` | `false` | Allows superuser without tenant (dangerous; keep false). |

## HTTP transport

| Variable | Default | Description |
|---|---|---|
| `AURON_MCP_HTTP_HOST` | `127.0.0.1` | Bind host. |
| `AURON_MCP_HTTP_PORT` | `8765` | Bind port. |
| `AURON_MCP_HTTP_PATH` | `/mcp` | MCP endpoint path. |
| `AURON_MCP_HTTP_ALLOWED_HOSTS` | empty | Allowed hosts for DNS rebinding protection (non-localhost binds). |
| `AURON_MCP_HTTP_BEARER_TOKEN` | empty | Static bearer token for MCP endpoint (used when OAuth not configured). |
| `AURON_MCP_HTTP_MAX_BODY_BYTES` | `4194304` | Max request body bytes. |

## OAuth (optional, in-memory on main)

| Variable | Default | Description |
|---|---|---|
| `AURON_MCP_OAUTH_ENABLED` | `false` | Enable OAuth layer. |
| `AURON_MCP_OAUTH_ISSUER_URL` | `http://127.0.0.1:8765` | Issuer URL. |
| `AURON_MCP_OAUTH_RESOURCE_URL` | `http://127.0.0.1:8765/mcp` | Resource server URL. |
| `AURON_MCP_OAUTH_SERVICE_DOC_URL` | empty | Optional service documentation URL. |
| `AURON_MCP_OAUTH_CLIENT_ID` | `auron-mcp-client` | Pre-registered client ID. |
| `AURON_MCP_OAUTH_CLIENT_SECRET` | `auron-mcp-client-secret` | **Change before enabling OAuth**; startup rejects shipped default when OAuth enabled. |
| `AURON_MCP_OAUTH_CLIENT_REDIRECT_URIS` | `http://127.0.0.1:6274/api/callback` | Comma-separated redirect URIs. |
| `AURON_MCP_OAUTH_DYNAMIC_CLIENT_REGISTRATION` | `false` | Enable dynamic client registration. |

## OTel (optional)

| Variable | Default | Description |
|---|---|---|
| `AURON_MCP_OTEL_ENABLED` | `false` | Enable OpenTelemetry tracing. |
| `AURON_MCP_OTEL_ENDPOINT` | `http://127.0.0.1:4318/v1/traces` | OTLP HTTP traces endpoint. |
| `AURON_MCP_OTEL_SERVICE_NAME` | `auron-mcp` | Service name. |

## Controlled writes

| Variable | Default | Description |
|---|---|---|
| `AURON_MCP_CONFIRMATION_TTL_SECONDS` | `300` | Confirmation token TTL. |
| `AURON_MCP_IDEMPOTENCY_TTL_SECONDS` | `86400` | Idempotency record TTL. |
| `AURON_MCP_IDEMPOTENCY_MAX_ENTRIES` | `10000` | In-memory idempotency max entries. |

## Security notes

- Do not commit `.env` files or real tokens.
- Use `AURON_MCP_READ_ONLY=true` unless writes are explicitly needed.
- On `main`, OAuth/rate-limit/confirm/idempotency state is in-memory only (single-process). For distributed state, evaluate/merge PR #1 and validate Redis behavior.
- `validate_config()` fails fast for unsafe OAuth config and missing `AURON_API_BASE_URL` in HTTP adapter mode.
