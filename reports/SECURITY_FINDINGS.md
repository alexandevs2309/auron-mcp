# SECURITY_FINDINGS

Fecha: 2026-12-23  
Rama/HEAD: `main` @ `94b4938795ee2b0b439b69d913c40371fd7f502d`  
Método: revisión estática de código + pruebas existentes ejecutadas localmente. Sin pruebas contra sistemas reales.

## Resumen

- Hallazgos críticos: 3
- Hallazgos altos: 4
- Hallazgos medios: 6
- Hallazgos bajos: 3
- Positivos confirmados: identidad desde backend, RBAC fail-closed, read-only por defecto, preview+confirmación+idempotencia en writes, normalización/redacción de errores.

## Hallazgos

### SF-CRIT-01 — Idempotencia/confirmación sin scope de tenant (cross-tenant replay/confusión)
- Severidad: CRITICAL
- Evidencia: `src/auron_mcp/writes.py` (`IdempotencyStore` key global; `payload_hash` sin scope; `ConfirmationTokenStore` no vincula tenant). `src/auron_mcp/tools/__init__.py` `_write()` pasa key/token sin scope.
- Impacto: posible reutilización/confusión de respuesta idempotente o token entre ámbitos si colisiona key; rompe aislamiento lógico del control de writes.
- Reproducción (diseño): mismo `idempotency_key` usado por dos tenants; segunda llamada devuelve cache del primero.
- Estado en staging PR #1: **mitigado en staging** (scope por tenant + hash con scope + stores Redis con scope). **No mitigado en main**.
- Recomendación: aplicar scoping por tenant/usuario/operación y tests negativos cross-tenant.

### SF-CRIT-02 — Confirmación consumida antes de idempotencia (reintento inseguro)
- Severidad: CRITICAL
- Evidencia: `src/auron_mcp/tools/__init__.py` `_write()` consume token antes de `idempotency.get()`.
- Impacto: reintento legítimo tras pérdida de respuesta puede devolver `confirmation_unknown` y empujar al cliente a regenerar flujo/clave, aumentando riesgo operativo.
- Estado en staging PR #1: **mitigado en staging** (MC-02).
- Recomendación: check idempotency before consume; mantener atomicidad.

### SF-CRIT-03 — Controles de estado solo en memoria (sin Redis real en main)
- Severidad: CRITICAL (para despliegue multi-réplica / seguridad operacional)
- Evidencia: `src/auron_mcp/ratelimit.py` `RedisBackend` no implementado (`NotImplementedError`); `writes.py` solo memoria; `oauth.py` solo memoria; `config.py` sin `AURON_REDIS_URL`.
- Impacto: rate limit/confirmación/idempotencia/OAuth no compartidos entre procesos; bypass por réplica, pérdida de estado en restart.
- Estado en staging PR #1: **parcialmente mitigado en staging** (Redis para rate-limit/confirm/idempotency/OAuth stores según diff). Requiere validación real.
- Recomendación: fail-closed cuando se requiera estado compartido; documentar modo single-process.

### SF-HIGH-01 — Token Bearer usado como `session_key` en claro
- Severidad: HIGH
- Evidencia: `src/auron_mcp/adapters/http.py:54-61` retorna `f"bearer:{self._bearer_token}"`; cache de identidad usa esa clave (`auth/provider.py`).
- Impacto: secreto en memoria como identificador interno; innecesario y aumenta riesgo si se loguea/expone accidentalmente.
- Recomendación: usar hash SHA-256 (ya existe helper `_token_key` en provider, no usado).

### SF-HIGH-02 — Rate limit sin dimensión tenant
- Severidad: HIGH
- Evidencia: `src/auron_mcp/ratelimit.py` key `(user_id, tool)`.
- Impacto: aislamiento de cuota incompleto; posible colisión entre tenants.
- Estado en staging: mitigado (incluye tenant en key).
- Recomendación: key `(tenant_id, user_id, tool)`.

### SF-HIGH-03 — Dependencia `httpx2` (supply-chain)
- Severidad: HIGH
- Evidencia: `pyproject.toml` usa `httpx2>=0.1`; código importa `httpx2`. Paquete instalado: `httpx2 2.18.2`.
- Impacto: riesgo de confusión/typosquatting respecto a `httpx` oficial; confianza de cadena de suministro.
- Recomendación: evaluar migración a `httpx` oficial o pinning/verificación de procedencia; documentar decisión.

### SF-HIGH-04 — Sin CI de seguridad/pruebas
- Severidad: HIGH
- Evidencia: no existe `.github/workflows`.
- Impacto: no hay gate automático para regresiones de seguridad/lint/tests.
- Recomendación: workflow mínimo con permisos restringidos.

### SF-MED-01 — `AURON_ALLOW_SUPERUSER_NO_TENANT` permite bypass de tenant para superuser
- Severidad: MEDIUM (config-dependent)
- Evidencia: `config.py` default false; `policy.resolve_tenant` y `IdentityProvider` permiten superuser sin tenant cuando flag está activo.
- Impacto: operación sin scope tenant por diseño; aceptable solo para casos controlados.
- Recomendación: mantener default false, documentar riesgo, auditar usos.

### SF-MED-02 — Audit logger usa `print()` (stdout) 
- Severidad: MEDIUM
- Evidencia: `src/auron_mcp/audit/logger.py` default sink `print`.
- Impacto: en transporte stdio puede contaminar stdout (canal MCP). También mezcla auditoría con salida estándar.
- Recomendación: stderr/log estructurado; nunca stdout en stdio.

### SF-MED-03 — `validate_token_resource` no fijado en OAuth
- Severidad: MEDIUM
- Evidencia: `src/auron_mcp/oauth.py` crea `AuthSettings` sin `validate_token_resource`; warning deprecación en runtime tests.
- Impacto: validación de resource/audience puede quedar ambigua ante cambio de default del SDK.
- Recomendación: fijar explícitamente.

### SF-MED-04 — OAuth en memoria / secretos por defecto en código
- Severidad: MEDIUM
- Evidencia: `oauth.py` almacena códigos/tokens en memoria; `config.py` incluye default `oauth_client_secret="auron-mcp-client-secret"`; `secrets.check_config` bloquea cuando OAuth enabled.
- Impacto: seguro solo para escenarios limitados; riesgo si se habilita mal.
- Recomendación: mantener fail-fast (ya existe), documentar rotación y almacenamiento seguro.

### SF-MED-05 — No hay política de reporte de vulnerabilidades (SECURITY.md)
- Severidad: MEDIUM
- Evidencia: no existe `SECURITY.md`.
- Impacto: reporte de vulnerabilidades no canalizado.
- Recomendación: añadir SECURITY.md.

### SF-MED-06 — Falta de límites/validación fuerte en algunos inputs de tools
- Severidad: MEDIUM
- Evidencia: varias tools aceptan `dict` payload libre (create/update/reschedule) y solo algunas validaciones existen en adapter mock; backend es autoridad final, pero falta validación MCP-side de esquema.
- Impacto: errores tardíos, superficie de abuso/DoS lógico.
- Recomendación: esquemas estrictos por herramienta (Pydantic/JSON schema) y límites de tamaño/campos.

### SF-LOW-01 — `_token_key` no usado
- Severidad: LOW
- Evidencia: `src/auron_mcp/auth/provider.py`.
- Impacto: higiene.

### SF-LOW-02 — Semántica `confirmation_used` no alcanzable
- Severidad: LOW
- Evidencia: `writes.py` retorna `unknown` tras pop; `errors.py` mapea `used`.
- Impacto: mensajes menos precisos.

### SF-LOW-03 — Docker hardening no verificado
- Severidad: LOW
- Evidencia: no se realizó prueba de runtime contenedor; Dockerfile existe pero no se auditó en profundidad en esta pasada.
- Impacto: desconocido.

## Controles positivos verificados

- Identidad desde `auth_verify` + `tenant_current` del backend AURON (`src/auron_mcp/auth/provider.py`).
- No se acepta `tenant_id` del modelo; adapter HTTP no envía tenant header/param (`src/auron_mcp/adapters/http.py`).
- RBAC fail-closed y superuser explícito (`src/auron_mcp/policy/engine.py`, `policy/roles.py`).
- `read_only` por defecto y guard en writes (`config.py`, `tools/_write`).
- Preview + confirmation token + idempotency key para writes de alto impacto (`tools/__init__.py`, `writes.py`).
- Errores normalizados y redactados (`errors/__init__.py`, `secrets.py`).
- Protección DNS rebinding/allowed hosts para HTTP local (`http_app.py`).
- Tests de tenant isolation/RBAC/security/prompt injection presentes y mayormente pasando (142 passed en baseline con deps).

## Brechas no verificadas (BLOCKED)

- Redis real (atomicidad multi-instancia, expiración, failover, recuperación) — BLOCKED en main (sin backend real) y no ejecutado contra Redis.
- Comportamiento real contra API AURON con tokens/tenants reales — BLOCKED (sin entorno/credenciales).
- CORS/CSRF en despliegues reales detrás de proxy/WAF — BLOCKED (sin despliegue). 
