# PR1_MERGE_AUDIT_CHECKLIST

Fecha: 2026-12-23  
PR: #1 `Promoción release 2026-11-21: staging → main (MCP gateway)`  
Fuente: `origin/staging/release-2026-11-21` (`94a1a39cdd685a5db1e4ff7b8369b1ae9b32005f`)  
Destino: `main` (`94b4938795ee2b0b439b69d913c40371fd7f502d`)  
Estado PR (GitHub API): OPEN, no mergeado.

> Auditoría sin merge. No se ejecutó commit/push/merge/rebase.

## 1. Resumen de cambios (evidencia)

- 42 archivos cambiados, +2344 / -174 (`git diff --stat main..origin/staging/release-2026-11-21`).
- Incluye: `AGENTS.md`, `.github/workflows/ci.yml`, `.github/workflows/ci-staging.yml`, `.env.example`, cambios en core (`config`, `oauth`, `ratelimit`, `writes`, `tools`, `http_app`, `adapters`, `server`, `secrets`, `audit`, `otel`), docs y tests.
- Herramientas MCP: 26 (main) -> 28 (staging).

## 2. Qué corrige/mejora PR #1 (relevante a P0)

| Hallazgo main | Estado en staging | Evidencia |
|---|---|---|
| C-01 Idempotencia/confirmación sin scope tenant | **Mitigado en código** | `writes.py` añade `scope`/`payload_hash(payload, scope)`, stores Redis con clave por scope; `tools._write` pasa `scope` tenant. |
| C-02 Consumir confirmación antes de idempotencia | **Mitigado en código** | `tools._write` comprueba idempotencia antes de `consume` (comentario MC-02). |
| C-03 Estado distribuido en memoria | **Mitigado parcialmente** | `config.py` añade `AURON_REDIS_URL`, `AURON_REDIS_ON_ERROR`, timeout; `ratelimit.py` implementa Redis backend; `writes.py` stores Redis; `oauth.py`/tests incluyen soporte Redis. **Falta validación real Redis multi-instancia.** |
| H-02 Rate-limit sin tenant | **Mitigado en código** | `ratelimit.py` usa key `(tenant_id, user_id, tool)`. |
| M-01 Falta AGENTS.md | **Mitigado** | `AGENTS.md` añadido. |
| H-06 Sin CI | **Mitigado en repo** | Añade `.github/workflows/ci.yml` y `ci-staging.yml` (requiere revisión de permisos/triggers). |
| H-03 test stdio hardcodea `.venv` | **Mitigado** | test usa `sys.executable -m auron_mcp.server`. |

## 3. Verificación ejecutada en staging (local)

Entorno: Linux, Python 3.12.3, venv temporal `/tmp/opencode/auron-mcp-staging-venv`, `pip install -e ".[dev,otel]"`.

- `ruff check src tests`: **PASS**.
- `pytest -q` (sin extra `redis`): **187 passed, 3 failed, 4 errors, 25 warnings**.

Fallos/errores a resolver/entender antes de merge:
1. `tests/test_oauth.py::test_mcp_requires_authentication_with_scope_challenge` — espera `error="invalid_token"` en challenge; no aparece con SDK actual (también falla en main). Revisar expectativa vs comportamiento MCP SDK/`validate_token_resource`.
2. `tests/test_stdio_end_to_end.py::test_stdio_session_calls_a_tool_and_resource` — falló en corrida local; staging cambió el arranque a `sys.executable -m`; requiere repro/depuración.
3. `tests/test_redis_live.py` (4 errors, 1 failed) — requiere `redis` extra y Redis real. **BLOCKED en este entorno**; no evidencia fallo lógico.

Warnings: `MCPDeprecationWarning` por `AuthSettings.validate_token_resource` no fijado.

## 4. Riesgos de merge

- **Conflicto funcional con trabajo local no commiteado en `main`:** actualmente hay archivos untracked de auditoría/docs en main (`reports/*`, `SECURITY.md`, etc.). No bloquean merge, pero sí ensucian working tree.
- **Cambios de contrato/estado:** añade Redis/settings nuevas (`AURON_REDIS_URL`, fail-closed/open). Requiere documentar defaults y comportamiento operacional.
- **OAuth/Redis:** soporte nuevo; requiere pruebas reales con Redis para afirmar atomicidad/failover.
- **CI workflows nuevos:** revisar permisos `GITHUB_TOKEN`, triggers y actions pinning antes de confiar.
- **Dependencia `httpx2`:** sigue presente (supply-chain a evaluar).
- **Tests rojos/blocked:** no declarar merge “green” hasta aclarar 2 fallos + redis live en entorno con Redis.
- **Compatibilidad:** staging cambia README/docs/config/tools; revisar alineación de conteo 28 tools y nombres.

## 5. Checklist de verificación previa a merge (humano)

### Código/seguridad
- [ ] Revisar diff completo de `oauth.py`, `writes.py`, `ratelimit.py`, `tools/__init__.py`, `config.py`, `http_app.py`, `adapters/http.py`.
- [ ] Confirmar que `AURON_MCP_READ_ONLY=true` sigue por defecto.
- [ ] Confirmar scoping tenant en confirm/idempotency/rate-limit (incluye casos cross-tenant).
- [ ] Confirmar fail-closed en Redis no disponible (`AURON_REDIS_ON_ERROR`).
- [ ] Confirmar que no se filtran secretos en logs/errores.

### Pruebas (mínimo)
- [ ] `python -m ruff check src tests` en staging (PASS observado localmente).
- [ ] `python -m pytest -q` en staging con `[dev,otel,redis]`.
- [ ] Ejecutar `tests/test_redis_live.py` con Redis real disponible.
- [ ] Probar 2 instancias MCP contra mismo Redis (confirmación single-use, idempotencia, rate-limit, restart).
- [ ] Reproducir/fijar fallo OAuth challenge.
- [ ] Reproducir/fijar fallo stdio e2e en staging.

### CI/workflows
- [ ] Revisar `.github/workflows/ci.yml` y `ci-staging.yml` (permisos mínimos, sin secretos expuestos, pinning de actions).
- [ ] Confirmar que CI ejecuta lint+tests+build.

### Docs/OSS
- [ ] Alinear README/tool count (28) y docs de configuración Redis.
- [ ] Añadir SECURITY/CONTRIBUTING/CODE_OF_CONDUCT/CHANGELOG (estos archivos existen como untracked en main workspace, no en staging).
- [ ] Verificar `.env.example` sin secretos reales.

### Operación
- [ ] Definir política Redis obligatoria en multi-réplica.
- [ ] Validar configuración HTTP/OAuth en entorno de staging real.
- [ ] Confirmar no despliegue automático.

## 6. Recomendación

**GO condicionado (no GO ciego).**  
PR #1 corrige P0 críticos de main y mejora calidad (ruff/tests/CI). Antes de merge humano: resolver 2 fallos no-Redis, correr redis live con Redis real, y revisar workflows. No hacer merge automático.
