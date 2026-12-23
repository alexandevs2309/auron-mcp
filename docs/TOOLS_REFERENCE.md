# Tools Reference (main)

Source of truth: `src/auron_mcp/server.py` and `src/auron_mcp/tools/__init__.py` on `main`.

Total MCP tools registered on `main`: **26**.

> Note: PR #1 / staging reports 28 tools. This reference documents `main` only.

## Read tools (21)

| Tool | Description | Permission(s) | Notes |
|---|---|---|---|
| `auron_sales_summary` | Today's sales summary for tenant. | `pos_api.view_sale` | Read-only. |
| `auron_appointments_today` | Today's appointments. | `appointments_api.view_appointment` | Read-only. |
| `auron_clients_search` | Search clients by query/limit. | `clients_api.view_client` | Limit clamped to 1..100. |
| `auron_inventory_alerts` | Low-stock inventory alerts. | `inventory_api.view_product` | Read-only. |
| `auron_employee_performance` | Employee performance (optional employee_id). | `reports_api.view_employee_reports` | Read-only. |
| `auron_system_health` | AURON API/MCP health. | `system:read` | Read-only. |
| `auron_services_list` | List services. | `services_api.view_service` | Read-only. |
| `auron_employees_list` | List employees. | `employees_api.view_employee` | Read-only. |
| `auron_branches_list` | List branches. | `settings_api.view_branch` | Read-only. |
| `auron_products_list` | List products. | `inventory_api.view_product` | Read-only. |
| `auron_dashboard_stats` | Dashboard stats. | `system:read` | Read-only. |
| `auron_daily_review` | Composite: sales + appointments + inventory alerts + employee performance. | requires all underlying read perms | Read-only. |
| `auron_inventory_review` | Composite: products + low-stock alerts. | `inventory_api.view_product` | Read-only. |
| `auron_revenue_analysis` | Composite: dashboard stats + sales summary. | `pos_api.view_sale` | Read-only. |
| `auron_employee_performance_review` | Composite: employee roster + performance. | `reports_api.view_employee_reports`, `employees_api.view_employee` | Read-only. |
| `auron_preview_create_appointment` | Phase 1 create preview + confirmation token. | `appointments_api.add_appointment` | No data written. |
| `auron_preview_cancel_appointment` | Phase 1 cancel preview + confirmation token. | `appointments_api.cancel_appointment` | No data written. |
| `auron_ncf_sequences` | NCF sequences for tenant. | `pos_api.view_ncfsequence` | Fiscal read. |
| `auron_fiscal_summary` | Today's fiscal summary. | `pos_api.view_ncfsequence` | Fiscal read. |
| `auron_sale_fiscal_detail` | Fiscal detail for a sale. | `pos_api.view_sale` | Fiscal read. |
| `auron_capabilities` | List supported capabilities for the active provider (discovery). | `system:read` | Read-only. |
| `auron_preview_void_sale` | Phase 1 void sale preview + confirmation token. | `pos_api.change_sale` | No data written. |

## Controlled write tools (5)

| Tool | Description | Permission | Confirmation | Idempotency | Notes |
|---|---|---|---|---|---|
| `auron_create_appointment` | Create appointment (phase 2). | `appointments_api.add_appointment` | Required | Required | Fails if read-only mode enabled. |
| `auron_cancel_appointment` | Cancel appointment (phase 2). | `appointments_api.cancel_appointment` | Required | Required | Keeps record (status cancelled). |
| `auron_update_appointment` | Update low-impact appointment fields. | `appointments_api.change_appointment` | Not required | Required | Low-impact fields (adapter/backend defined). |
| `auron_reschedule_appointment` | Reschedule appointment. | `appointments_api.change_appointment` | Not required | Required | Uses backend reschedule endpoint. |
| `auron_void_sale` | Void sale (phase 2). | `pos_api.change_sale` | Required | Required | Destructive; NCF remains consumed per DGII rules. |

## MCP resource

| URI | Description |
|---|---|
| `auron://context/current` | Returns current authenticated scope (`tenant_id`, `tenant_subdomain`, `user_id`, `role`, `read_only`). |

## MCP prompt

| Name | Description |
|---|---|
| `daily_business_review` | Prompt for a concise daily review using AURON tools. |

## Security/behavior notes

- Identity/tenant come from backend session, never from model arguments.
- Backend authorization is final authority.
- `main` has known P0 issues around write-state scoping/order (see `reports/SECURITY_FINDINGS.md`); PR #1 addresses them in staging.
- No tool claims DGII e-CF submission/certification.
