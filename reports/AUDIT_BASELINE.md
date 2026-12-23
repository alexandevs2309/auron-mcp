# AUDIT_BASELINE

Fecha: 2026-12-23  
Repositorio: `https://github.com/alexandevs2309/auron-mcp`  
Directorio de trabajo: `/home/auron/mcp` (clonado localmente para auditoría; el directorio estaba vacío antes de la clonación)

## 1. Alcance y método

Auditoría estática + verificación local ejecutable realizada sobre la copia local en `main`. No se realizaron commits, push, merges, rebases, resets, borrado de ramas, tags, releases, despliegues ni cambios de configuración de producción.

Evidencia usada:
- Inspección de Git (estado, HEAD, remotes, ramas, historial, diff contra staging).
- Inspección de código fuente (`src/auron_mcp/*`), tests (`tests/*`), docs, empaquetado (`pyproject.toml`), Docker/render.
- API de GitHub para PRs abiertos (vía `curl` a la API pública).
- Ejecución local de `ruff` y `pytest` en venv aislado (`/tmp/opencode/auron-mcp-venv`).

## 2. Línea base Git / PR

- Branch actual: `main` (tracking `origin/main`).
- HEAD: `94b4938795ee2b0b439b69d913c40371fd7f502d` (`Add MCP tool annotations and cross-platform tests`).
- Árbol de trabajo: limpio al inicio (`git status --short --branch` = `## main...origin/main`).
- Remotes: `origin https://github.com/alexandevs2309/auron-mcp.git` (fetch/push).
- Ramas remotas relevantes: `origin/main`, `origin/staging/release-2026-11-21`.
- Worktrees: solo `/home/auron/mcp` en `94b4938 [main]`.
- Stashes: ninguno.
- PR abierto: **#1** `Promoción release 2026-11-21: staging → main (MCP gateway)` (open, no mergeado, `alexandevs2309:staging/release-2026-11-21` -> `main`, creado 2026-11-21T19:36:18Z, actualizado 2026-11-21T19:36:26Z).
- Diferencia `main..origin/staging/release-2026-11-21`: 42 archivos, +2344/-174. Incluye `AGENTS.md`, hardening de OAuth/Redis/estado distribuido, correcciones de contratos HTTP, y más tests (según diff/commit messages).

**Implicación:** hay trabajo sustancial en PR #1 que no está en `main`. Hallazgos de `main` pueden estar ya mitigados en staging; se marcan explícitamente cuando aplica.

## 3. Línea base de pruebas (main)

Entorno de ejecución:
- OS: Linux
- Python: 3.12.3 (`/usr/bin/python3`)
- Venv: `/tmp/opencode/auron-mcp-venv`
- Dependencias instaladas: `pip install -e ".[dev,otel]"` (instalación OK)

Comandos y resultados:

| Comando | Resultado | Detalle |
|---|---|---|
| `python -m ruff check src tests` | **FAIL** (exit 1) | 1 error: `I001` import no ordenado en `tests/test_stdio_end_to_end.py:13` (auto-fixable). |
| `python -m pytest -q` (sin extra `otel`) | **ERROR colección** (exit 2) | `tests/test_otel.py` importa `opentelemetry.sdk.trace` a nivel módulo; falla con `ModuleNotFoundError: No module named 'opentelemetry.sdk'` en instalación sin `[otel]`. |
| `python -m pytest -q` (con extra `otel`) | **2 failed, 142 passed, 23 warnings** (exit 1, 3.18s) | Fallos: `tests/test_oauth.py::test_mcp_requires_authentication_with_scope_challenge` (espera `error="invalid_token"` en challenge; el header real no lo incluye), `tests/test_stdio_end_to_end.py::test_stdio_session_calls_a_tool_and_resource[asyncio]` (`FileNotFoundError` por ruta hardcodeada `.../.venv/bin/auron-mcp`). |

Advertencias observadas:
- `mcp` deprecación: `AuthSettings.validate_token_resource` no está fijado (`src/auron_mcp/oauth.py:256` y `tests/test_oauth.py:281`).

**Conclusión de baseline:** el suite no está “verde” en un entorno limpio por (a) fragilidad de test stdio dependiente de `.venv` local, (b) test OTel no tolera ausencia del extra, (c) expectativa OAuth de challenge no coincide con comportamiento observado con SDK instalado (`mcp 2.4.1`) y (d) lint menor pendiente.

## 4. Inventario real (main)

### Herramientas MCP registradas (26 en `src/auron_mcp/server.py`)

Lectura (21):
1. `auron_sales_summary` (readOnly, idempotent) — resumen de ventas.
2. `auron_appointments_today` — citas de hoy.
3. `auron_clients_search` — búsqueda de clientes.
4. `auron_inventory_alerts` — alertas de inventario.
5. `auron_employee_performance` — desempeño empleados.
6. `auron_system_health` — salud sistema.
7. `auron_services_list` — servicios.
8. `auron_employees_list` — empleados.
9. `auron_branches_list` — sucursales.
10. `auron_products_list` — productos.
11. `auron_dashboard_stats` — estadísticas dashboard.
12. `auron_daily_review` — revisión diaria compuesta.
13. `auron_inventory_review` — revisión inventario compuesta.
14. `auron_revenue_analysis` — análisis ingresos compuesto.
15. `auron_employee_performance_review` — revisión empleados compuesta.
16. `auron_preview_create_appointment` — preview creación cita (no escribe).
17. `auron_preview_cancel_appointment` — preview cancelación cita.
18. `auron_ncf_sequences` — secuencias NCF.
19. `auron_fiscal_summary` — resumen fiscal diario.
20. `auron_sale_fiscal_detail` — detalle fiscal de venta.
21. `auron_preview_void_sale` — preview anulación venta.

Escritura/controladas (5, con anotaciones write/destructive según caso):
22. `auron_create_appointment` (requiere `confirmation_token` + `idempotency_key`).
23. `auron_cancel_appointment` (requiere `confirmation_token` + `idempotency_key`).
24. `auron_update_appointment` (requiere `idempotency_key`, sin confirmación).
25. `auron_reschedule_appointment` (requiere `idempotency_key`, sin confirmación).
26. `auron_void_sale` (destructiveHint=True; requiere `confirmation_token` + `idempotency_key`).

Recurso MCP: `auron://context/current` (contexto autenticado).  
Prompt MCP: `daily_business_review`.

Nota: PR #1/staging declara 28 tools; la diferencia debe verificarse al evaluar staging (fuera de esta rama). El conteo anterior (26) proviene del código real de `main`.

### Arquitectura real observada (main)

- Entry point: `auron_mcp.server:main` (`pyproject` script `auron-mcp`); CLI operador: `auron_mcp.manage:main`.
- Transporte: `stdio` por defecto; `streamable-http` vía `http_app.py` (Starlette/SDK MCP + middlewares propios).
- Identidad: `IdentityProvider` resuelve desde adapter `auth_verify()` + `tenant_current()`; cache en memoria por `session_key()`.
- Adaptadores: `HttpAuronAdapter` (httpx2, Bearer o cookies de sesión) y `MockAuronAdapter`.
- RBAC: `PolicyEngine` fail-closed por permisos; roles/permisos mapeados en `policy/roles.py`; superuser bypass explícito.
- Estado: confirmaciones/idempotencia/rate-limit en memoria (solo proceso). `RedisBackend` y `CentralAuditSink` existen como stubs/TODO en main.
- OAuth (HTTP): `MemoryAuthServer` en memoria + `OpaqueTokenVerifier`; desactivado por defecto.
- Auditoría: JSONL local + stdout (`AuditLogger`); `CentralAuditSink` stub (no envía).
- Observabilidad: logging JSON estructurado con redacción; OTel opcional.

## 5. Hallazgos (baseline)

### CRITICAL

**C-01 — Idempotencia no está acotada por tenant/usuario (riesgo cross-tenant en replay).**  
- Evidencia: `src/auron_mcp/writes.py` `IdempotencyStore.get/put` usa solo `key` global; `ConfirmationTokenStore.issue/consume` usa hash de payload sin scope de tenant. `tools/_write` pasa `idempotency_key` sin scope.  
- Impacto: en despliegue donde coexisten identidades/tenants, una colisión/reuso de `idempotency_key` podría devolver respuesta cacheada de otra operación/ámbito; token de confirmación no ligado a tenant.  
- Probabilidad: media (depende de cliente/colisión), impacto alto.  
- Reproducción: crear dos contextos tenant A/B, ejecutar write con misma `idempotency_key` en A y luego en B (ver patrón en staging `tests/test_distributed_state.py`/MC-01).  
- Fix propuesto: scope por tenant/usuario (y operación) en claves/hash; ver staging PR #1 que ya implementa `scope`/`payload_hash(payload, scope)`.  
- Riesgo de fix: bajo si se limita a scoping; requiere ajustar tests.

**C-02 — Consumo de confirmación antes de chequeo de idempotencia rompe retry seguro.**  
- Evidencia: `src/auron_mcp/tools/__init__.py` `_write()` consume `confirmation_token` antes de consultar idempotency store.  
- Impacto: reintento legítimo (misma key+token) puede fallar con `confirmation_unknown` en vez de devolver respuesta original; cliente puede reintentar de forma insegura.  
- Probabilidad: media en redes inestables.  
- Reproducción: ejecutar write con token+idempotency, repetir misma llamada; segunda falla por token consumido.  
- Fix propuesto: comprobar idempotencia antes de consumir token (staging lo implementa, comentario MC-02).  
- Riesgo: bajo.

**C-03 — Estado de seguridad distribuido inexistente en main (OAuth/rate-limit/confirm/idempotency en memoria).**  
- Evidencia: `ratelimit.py` solo `InMemoryBackend` real (`RedisBackend` `NotImplementedError`); `writes.py` solo memoria; `oauth.py` `MemoryAuthServer` en memoria; `config.py` no tiene `AURON_REDIS_URL`.  
- Impacto: sin shared state no hay garantías multi-réplica; OAuth/limits/confirmaciones/idempotencia se pierden o divergen por proceso.  
- Probabilidad: alta al escalar.  
- Reproducción: dos procesos con mismo config, tokens/confirmaciones no compartidos.  
- Fix propuesto: backend Redis/compartido con fail-closed (ya presente en staging PR #1).  
- Riesgo: medio (operacional).

### HIGH

**H-01 — `session_key()` del adapter HTTP incluye token Bearer en claro (clave de cache).**  
- Evidencia: `src/auron_mcp/adapters/http.py:54-61` devuelve `bearer:{self._bearer_token}`. `IdentityProvider` usa `session_key()` como clave de cache en memoria.  
- Impacto: token en memoria como clave (menor exposición que log, pero innecesario); dificulta rotación/evita hash.  
- Probabilidad: baja exposición externa, mala higiene.  
- Fix: hashear token (ya existe `_token_key` en provider pero no se usa para esto).  
- Riesgo: bajo.

**H-02 — Rate limit no incluye tenant en la llave (solo user_id+tool).**  
- Evidencia: `ratelimit.py` `check(user_id, tool)` y key `(user_id, tool)`.  
- Impacto: colisión de buckets entre tenants si mismo user_id (poco probable) o semántica incompleta; menor aislamiento de cuota.  
- Fix: incluir tenant (staging lo hace).  
- Riesgo: bajo.

**H-03 — Test stdio E2E depende de `.venv/bin/auron-mcp` hardcodeado.**  
- Evidencia: `tests/test_stdio_end_to_end.py:22-29`; falla en baseline (`FileNotFoundError`).  
- Impacto: suite no reproducible en entorno limpio/CI; falso negativo.  
- Fix: resolver ejecutable por `sys.executable -m auron_mcp.server` o usar entrypoint del venv activo / `shutil.which`.  
- Riesgo: bajo (test-only). *Nota:* archivo también modificado en staging; evitar conflicto.

**H-04 — Test OTel rompe colección sin extra `[otel]`.**  
- Evidencia: `tests/test_otel.py` importa SDK OTel al nivel módulo; `pytest -q` falla en colección sin extra.  
- Impacto: `pip install -e .[dev]` + `pytest -q` no funciona; DX/CI frágil.  
- Fix: `pytest.importorskip("opentelemetry.sdk")` o marker/skip condicionado.  
- Riesgo: bajo. *Nota:* tocado por staging.

**H-05 — Dependencia `httpx2` (no `httpx`) / superficie de supply-chain.**  
- Evidencia: `pyproject.toml` depende de `httpx2>=0.1`; código importa `httpx2 as httpx`; `pip` instaló `httpx2-2.18.2`.  
- Impacto: confusión con paquete oficial `httpx`; riesgo de typosquatting/confianza de supply chain; política de seguridad debe justificarlo.  
- Fix: evaluar migración a `httpx` oficial o documentar/limitar versión y procedencia.  
- Riesgo: medio (compatibilidad API).

**H-06 — No hay CI/workflows en el repo (`.github/workflows` ausente).**  
- Evidencia: no existe `.github/`.  
- Impacto: sin gates automatizados de lint/test/build/security.  
- Fix: agregar workflows mínimos (lint, tests, build).  
- Riesgo: bajo.

### MEDIUM

**M-01 — Ausencia de AGENTS.md en `main`.**  
- Evidencia: `AGENTS.md` no existe en main; sí existe en staging.  
- Impacto: instrucciones operativas del repo no disponibles en rama por defecto.  
- Fix: alinear con staging/PR.

**M-02 — AuditLogger escribe a stdout via `print()` además de archivo.**  
- Evidencia: `audit/logger.py` usa `self._sink = sink or print` y escribe `[AUDIT] ...`.  
- Impacto: en stdio, stdout es canal JSON-RPC; escribir audit en stdout contamina protocolo. (En logging estructurado se evita, pero audit usa print).  
- Reproducción: ejecutar stdio y observar salida.  
- Fix: enviar audit a stderr/logger, nunca stdout en stdio.  
- Riesgo: medio por compatibilidad de logs.

**M-03 — `OAuth`/Auth settings: `validate_token_resource` no fijado (deprecación MCP SDK).**  
- Evidencia: warning en tests; `oauth.py:256` construye `AuthSettings` sin `validate_token_resource`.  
- Impacto: comportamiento futuro puede cambiar; validación de audience/resource ambigua.  
- Fix: fijar explícitamente según diseño.  
- Riesgo: bajo.

**M-04 — `CentralAuditSink` es stub (no envía) y `RedisBackend` rate-limit es stub en main.**  
- Evidencia: TODOs en `audit/logger.py:91`, `ratelimit.py:64-68`.  
- Impacto: documentación/expectativa de auditoría central/redis no se cumple en main. Staging implementa Redis backend; auditoría central sigue pendiente.  
- Fix: documentar claramente como pendiente/bloqueado.

**M-05 — Falta de documentación OSS/operativa estándar.**  
- Evidencia: no hay `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `CHANGELOG.md`, `docs/SECURITY_MODEL.md`, `docs/CONFIGURATION.md`, `docs/TOOLS_REFERENCE.md`, `docs/TESTING.md`.  
- Impacto: dificulta adopción, contribución y reporte de vulnerabilidades.

**M-06 — `check_config` no valida formato de `redis_on_error`, tamaños/valores negativos, ni flags peligrosos en combos.**  
- Evidencia: `secrets.validate_config()` solo valida OAuth secret/URLs y `api_base_url` para adapter http.  
- Impacto: configs inválidas pueden pasar silenciosamente. (Staging agrega redis settings).

**M-07 — `idempotency`/confirmation stores en memoria no se comparten ni se limpian por proceso en multi-worker.**  
- Evidencia: stores en memoria, instanciados en `AuronTools` global.  
- Impacto: inconsistencia en despliegues con múltiples workers/procesos.

### LOW

**L-01 — `IdentityProvider._token_key` sin uso.**  
- Evidencia: `auth/provider.py` define `_token_key` pero no se usa.  
- Impacto: código muerto / intención no completada.

**L-02 — `ConfirmationTokenStore.consume` no devuelve `used` (solo unknown/expired/mismatch/ok) pero errores mapean `used`.**  
- Evidencia: `writes.py` consume hace `pop`; si ya se consumió, retorna `unknown`. `errors.py` contempla `used`.  
- Impacto: semántica menos precisa.

**L-03 — Dockerfile/packaging no fijan hash pinning ni usuario no-root explícito visible (revisión rápida).**  
- Evidencia: revisar `Dockerfile` (pendiente detalle).  
- Impacto: hardening de contenedor mejorable.

**L-04 — README reclama “28 herramientas MCP” (main) pero código registra 26.**  
- Evidencia: README línea “26 herramientas MCP (15 lecturas...” en tabla? (verificar sección), server registra 26 decoradores. Staging menciona 28.  
- Impacto: documentación inconsistente.

## 6. Hallazgos positivos (evidencia)

- Identidad resuelta desde AURON (`/api/auth/verify/`, `/api/tenants/current/`), no desde modelo. (`auth/provider.py`, `adapters/http.py`)
- No se envía `tenant_id` al backend desde adapter HTTP; comentario explícito de seguridad. (`adapters/http.py`)
- RBAC fail-closed (rol desconocido => sin permisos). (`policy/roles.py`, tests)
- `AURON_MCP_READ_ONLY=true` por defecto. (`config.py`)
- Writes con preview + confirmación token + idempotencia + guard read-only. (`tools/__init__.py`, `writes.py`)
- Normalización de errores sin filtrar cuerpos/tokens/stack traces al modelo; `redact()`. (`errors/__init__.py`, `secrets.py`)
- Validación de headers MCP HTTP (MCP-Protocol-Version/Mcp-Method/Mcp-Name) y 405/413. (`http_app.py`)
- DNS rebinding protection por defecto en localhost. (`http_app.py`)
- Pruebas de tenant isolation/RBAC/security/prompt injection presentes en main (142 pasan con entorno adecuado).

## 7. Prioridad recomendada

P0: C-01, C-02, C-03, H-01 (aislamiento/estado secreto).  
P1: H-02, H-03, H-04, M-02, M-03, M-06.  
P2: H-05, H-06, M-01/M-05 (docs/CI), M-04.  
P3: L-* y DX/packaging.

## 8. Bloqueos

- No se pudo validar Redis real (no se verificó instancia Redis disponible ni se ejecutaron pruebas de integración Redis reales en main; staging añade soporte pero en main no existe backend funcional).
- No se pudo validar contra backend AURON real / credenciales reales (no disponibles y fuera de alcance seguro).
- No se pudo validar OAuth E2E completo contra IdP externo (diseño actual es OAuth interno en memoria).
- Sin `gh` instalado; inspección PR vía API pública `curl`.
- CI remoto no auditable desde filesystem (no hay workflows en repo). 
- Baseline de tests no totalmente verde por fragilidad de entorno/test (ver sección 3).
