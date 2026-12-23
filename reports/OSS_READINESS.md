# OSS_READINESS

Fecha: 2026-12-23  
Rama/HEAD auditado: `main` @ `94b4938795ee2b0b439b69d913c40371fd7f502d`

## Estado por área

| Área | Estado | Evidencia / nota |
|---|---|---|
| Identidad desde backend (no model-supplied) | **PASS (código main)** | `IdentityProvider` usa `auth_verify`/`tenant_current`; adapter HTTP no envía tenant. |
| Aislamiento tenant (código) | **PARTIAL** | Controles en policy/adapter/tests existen; pero idempotencia/confirmación no scoped por tenant en main (C-01). Staging mitiga. |
| RBAC fail-closed | **PASS** | `policy/roles.py` unknown role => empty; tests RBAC presentes. |
| Writes seguras (preview+confirm+idempotency+read_only) | **PARTIAL** | Patrón existe; orden idempotencia/confirmación incorrecto en main (C-02); sin scope tenant (C-01). |
| Redis / estado distribuido | **FAIL (main) / PARTIAL (staging)** | Main: RedisBackend NotImplemented; stores en memoria. Staging: implementa Redis. No validación real ejecutada. |
| OAuth | **PARTIAL** | OAuth interno en memoria, fail-fast para secret default; deprecación `validate_token_resource`; sin pruebas de despliegue real. |
| Auditoría | **PARTIAL** | JSONL local existe; `print()` a stdout (riesgo stdio); CentralAuditSink stub. |
| Pruebas reproducibles | **PARTIAL** | 142 passed / 2 failed / 1 lint error en baseline; test OTel rompe sin extra; test stdio hardcodea `.venv`. |
| CI/CD | **FAIL** | No `.github/workflows`. |
| Documentación OSS | **PARTIAL** | README/docs existen; faltan SECURITY/CONTRIBUTING/CODE_OF_CONDUCT/CHANGELOG y docs de seguridad/config/tools/testing detalladas. |
| Empaquetado | **PARTIAL** | `pyproject.toml` y build backend existen; no se construyó wheel/sdist en esta pasada; dependencia `httpx2` requiere decisión. |
| DX instalación local | **PARTIAL** | Instalación editable funciona en venv; pero tests baseline no verdes en limpio. |
| Seguridad de cadena de suministro | **PARTIAL** | Dependencias declaradas; sin workflow de scanning; `httpx2` no estándar. |
| Preparación candidatura OSS | **PARTIAL** | Proyecto real con funcionalidad y seguridad base; faltan CI, docs OSS completas, baseline verde reproducible, evidencia pública de uso/adopción. |

## Lo que está demostrablemente bien

- MCP server funcional a nivel de código con 26 tools + 1 resource + 1 prompt en main.
- Controles de seguridad base: identidad backend-derived, tenant no model-supplied, RBAC fail-closed, read-only default, redacción de secretos en errores/log fields.
- Pruebas de seguridad/RBAC/tenant isolation existen y mayormente pasan.

## Lo que bloquea “profesional / production-ready”

1. PR #1 (staging) no mergeado: main carece de fixes de estado distribuido/scope.
2. Sin CI.
3. Baseline de tests no verde en limpio.
4. Falta documentación OSS/comunidad (SECURITY/CONTRIBUTING/CoC/Changelog).
5. Falta validación real Redis/multi-instancia.
6. Dependencia `httpx2` y warnings/deprecaciones sin resolver.

## Recomendación honesta

**No marcar como listo para producción multi-réplica ni como “certificado seguro”.**  
Estado recomendado: **beta técnica con controles de seguridad parciales en main; staging contiene mejoras importantes pendientes de merge/revisión**.
