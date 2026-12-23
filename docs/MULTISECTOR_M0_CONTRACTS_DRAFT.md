# M0 Contracts Draft (Multisector)

**Status:** DRAFT / NOT STABLE / NOT WIRED INTO RUNTIME.  
**Compatibility:** additive only; does not change existing `auron_*` tools, env vars, or AURON Beauty runtime path.

## Purpose

Define minimal neutral contracts so AURON MCP can evolve from AURON-only to a multi-provider MCP platform.

## Contracts (draft)

Implemented as additive code in `src/auron_mcp/integration/`:

- `Capability`: stable id (`domain.action.name`), domain, action, schemas/description.
- `ConnectionContext`: authorized scope (`organization_id`, `tenant_id`, `user_id`, `provider_id`, `connection_id`, `domain`, `permissions`). Never model-supplied.
- `ProviderAdapter` (Protocol): `provider_id`, `domain`, `capabilities()`, `invoke()`.
- `DomainModule` (Protocol): domain capability definitions.
- `ProviderRegistry` / `CapabilityRegistry`: in-memory registration/discovery.

## Mapping to existing AURON runtime (future M0/M1)

| Current (AURON-coupled) | Target neutral |
|---|---|
| `AuronAdapter` (auth+domain mixed) | Split into auth/identity provider + domain provider adapter |
| Hardcoded `auron_*` tools in `server.py` | Capability-driven registration |
| `AuronIdentity` | Generic `Identity` + connection/provider scope |
| AURON role codenames in `policy/roles.py` | Permission mapping per domain/provider + core policy engine |
| `AURON_*` env vars | Generic connection config + AURON compatibility aliases |
| Single adapter selection (`http`/`mock`) | Provider/connection registry |

## Compatibility rules

- Keep `auron_*` tool names and `AURON_*` env vars as aliases.
- Keep AURON Beauty as default/reference provider.
- No breaking removal without migration/deprecation.
- No public SDK stability claim until conformance tests and versioning exist.

## Next steps (proposed)

1. Add conformance tests for provider contract (synthetic non-AURON provider). *(added as draft test)*
2. Introduce internal adapter composition (auth + domain) behind existing AURON adapter.
3. Add capability discovery and conditional tool registration.
4. Add connection-scoped config/audit fields.
5. Extract `auron_beauty` provider module.
