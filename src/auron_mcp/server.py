import sys
import traceback
from collections.abc import Awaitable, Callable
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context
from mcp.types import ToolAnnotations

from .adapters.base import AdapterError
from .adapters.http import HttpAuronAdapter
from .adapters.mock import MockAuronAdapter
from .audit import AuditLogger
from .auth import IdentityProvider, IdentityUnavailableError
from .config import settings
from .context import new_context, new_trace_id
from .errors import (
    ConfirmationError,
    SharedStateUnavailableError,
    WriteDisabledError,
    normalize_error,
)
from .logging import logger
from .policy import AuthorizationError, PolicyEngine
from .ratelimit import InMemoryBackend, RateLimiter, RateLimitError, RedisBackend
from .tools import AuronTools
from .writes import RedisConfirmationTokenStore, RedisIdempotencyStore

_KNOWN_EXCEPTIONS = (
    AuthorizationError,
    RateLimitError,
    IdentityUnavailableError,
    AdapterError,
    WriteDisabledError,
    ConfirmationError,
    SharedStateUnavailableError,
)


def build_adapter():
    if settings.adapter == "http":
        from .manage import load_session_cookies

        return HttpAuronAdapter(
            settings.api_base_url,
            timeout=settings.http_timeout_seconds,
            bearer_token=settings.api_token,
            cookies=load_session_cookies(),
        )
    return MockAuronAdapter()


def build_rate_limiter() -> RateLimiter:
    backend = (
        RedisBackend(
            settings.redis_url,
            on_error=settings.redis_on_error,
            timeout_seconds=settings.redis_timeout_seconds,
        )
        if settings.redis_url
        else InMemoryBackend()
    )
    return RateLimiter(
        max_calls=settings.rate_limit_max_calls,
        window_seconds=settings.rate_limit_window_seconds,
        backend=backend,
    )


def build_write_stores() -> tuple[Any | None, Any | None]:
    """Redis-backed confirmation/idempotency stores when AURON_REDIS_URL is set."""
    if not settings.redis_url:
        return None, None
    return (
        RedisConfirmationTokenStore(
            settings.redis_url,
            ttl_seconds=settings.confirmation_ttl_seconds,
            timeout_seconds=settings.redis_timeout_seconds,
        ),
        RedisIdempotencyStore(
            settings.redis_url,
            ttl_seconds=settings.idempotency_ttl_seconds,
            timeout_seconds=settings.redis_timeout_seconds,
        ),
    )


adapter = build_adapter()
identity_provider = IdentityProvider(
    adapter,
    cache_ttl=settings.identity_cache_ttl,
    allow_superuser_without_tenant=settings.allow_superuser_without_tenant,
)
policy = PolicyEngine(allow_superuser_without_tenant=settings.allow_superuser_without_tenant)
audit = AuditLogger(settings.audit_log_path or None)
rate_limiter = build_rate_limiter()
confirmations, idempotency = build_write_stores()
tools = AuronTools(
    adapter,
    policy,
    audit,
    rate_limiter,
    confirmations=confirmations,
    idempotency=idempotency,
)

mcp = MCPServer(settings.name)


async def _context(trace_id: str | None = None):
    """Build the per-call RequestContext from the authenticated AURON identity.

    The trace_id is the real MCP request id (see `_with_context`); a fresh id
    is only generated as a fallback when no incoming request is available
    (e.g. direct internal invocations).
    """
    identity = await identity_provider.resolve()
    return new_context(identity, trace_id=trace_id or new_trace_id())


async def _safe(call: Awaitable[dict[str, Any]]) -> dict[str, Any]:
    """Error boundary: convert internal failures into clean model-safe payloads.

    Nothing internal — exception messages, tokens, upstream bodies, stack
    traces — ever reaches the model. Unknown errors are logged server-side
    (stderr only, never stdout, which is the stdio transport) and reported
    as a generic "internal" error.
    """
    try:
        return await call
    except _KNOWN_EXCEPTIONS:
        return normalize_error(sys.exc_info()[1])
    except Exception:  # noqa: BLE001 - the boundary catches everything
        exc = sys.exc_info()[1]
        traceback.print_exc(file=sys.stderr)
        logger.error(
            "unhandled.error",
            error_type=type(exc).__name__,
            error_message=str(exc),
        )
        return normalize_error(exc)


async def _with_context(fn, mcp_ctx: Context | None = None):
    """Resolve the authenticated context and run a tool with it.

    The trace_id propagates from the incoming MCP request id (`mcp_ctx`),
    not a per-call UUID. Kept inside the error boundary so a missing/expired
    session surfaces as a clean `{"error": "unauthorized", ...}` payload
    instead of a raised IdentityUnavailableError escaping to the MCP transport.
    """
    trace_id = None
    if mcp_ctx is not None:
        try:
            trace_id = mcp_ctx.request_id
        except ValueError:
            # Context without a live wire request (e.g. in-process
            # `mcp.call_tool`): fall back to a fresh trace id.
            trace_id = None
    ctx = await _context(trace_id)
    return await fn(ctx)


def _make_handlers(t: AuronTools) -> dict[str, Callable[..., Awaitable[dict[str, Any]]]]:
    """Build MCP tool handlers bound to a specific AuronTools instance.

    Every handler closes over ``t`` instead of the module-global ``tools`` so a
    custom server registered with a custom ``tools_instance`` never leaks into
    or reads from the default provider instance.
    """
    async def auron_sales_summary(ctx: Context | None = None) -> dict:
        """Read today's sales summary for the authenticated AURON tenant."""
        return await _safe(_with_context(t.sales_summary, ctx))

    async def auron_appointments_today(ctx: Context | None = None) -> dict:
        """Read today's appointments for the authenticated AURON tenant."""
        return await _safe(_with_context(t.appointments_today, ctx))

    async def auron_clients_search(query: str, limit: int = 20, ctx: Context | None = None) -> dict:
        """Search clients inside the authenticated AURON tenant (max 100 results)."""
        return await _safe(_with_context(t.clients_search_factory(query, limit), ctx))

    async def auron_inventory_alerts(ctx: Context | None = None) -> dict:
        """Read low-stock inventory alerts for the authenticated AURON tenant."""
        return await _safe(_with_context(t.inventory_alerts, ctx))

    async def auron_employee_performance(
        employee_id: str | None = None, ctx: Context | None = None
    ) -> dict:
        """Read employee performance for the authenticated AURON tenant."""
        return await _safe(_with_context(t.employee_performance_factory(employee_id), ctx))

    async def auron_system_health(ctx: Context | None = None) -> dict:
        """Read AURON API and MCP health."""
        return await _safe(_with_context(t.system_health, ctx))

    async def auron_services_list(ctx: Context | None = None) -> dict:
        """List the services offered by the authenticated AURON tenant."""
        return await _safe(_with_context(t.services_list, ctx))

    async def auron_employees_list(ctx: Context | None = None) -> dict:
        """List employees of the authenticated AURON tenant."""
        return await _safe(_with_context(t.employees_list, ctx))

    async def auron_branches_list(ctx: Context | None = None) -> dict:
        """List branches of the authenticated AURON tenant."""
        return await _safe(_with_context(t.branches_list, ctx))

    async def auron_products_list(ctx: Context | None = None) -> dict:
        """List products in the authenticated AURON tenant's inventory."""
        return await _safe(_with_context(t.products_list, ctx))

    async def auron_dashboard_stats(ctx: Context | None = None) -> dict:
        """Read dashboard statistics for the authenticated AURON tenant."""
        return await _safe(_with_context(t.dashboard_stats, ctx))

    async def auron_daily_review(ctx: Context | None = None) -> dict:
        """Compound daily business review for the authenticated AURON tenant.

        One call covering sales, today's appointments, low-stock inventory and
        employee performance. Requires every underlying read permission.
        """
        return await _safe(_with_context(t.daily_review, ctx))

    async def auron_inventory_review(ctx: Context | None = None) -> dict:
        """Inventory review for the authenticated AURON tenant.

        Full product list plus low-stock alerts in one call.
        """
        return await _safe(_with_context(t.inventory_review, ctx))

    async def auron_revenue_analysis(ctx: Context | None = None) -> dict:
        """Revenue analysis for the authenticated AURON tenant.

        Dashboard stats plus today's sales summary in one call.
        """
        return await _safe(_with_context(t.revenue_analysis, ctx))

    async def auron_employee_performance_review(ctx: Context | None = None) -> dict:
        """Employee review for the authenticated AURON tenant.

        Performance report plus the employee roster in one call.
        """
        return await _safe(_with_context(t.employee_performance_review, ctx))

    async def auron_preview_create_appointment(payload: dict, ctx: Context | None = None) -> dict:
        """Phase 1 of appointment creation: describe the intended effect and obtain
        a single-use confirmation_token to execute `auron_create_appointment`.
        No data is written by this call. Requires an idempotency_key on phase 2.
        """
        return await _safe(_with_context(lambda c: t.preview_create_appointment(c, payload), ctx))

    async def auron_create_appointment(
        payload: dict,
        idempotency_key: str,
        confirmation_token: str,
        ctx: Context | None = None,
    ) -> dict:
        """Create an appointment (phase 2). Requires the confirmation_token from
        `auron_preview_create_appointment` and a client-generated idempotency_key.
        Replaying the same key returns the original result without side effects.
        """
        return await _safe(
            _with_context(
                lambda c: t.create_appointment(
                    c, payload, idempotency_key=idempotency_key, confirmation_token=confirmation_token
                ),
                ctx,
            )
        )

    async def auron_preview_cancel_appointment(appointment_id: str, ctx: Context | None = None) -> dict:
        """Phase 1 of cancellation: preview the effect and obtain a single-use
        confirmation_token for `auron_cancel_appointment`. No data is changed.
        """
        return await _safe(
            _with_context(lambda c: t.preview_cancel_appointment(c, appointment_id), ctx)
        )

    async def auron_cancel_appointment(
        appointment_id: str,
        idempotency_key: str,
        confirmation_token: str,
        ctx: Context | None = None,
    ) -> dict:
        """Cancel an appointment (phase 2). Requires the confirmation_token from
        `auron_preview_cancel_appointment` plus an idempotency_key. The record is
        kept and its status changes to cancelled.
        """
        return await _safe(
            _with_context(
                lambda c: t.cancel_appointment(
                    c,
                    appointment_id,
                    idempotency_key=idempotency_key,
                    confirmation_token=confirmation_token,
                ),
                ctx,
            )
        )

    async def auron_preview_update_appointment(
        appointment_id: str, changes: dict, ctx: Context | None = None
    ) -> dict:
        """MC-03: preview a low-impact appointment update and obtain the single-use
        `confirmation_token` required by `auron_update_appointment`. No write occurs.
        """
        return await _safe(
            _with_context(
                lambda c: t.preview_update_appointment(c, appointment_id, changes), ctx
            )
        )

    async def auron_update_appointment(
        appointment_id: str,
        changes: dict,
        idempotency_key: str,
        confirmation_token: str,
        ctx: Context | None = None,
    ) -> dict:
        """Update low-impact appointment fields (service, branch, description).

        Phase 2: requires the token from `auron_preview_update_appointment` plus a
        client-generated `idempotency_key`. Replays return the original response.
        """
        return await _safe(
            _with_context(
                lambda c: t.update_appointment(
                    c,
                    appointment_id,
                    changes,
                    idempotency_key=idempotency_key,
                    confirmation_token=confirmation_token,
                ),
                ctx,
            )
        )

    async def auron_preview_reschedule_appointment(
        appointment_id: str, new_datetime: str, ctx: Context | None = None
    ) -> dict:
        """MC-03: preview a reschedule and obtain the single-use `confirmation_token`
        required by `auron_reschedule_appointment`. No write occurs.
        """
        return await _safe(
            _with_context(
                lambda c: t.preview_reschedule_appointment(c, appointment_id, new_datetime), ctx
            )
        )

    async def auron_reschedule_appointment(
        appointment_id: str,
        new_datetime: str,
        idempotency_key: str,
        confirmation_token: str,
        ctx: Context | None = None,
    ) -> dict:
        """Move an appointment via the backend's standalone reschedule endpoint.

        Phase 2: requires the token from `auron_preview_reschedule_appointment` plus
        a client-generated `idempotency_key`.
        """
        return await _safe(
            _with_context(
                lambda c: t.reschedule_appointment(
                    c,
                    appointment_id,
                    new_datetime,
                    idempotency_key=idempotency_key,
                    confirmation_token=confirmation_token,
                ),
                ctx,
            )
        )

    # --- fiscal tools (M3: ECF / NCF) ----------------------------------------

    async def auron_ncf_sequences(ctx: Context | None = None) -> dict:
        """List NCF sequences for the authenticated AURON tenant: type, range,
        remaining count, exhaustion and expiry status.
        """
        return await _safe(_with_context(t.ncf_sequences, ctx))

    async def auron_fiscal_summary(ctx: Context | None = None) -> dict:
        """Fiscal summary for the authenticated AURON tenant (accumulated, not
        per-day): sales count by NCF type, taxable/exempt totals, ITBIS and
        voided/refunded counts. Propina is not exposed by the backend.
        """
        return await _safe(_with_context(t.fiscal_summary, ctx))

    async def auron_sale_fiscal_detail(sale_id: str, ctx: Context | None = None) -> dict:
        """Fiscal detail of a single sale: NCF number, RNC, tax breakdown (ITBIS,
        Propina), line items and payment method.
        """
        return await _safe(_with_context(lambda c: t.sale_fiscal_detail(c, sale_id), ctx))

    async def auron_preview_void_sale(sale_id: str, ctx: Context | None = None) -> dict:
        """Phase 1 of sale voiding: describe the effect and obtain a single-use
        confirmation_token for `auron_void_sale`. No data is changed.
        """
        return await _safe(_with_context(lambda c: t.preview_void_sale(c, sale_id), ctx))

    async def auron_void_sale(
        sale_id: str,
        idempotency_key: str,
        confirmation_token: str,
        ctx: Context | None = None,
    ) -> dict:
        """Void a sale (phase 2). Requires the confirmation_token from
        `auron_preview_void_sale` and an idempotency_key. The NCF remains
        consumed per DGII rules — it is not recycled.
        """
        return await _safe(
            _with_context(
                lambda c: t.void_sale(
                    c,
                    sale_id,
                    idempotency_key=idempotency_key,
                    confirmation_token=confirmation_token,
                ),
                ctx,
            )
        )

    async def auron_capabilities(ctx: Context | None = None) -> dict:
        """List capabilities supported by the active provider (discovery)."""
        return await _safe(_with_context(t.capabilities, ctx))

    return {
        "auron_sales_summary": auron_sales_summary,
        "auron_appointments_today": auron_appointments_today,
        "auron_clients_search": auron_clients_search,
        "auron_inventory_alerts": auron_inventory_alerts,
        "auron_employee_performance": auron_employee_performance,
        "auron_system_health": auron_system_health,
        "auron_services_list": auron_services_list,
        "auron_employees_list": auron_employees_list,
        "auron_branches_list": auron_branches_list,
        "auron_products_list": auron_products_list,
        "auron_dashboard_stats": auron_dashboard_stats,
        "auron_daily_review": auron_daily_review,
        "auron_inventory_review": auron_inventory_review,
        "auron_revenue_analysis": auron_revenue_analysis,
        "auron_employee_performance_review": auron_employee_performance_review,
        "auron_preview_create_appointment": auron_preview_create_appointment,
        "auron_create_appointment": auron_create_appointment,
        "auron_preview_cancel_appointment": auron_preview_cancel_appointment,
        "auron_cancel_appointment": auron_cancel_appointment,
        "auron_preview_update_appointment": auron_preview_update_appointment,
        "auron_update_appointment": auron_update_appointment,
        "auron_preview_reschedule_appointment": auron_preview_reschedule_appointment,
        "auron_reschedule_appointment": auron_reschedule_appointment,
        "auron_ncf_sequences": auron_ncf_sequences,
        "auron_fiscal_summary": auron_fiscal_summary,
        "auron_sale_fiscal_detail": auron_sale_fiscal_detail,
        "auron_preview_void_sale": auron_preview_void_sale,
        "auron_void_sale": auron_void_sale,
        "auron_capabilities": auron_capabilities,
    }


_DEFAULT_HANDLERS = _make_handlers(tools)
# Backwards-compatible module-level aliases for direct callers/tests using
# the default AuronTools instance. MCP registration binds to the instance
# passed to register_tools(), never to these aliases.
globals().update(_DEFAULT_HANDLERS)


@mcp.resource("auron://context/current")
async def current_context() -> str:
    """Describe the current authenticated AURON scope."""
    ctx = await _context()
    identity = ctx.identity
    return (
        f"tenant_id={identity.tenant_id}\n"
        f"tenant_subdomain={identity.tenant_subdomain}\n"
        f"user_id={identity.user_id}\n"
        f"role={identity.role}\n"
        f"read_only={settings.read_only}"
    )


@mcp.prompt()
def daily_business_review() -> str:
    """Reusable prompt for a daily AURON business review."""
    return (
        "Perform a concise daily business review using the available AURON tools. "
        "Prefer the `auron_daily_review` compound tool for one consolidated digest "
        "of sales, appointments, inventory alerts and employee performance. "
        "Separate observed facts from interpretation and flag anything requiring action."
    )


def _supported_capability_ids(supported=None):
    if supported is None:
        from .integration.auron_beauty import auron_beauty_capabilities
        return {c.id for c in auron_beauty_capabilities()}
    return set(supported)


# Atomic Preview/Write pairs: write tools require a preview-issued token.
# Register neither side unless both capabilities are supported.
PREVIEW_WRITE_PAIRS: tuple[tuple[str, str], ...] = (
    ("auron_preview_create_appointment", "auron_create_appointment"),
    ("auron_preview_cancel_appointment", "auron_cancel_appointment"),
    ("auron_preview_update_appointment", "auron_update_appointment"),
    ("auron_preview_reschedule_appointment", "auron_reschedule_appointment"),
    ("auron_preview_void_sale", "auron_void_sale"),
)
_PAIR_BY_TOOL = {name: pair for pair in PREVIEW_WRITE_PAIRS for name in pair}


# Tool annotations by registration order; handlers are looked up from the
# instance-bound handler map built by _make_handlers().
_TOOL_SPECS: tuple[tuple[str, ToolAnnotations], ...] = (
    ('auron_sales_summary', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_appointments_today', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_clients_search', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_inventory_alerts', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_employee_performance', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_system_health', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_services_list', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_employees_list', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_branches_list', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_products_list', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_dashboard_stats', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_daily_review', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_inventory_review', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_revenue_analysis', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_employee_performance_review', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_preview_create_appointment', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_create_appointment', ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_preview_cancel_appointment', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_cancel_appointment', ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_preview_update_appointment', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_update_appointment', ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_preview_reschedule_appointment', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_reschedule_appointment', ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_ncf_sequences', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_fiscal_summary', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_sale_fiscal_detail', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_preview_void_sale', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
    ('auron_void_sale', ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=True)),
    ('auron_capabilities', ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)),
)


def register_tools(server=mcp, supported_capability_ids=None, tools_instance=None):
    """Register MCP tools filtered by supported capability IDs.

    M0: capability-driven registration. Default is full AURON Beauty catalog.
    Preview/Write pairs are atomic: both register only when both supported.

    When restricting capabilities, ``tools_instance`` is required so the
    AuronTools discovery surface stays in sync with the registered tools.
    Every registered handler is bound to ``tools_instance`` (or the default
    module-level ``tools``), never to a different provider instance.
    """
    if supported_capability_ids is not None and tools_instance is None:
        raise ValueError(
            "tools_instance is required when supported_capability_ids is provided; "
            "pass the AuronTools instance to keep registration and discovery in sync"
        )
    from .integration.tool_catalog import catalog_by_tool_name
    supported = _supported_capability_ids(supported_capability_ids)
    catalog = catalog_by_tool_name()
    bound_handlers = (
        _DEFAULT_HANDLERS
        if tools_instance is None or tools_instance is tools
        else _make_handlers(tools_instance)
    )
    specs = [(name, bound_handlers[name], annotations) for name, annotations in _TOOL_SPECS]
    registered = []
    registered_capability_ids: set[str] = set()
    for tool_name, fn, annotations in specs:
        mapping = catalog.get(tool_name)
        if mapping is not None and mapping.capability_id not in supported:
            continue
        pair = _PAIR_BY_TOOL.get(tool_name)
        if pair is not None:
            preview_name, write_name = pair
            preview_mapping = catalog.get(preview_name)
            write_mapping = catalog.get(write_name)
            # Atomic pair: require both mappings and both capabilities supported.
            if (
                preview_mapping is None
                or write_mapping is None
                or preview_mapping.capability_id not in supported
                or write_mapping.capability_id not in supported
            ):
                continue
        server.add_tool(fn, name=tool_name, annotations=annotations)
        registered.append(tool_name)
        if mapping is not None:
            registered_capability_ids.add(mapping.capability_id)
    if tools_instance is not None:
        tools_instance.supported_capability_ids = registered_capability_ids
    return registered


register_tools(tools_instance=tools)


def main() -> None:
    from .secrets import ConfigurationError, check_config

    try:
        check_config(settings)
    except ConfigurationError as exc:
        logger.error("config.invalid", error_message=str(exc))
        raise
    logger.info(
        "server.start",
        transport=settings.transport,
        adapter=settings.adapter,
        read_only=settings.read_only,
    )
    if settings.transport == "streamable-http":
        from .http_app import main as http_main

        http_main()
        return
    from .otel import setup_otel

    setup_otel()
    mcp.run(transport=settings.transport)


if __name__ == "__main__":
    main()
