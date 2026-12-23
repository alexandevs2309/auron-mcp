# Changelog

All notable changes to this project should be documented in this file.

The format is based on Keep a Changelog (adapted) and this project uses semantic-ish versioning in `pyproject.toml`.

## [Unreleased]

### Added
- Audit/report artifacts generated locally during the 2026-12-23 security/OSS audit (see `reports/`).
- OSS community documents: `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`.

### Known issues (main)
- Test baseline not fully green in clean environment (see `reports/TEST_RESULTS.md`).
- Main lacks distributed-state/idempotency-scope hardening present in open PR #1.
- No CI workflows in repository.

## [1.0.0] - 2026 (main baseline)

### Added
- Initial AURON MCP server with MCP tools/resources/prompts.
- Stdio and Streamable HTTP transports.
- Backend-derived identity and RBAC controls.
- Read-only default and controlled write flows (preview/confirmation/idempotency).
- Mock/HTTP adapters, audit logging, rate limiting, optional OTel.
- Docker/render deployment artifacts and initial docs.
