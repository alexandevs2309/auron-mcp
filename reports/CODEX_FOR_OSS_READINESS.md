# CODEX_FOR_OSS_READINESS

Fecha: 2026-12-23  
Proyecto: `alexandevs2309/auron-mcp` (AURON MCP)  
Rama evaluada: `main` @ `94b4938795ee2b0b439b69d913c40371fd7f502d`  
PR abierto relevante: #1 `staging/release-2026-11-21 -> main` (no mergeado)

## 1. Descripción del proyecto

AURON MCP es un servidor MCP (Python) que expone herramientas de lectura y operaciones controladas de escritura para el ecosistema AURON (POS/agenda/fiscal) mediante MCP stdio y Streamable HTTP, con identidad derivada del backend AURON, RBAC y controles de seguridad.

## 2. Problema que resuelve

Permite a clientes/agentes MCP consultar y operar datos de AURON sin exponer credenciales al modelo y con controles de autorización, confirmación e idempotencia para acciones sensibles.

## 3. Importancia en el ecosistema MCP

Proporciona un gateway MCP orientado a dominio (negocio/fiscal) con patrones relevantes para MCP en producción: auth, RBAC, tenant isolation, confirmación de writes, idempotencia, auditoría y transporte HTTP con validaciones de protocolo.

## 4. Funcionalidades comprobadas (main)

Comprobado por código/pruebas locales:
- 26 tools MCP + 1 resource (`auron://context/current`) + 1 prompt (`daily_business_review`).
- Identidad desde backend (`/api/auth/verify/` + `/api/tenants/current/`), no tenant model-supplied.
- RBAC fail-closed por permisos/roles.
- Read-only por defecto; writes con preview/confirmación/idempotencia.
- Normalización/redacción de errores.
- Suite de tests: 142 passed, 2 failed, 23 warnings (con deps `[dev,otel]`); 1 error lint.

No comprobado:
- Redis real multi-instancia (main no tiene backend funcional; staging sí).
- E2E con backend AURON real.
- CI remoto (no workflows en repo).

## 5. Estado de mantenimiento

- Actividad reciente visible en git (últimos commits 2026 en historial).
- PR #1 abierto con hardening importante pendiente de merge.
- Licencia MIT presente.

## 6. Evidencia de pruebas

Ver `reports/TEST_RESULTS.md`.
- Lint: FAIL (I001).
- Pytest (dev+otel): 2 failed, 142 passed, 23 warnings.
- Fallos son de reproducibilidad/expectativa SDK, no de lógica de negocio principal.

## 7. Seguridad

Ver `reports/SECURITY_FINDINGS.md`.
Fortalezas: identidad backend, RBAC fail-closed, read-only default, redacción, confirm/idempotency pattern.
Debilidades abiertas (main): scoping tenant en stores de write, orden confirm/idempotency, estado distribuido solo memoria, sin CI security, dependencia `httpx2`.

## 8. Documentación

Existe: README, docs de arquitectura/conexión/roadmap/deploy/WAF/auditoría.  
Faltan para estándar OSS fuerte: SECURITY.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md, CHANGELOG, docs de security model/config/tools/testing detalladas y consistencia total README<->código.

## 9. Licencia

MIT (`LICENSE`).

## 10. Rol del mantenedor

- Owner/maintainer visible en repo/PR: `alexandevs2309`.
- Sin acceso a datos privados de mantenedor; no se incluyen datos personales.

## 11. Actividad de desarrollo

- Historial reciente y PR activo (#1). 
- Staging contiene 6 commits adicionales con hardening (según diff).

## 12. Limitaciones conocidas

- Main no incluye fixes de PR #1.
- No hay validación real de Redis/multi-instancia en esta auditoría.
- No hay CI en repo.
- Baseline de tests no completamente verde en entorno limpio.
- No afirmar envío e-CF DGII/certificación DGII como implementado/validado.

## 13. Plan de evolución (propuesto)

1. Revisar/mergear PR #1 con verificación.
2. Corregir reproducibilidad de tests/lint y agregar CI.
3. Añadir SECURITY/CONTRIBUTING/CoC/CHANGELOG y docs de referencia.
4. Validar Redis real (2 instancias, concurrencia, failover) y documentar.
5. Publicar release/paquete solo tras aprobación humana y gates verdes.

## 14. Evidencia pública verificable

- Repo público: https://github.com/alexandevs2309/auron-mcp
- PR público #1: https://github.com/alexandevs2309/auron-mcp/pull/1
- Licencia MIT en repo.
- Código y tests presentes en repo.

No se inventan usuarios, estrellas, descargas ni adopción.

## 15. Borrador de justificación de candidatura (<= 500 caracteres)

AURON MCP es un servidor MCP open source (MIT) para exponer operaciones de AURON con identidad backend-derived, RBAC fail-closed y writes con confirmación/idempotencia. Buscamos apoyo de Codex para endurecer seguridad multi-tenant, CI/tests reproducibles y docs para adopción comunitaria. Evidencia: repo público, PR #1 de hardening y auditoría técnica local con hallazgos y plan.

(≈417 caracteres)

## 16. Qué falta para postular con solidez

- Baseline CI verde en main.
- Merge/verificación de PR #1.
- Docs OSS completas y consistentes.
- Validación Redis real documentada.
- Evidencia de uso/adopción real (si existe) sin inventarla.
