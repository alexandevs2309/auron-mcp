"""AURON Beauty reference provider catalog (M0 draft, metadata only).

This module declares AURON Beauty as the first-party/reference provider.
It does NOT execute HTTP calls and is NOT wired into the runtime server.
Runtime behavior remains in the existing auron_* tools/adapters.
"""

from __future__ import annotations

from .contracts import Capability

AURON_BEAUTY_PROVIDER_ID = "auron-beauty"
AURON_BEAUTY_DOMAIN = "beauty"


def auron_beauty_capabilities() -> list[Capability]:
    """Declarative capability catalog for the current AURON Beauty tool surface."""
    return [
        Capability("beauty.sales.summary.read", "beauty", "read", "Read today's sales summary."),
        Capability("beauty.appointments.today.read", "beauty", "read", "Read today's appointments."),
        Capability("beauty.clients.search.read", "beauty", "read", "Search clients."),
        Capability("beauty.inventory.alerts.read", "beauty", "read", "Read low-stock alerts."),
        Capability("beauty.employees.performance.read", "beauty", "read", "Read employee performance."),
        Capability("beauty.system.health.read", "beauty", "read", "Read system health."),
        Capability("beauty.services.list.read", "beauty", "read", "List services."),
        Capability("beauty.employees.list.read", "beauty", "read", "List employees."),
        Capability("beauty.branches.list.read", "beauty", "read", "List branches."),
        Capability("beauty.products.list.read", "beauty", "read", "List products."),
        Capability("beauty.dashboard.stats.read", "beauty", "read", "Read dashboard stats."),
        Capability("beauty.daily_review.read", "beauty", "read", "Read daily business review."),
        Capability("beauty.inventory.review.read", "beauty", "read", "Read inventory review."),
        Capability("beauty.revenue.analysis.read", "beauty", "read", "Read revenue analysis."),
        Capability("beauty.employees.performance_review.read", "beauty", "read", "Read employee performance review."),
        Capability("beauty.appointments.create.preview", "beauty", "read", "Preview appointment creation."),
        Capability("beauty.appointments.create.write", "beauty", "write", "Create appointment (controlled)."),
        Capability("beauty.appointments.cancel.preview", "beauty", "read", "Preview appointment cancellation."),
        Capability("beauty.appointments.cancel.write", "beauty", "write", "Cancel appointment (controlled)."),
        Capability("beauty.appointments.update.preview", "beauty", "read", "Preview appointment update."),
        Capability("beauty.appointments.update.write", "beauty", "write", "Update appointment (controlled)."),
        Capability("beauty.appointments.reschedule.preview", "beauty", "read", "Preview appointment reschedule."),
        Capability("beauty.appointments.reschedule.write", "beauty", "write", "Reschedule appointment (controlled)."),
        Capability("beauty.fiscal.ncf_sequences.read", "beauty", "read", "Read NCF sequences."),
        Capability("beauty.fiscal.summary.read", "beauty", "read", "Read fiscal summary."),
        Capability("beauty.fiscal.sale_detail.read", "beauty", "read", "Read sale fiscal detail."),
        Capability("beauty.sales.void.preview", "beauty", "read", "Preview sale void."),
        Capability("beauty.sales.void.write", "beauty", "write", "Void sale (controlled)."),
        Capability("beauty.platform.capabilities.read", "beauty", "read", "List supported capabilities for the active provider."),
    ]
