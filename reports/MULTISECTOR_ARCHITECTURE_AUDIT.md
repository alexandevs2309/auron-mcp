# MULTISECTOR_ARCHITECTURE_AUDIT

Fecha: 2026-12-23  
Rama auditada: `main` @ `94b4938795ee2b0b439b69d913c40371fd7f502d`

## Objetivo

Evaluar el estado actual de AURON MCP frente a la directiva: convertirlo en una plataforma MCP empresarial multisectorial, donde AURON Beauty sea el primer adaptador/caso de referencia y no una dependencia del núcleo.

## Veredicto honesto

**NO multisectorial hoy.**  
La base actual es un gateway MCP funcional pero fuertemente acoplado a AURON/Beauty (nombres, contrato de adapter, herramientas, permisos, endpoints, configuración y documentación). Existen componentes reutilizables, pero la separación Core/SDK/Domain/Provider todavía no existe.

## Evidencia de acoplamiento (main)

### 1) Núcleo y naming acoplados a AURON
- Paquete/entrypoints: `auron_mcp`, `auron-mcp`, `auron-manage` (`pyproject.toml`).
- Clases núcleo: `AuronAdapter`, `AuronIdentity`, `AuronTools`, `Auron*` en server/config/errors/logging.
- Herramientas MCP: todas prefijadas `auron_*` y registradas estáticamente en `src/auron_mcp/server.py`.
- Configuración: variables `AURON_*` específicas.
- Docs/examples: referencias a `api_peluqueria`, `salon-uno`, Beauty Edition.

### 2) Contrato de proveedor mezcla auth + dominio + AURON
`src/auron_mcp/adapters/base.py` define `AuronAdapter` con:
- Auth/identidad AURON: `auth_verify()`, `auth_refresh()`, `auth_login()`, `tenant_current()`, `session_key()`, `can_refresh()`.
- Dominio negocio Beauty/POS: `sales_summary`, `appointments_*`, `clients_search`, `inventory_*`, `products_*`, `ncf_*`, `sale_fiscal_detail`, `void_sale`, etc.

Impacto: un proveedor no-AURON no puede implementarlo sin adaptar conceptos inexistentes; el core no puede operar con otro dominio sin tocar la interfaz.

### 3) Registro de herramientas estático
- `server.py` registra 26 tools por decoradores fijos.
- `tools/__init__.py` es monolítico y conoce operaciones concretas.
- No existe registro dinámico por capacidades/permisos/proveedor.

### 4) RBAC acoplado a codenames Django/AURON
- `policy/roles.py` contiene permisos concretos `pos_api.*`, `appointments_api.*`, `clients_api.*`, etc.
- Roles y mapeos específicos del dominio/organización AURON.

### 5) Identidad acoplada a forma de respuesta AURON
- `IdentityProvider` asume payloads de `/api/auth/verify/` y `/api/tenants/current/`.
- Modelo `AuronIdentity` incluye campos específicos (`tenant_subdomain`, `branch_id`, currency default DOP) útiles para AURON pero no neutrales.

### 6) Descubrimiento de capacidades ausente
- No hay mecanismo de `capabilities`.
- No hay negociación proveedor->herramientas.
- No se filtran tools por capacidades soportadas por proveedor; solo por permisos.

### 7) Multitenancy no modela organización/conexión/proveedor
- Existe `tenant_id` y `user_id` en identidad/contexto/auditoría.
- No existen entidades explícitas: organización, conexión, proveedor, dominio, instalación.
- No hay aislamiento de credenciales por conexión/proveedor (solo config global + sesión).

## Componentes reutilizables (base para Core)

Reutilizable con refactor incremental:
- **Transporte HTTP MCP** (`http_app.py`): validación headers MCP, 405/413, DNS rebinding, bearer/OAuth middleware. Mayormente genérico.
- **Error normalization/redaction** (`errors/`, `secrets.py`): patrón reusable.
- **Rate limiting** (`ratelimit.py`): reusable; requiere key genérica (org/tenant/user/connection/tool).
- **Audit logger** (`audit/`): reusable; ampliar esquema con org/provider/connection/domain.
- **Confirmation/idempotency stores** (`writes.py`): patrón reusable; requiere scope genérico.
- **Policy engine** (`policy/engine.py`): shape reusable; modelo de permisos debe ser abstracto.
- **Context/trace/logging/otel**: reusable.

## Acoplado a Beauty/AURON (debe extraerse)

- Adapter HTTP concreto AURON (`adapters/http.py`) y endpoints.
- Tool catalog actual (appointments/sales/NFC/fiscal/clients/inventory).
- Role/permission map AURON.
- Identity provider AURON.
- Nombres públicos `auron_*` y config `AURON_*`.
- Docs de deploy/connecting orientadas a AURON Beauty.

## Arquitectura objetivo mínima (incremental)

### A. MCP Core (neutral)
- MCP server lifecycle, transports, request context, error boundary.
- AuthN/AuthZ framework (interfaces), rate limit, idempotency, audit, config.
- Sin imports de dominios/proveedores.

### B. Integration SDK (contratos)
Interfaces propuestas (borrador, no declarar estable):
- `ProviderAdapter` (identidad/sesión/capabilities/health).
- `Capability` (id estable, versión, esquema input/output, permisos requeridos).
- `DomainModule` (registra capabilities/tools/prompts/resources).
- `ConnectionConfig` (org/tenant/provider/credentials ref).
- `AdapterRegistry` / `CapabilityRegistry`.

### C. Domain Modules
- `beauty` como primer módulo (appointments, clients, services, sales, inventory, fiscal-DGII donde aplique).
- Futuros módulos no implementados ahora: retail/healthcare/etc. (solo contratos).

### D. Providers
- `auron_beauty` como reference provider (implementa contratos beauty + auth AURON).
- Provider de prueba sintético para conformidad.

## Migración incremental recomendada (sin reescritura masiva)

### Fase M0 — Compatibilidad (sin romper)
1. Introducir nombres neutros internos (`CoreAdapter`/`Identity`/`ToolRegistry`) manteniendo alias `Auron*`.
2. Extraer interfaz `IdentityProvider` genérica; mover AURON a `providers/auron_beauty/auth.py`.
3. Separar `AuthAdapter` de `DomainAdapter` (composición).

### Fase M1 — Capabilities
4. Definir catálogo de capabilities (`domain.action`, p.ej. `beauty.appointments.read`).
5. Registrar tools desde capabilities habilitadas por proveedor + permisos.
6. Añadir endpoint/tool interna de discovery (`capabilities.list`) para diagnóstico.

### Fase M2 — Multi-provider
7. Registry de providers (`auron_beauty`, `mock_beauty`, `synthetic_generic`).
8. Config por conexión (`CONNECTION_ID`, provider type, credenciales aisladas).
9. Auditar con `organization_id/tenant_id/provider_id/connection_id`.

### Fase M3 — SDK
10. Publicar contrato interno + tests de conformidad.
11. Documentar cómo crear adapter externo.
12. Solo después considerar API pública/semver.

## Pruebas mínimas requeridas antes de afirmar “multisectorial”

- Core arranca sin módulo beauty cargado.
- Provider sintético no-beauty registra 1 capability y funciona.
- Dos providers del mismo dominio coexisten.
- Dos conexiones/proveedores no comparten credenciales ni estado.
- Tool no registrada si capability no soportada.
- Permisos aplican por conexión/proveedor.
- Tests de conformidad de adapter (contrato).

## Riesgos de migración

- Romper nombres de tools `auron_*` existentes.
- Romper env vars `AURON_*`.
- Mezclar identidad AURON con identidad genérica.
- Filtración cross-connection por caches/stores globales.
- Declarar SDK estable prematuramente.

## Compatibilidad requerida

- Mantener `auron_*` tools y `AURON_*` env vars como aliases de compatibilidad.
- Mantener `AuronBeauty` (actual) como provider por defecto.
- Versionar contratos y documentar deprecaciones antes de remover.

## Conclusión

La plataforma **aún no es multisectorial**. Sí tiene piezas reutilizables para evolucionar de forma incremental. La siguiente acción segura es diseñar contratos internos (SDK draft) y extraer AURON Beauty como provider de referencia sin romper main/staging.
