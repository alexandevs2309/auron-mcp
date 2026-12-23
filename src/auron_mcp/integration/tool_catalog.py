"""Declarative mapping between runtime MCP tools and capability IDs (M0).

This keeps runtime behavior unchanged while making capabilities explicit.
Server registration is still static today; this catalog is the source map for
future capability-driven registration.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ToolCapabilityMapping:
    tool_name: str
    capability_id: str
    required_permissions: tuple[str, ...] = ()
    write: bool = False


# Canonical mapping for the current AURON Beauty reference integration.
AURON_TOOL_CAPABILITY_CATALOG: tuple[ToolCapabilityMapping, ...] = (
    ToolCapabilityMapping("auron_sales_summary", "beauty.sales.summary.read", ("pos_api.view_sale",)),
    ToolCapabilityMapping("auron_appointments_today", "beauty.appointments.today.read", ("appointments_api.view_appointment",)),
    ToolCapabilityMapping("auron_clients_search", "beauty.clients.search.read", ("clients_api.view_client",)),
    ToolCapabilityMapping("auron_inventory_alerts", "beauty.inventory.alerts.read", ("inventory_api.view_product",)),
    ToolCapabilityMapping("auron_employee_performance", "beauty.employees.performance.read", ("reports_api.view_employee_reports",)),
    ToolCapabilityMapping("auron_system_health", "beauty.system.health.read", ("system:read",)),
    ToolCapabilityMapping("auron_services_list", "beauty.services.list.read", ("services_api.view_service",)),
    ToolCapabilityMapping("auron_employees_list", "beauty.employees.list.read", ("employees_api.view_employee",)),
    ToolCapabilityMapping("auron_branches_list", "beauty.branches.list.read", ("settings_api.view_branch",)),
    ToolCapabilityMapping("auron_products_list", "beauty.products.list.read", ("inventory_api.view_product",)),
    ToolCapabilityMapping("auron_dashboard_stats", "beauty.dashboard.stats.read", ("system:read",)),
    ToolCapabilityMapping("auron_daily_review", "beauty.daily_review.read", ("pos_api.view_sale", "appointments_api.view_appointment", "inventory_api.view_product", "reports_api.view_employee_reports")),
    ToolCapabilityMapping("auron_inventory_review", "beauty.inventory.review.read", ("inventory_api.view_product",)),
    ToolCapabilityMapping("auron_revenue_analysis", "beauty.revenue.analysis.read", ("pos_api.view_sale",)),
    ToolCapabilityMapping("auron_employee_performance_review", "beauty.employees.performance_review.read", ("reports_api.view_employee_reports", "employees_api.view_employee")),
    ToolCapabilityMapping("auron_preview_create_appointment", "beauty.appointments.create.preview", ("appointments_api.add_appointment",)),
    ToolCapabilityMapping("auron_create_appointment", "beauty.appointments.create.write", ("appointments_api.add_appointment",), write=True),
    ToolCapabilityMapping("auron_preview_cancel_appointment", "beauty.appointments.cancel.preview", ("appointments_api.cancel_appointment",)),
    ToolCapabilityMapping("auron_cancel_appointment", "beauty.appointments.cancel.write", ("appointments_api.cancel_appointment",), write=True),
    ToolCapabilityMapping("auron_preview_update_appointment", "beauty.appointments.update.preview", ("appointments_api.change_appointment",)),
    ToolCapabilityMapping("auron_update_appointment", "beauty.appointments.update.write", ("appointments_api.change_appointment",), write=True),
    ToolCapabilityMapping("auron_preview_reschedule_appointment", "beauty.appointments.reschedule.preview", ("appointments_api.change_appointment",)),
    ToolCapabilityMapping("auron_reschedule_appointment", "beauty.appointments.reschedule.write", ("appointments_api.change_appointment",), write=True),
    ToolCapabilityMapping("auron_ncf_sequences", "beauty.fiscal.ncf_sequences.read", ("pos_api.view_ncfsequence",)),
    ToolCapabilityMapping("auron_fiscal_summary", "beauty.fiscal.summary.read", ("pos_api.view_ncfsequence",)),
    ToolCapabilityMapping("auron_sale_fiscal_detail", "beauty.fiscal.sale_detail.read", ("pos_api.view_sale",)),
    ToolCapabilityMapping("auron_preview_void_sale", "beauty.sales.void.preview", ("pos_api.change_sale",)),
    ToolCapabilityMapping("auron_void_sale", "beauty.sales.void.write", ("pos_api.change_sale",), write=True),
    ToolCapabilityMapping("auron_capabilities", "beauty.platform.capabilities.read", ("system:read",)),
)


def catalog_by_tool_name() -> dict[str, ToolCapabilityMapping]:
    return {m.tool_name: m for m in AURON_TOOL_CAPABILITY_CATALOG}
