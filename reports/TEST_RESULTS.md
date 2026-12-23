# TEST_RESULTS

Fecha: 2026-12-23  
Rama/HEAD auditado: `main` @ `94b4938795ee2b0b439b69d913c40371fd7f502d`  
Directorio: `/home/auron/mcp`

## Entorno

- OS: Linux
- Python: 3.12.3 (`/usr/bin/python3`)
- Venv aislado: `/tmp/opencode/auron-mcp-venv`
- Instalación: `python -m pip install -e ".[dev,otel]"` (exit 0)
- Paquetes relevantes observados: `mcp 2.4.1`, `httpx2 2.18.2`, `pytest 8.4.2`, `ruff 0.17.8`, `opentelemetry-sdk 1.46.2`.

## Comandos ejecutados

### 1) Lint

Comando:
```bash
cd /home/auron/mcp && /tmp/opencode/auron-mcp-venv/bin/python -m ruff check src tests
```

Resultado: **FAIL (exit 1)**

Salida relevante:
- `I001 [*] Import block is un-sorted or un-formatted` en `tests/test_stdio_end_to_end.py:13` (1 error, auto-fixable).

### 2) Tests (sin extra OTel)

Comando:
```bash
cd /home/auron/mcp && /tmp/opencode/auron-mcp-venv/bin/python -m pytest -q
```

Resultado: **ERROR en colección (exit 2)**

Salida relevante:
- `ERROR tests/test_otel.py` — `ModuleNotFoundError: No module named 'opentelemetry.sdk'` (import a nivel módulo en `tests/test_otel.py:14`).

### 3) Tests (con extra OTel)

Comando:
```bash
cd /home/auron/mcp && /tmp/opencode/auron-mcp-venv/bin/python -m pytest -q
```

Resultado: **FAIL (exit 1)** — `2 failed, 142 passed, 23 warnings in 3.18s`

Fallos:
1. `tests/test_oauth.py::test_mcp_requires_authentication_with_scope_challenge`
   - Esperado por test: `error="invalid_token"` presente en header `WWW-Authenticate` para request sin token.
   - Observado: challenge contenía `Bearer resource_metadata="http://127.0.0.1:8765/.well-known/oauth-protected-resource/mcp", scope="mcp"` (sin `error="invalid_token"`).
   - Clasificación: discrepancia test/SDK-comportamiento observado (SDK `mcp 2.4.1`); requiere revisión de expectativa o ajuste middleware.

2. `tests/test_stdio_end_to_end.py::test_stdio_session_calls_a_tool_and_resource[asyncio]`
   - Error: `FileNotFoundError: [Errno 2] No such file or directory: '/home/auron/mcp/.venv/bin/auron-mcp'`.
   - Causa: el test hardcodea `../.venv/bin/auron-mcp`; no usa el ejecutable del entorno actual.
   - Clasificación: fragilidad de entorno/test (no falla de lógica MCP).

Warnings observados:
- `MCPDeprecationWarning`: `AuthSettings.validate_token_resource` no está fijado (`src/auron_mcp/oauth.py:256`, y en test).

## Tests no ejecutados / omitidos

| Área | Estado | Motivo |
|---|---|---|
| Integración Redis real (dos instancias, atomicidad, failover) | **BLOCKED** | `main` no implementa backend Redis funcional (staging PR #1 sí). No se verificó instancia Redis local disponible; no se realizaron pruebas reales contra Redis. |
| E2E contra backend AURON real | **BLOCKED** | No hay credenciales/entorno AURON real; fuera de alcance y prohibido usar datos reales. |
| OAuth contra proveedor externo / IdP real | **NOT_APPLICABLE/BLOCKED** | Implementación actual es OAuth interno en memoria; no hay IdP externo configurado. |
| Carga/estrés (`pytest -m load`) | **NOT RUN** | No ejecutado en esta baseline para evitar consumo innecesario; se priorizó suite default. |
| CI remoto (GitHub Actions) | **NOT_APPLICABLE** | No existe `.github/workflows` en el repo. |

## Cobertura

- No se ejecutó medición de cobertura.
- No se afirma porcentaje de cobertura.
- Observación cualitativa: existen tests de RBAC, tenant isolation, security, prompt injection, HTTP transport, writes, ratelimit, audit, policy, config; pero baseline tiene fallos de reproducibilidad.

## Resumen ejecutivo

- Lint: FAIL (1 issue).
- Pytest default (con deps completas incl. otel): 142 passed / 2 failed / 23 warnings.
- Pytest default (sin otel): colección falla.
- Riesgo principal de testing: señal no confiable en entorno limpio por acoplamiento a `.venv` y al extra OTel.
