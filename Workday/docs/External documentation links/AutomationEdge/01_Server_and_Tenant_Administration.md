# AutomationEdge Server & Tenant Administration

- **Namespace**: `SRC-AE-*` (External AutomationEdge Reference Library)
- **Purpose**: Plugin assignment, tenant vs agent properties, and AE Server overview (`8.5` / `8.4`).
- **Master Catalog**: [`AUTOMATIONEDGE_SOURCE_CATALOG.json`](./AUTOMATIONEDGE_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-AE-005 — AE User Guide 8.5 — AutomationEdge Server Overview
- **Source ID**: `SRC-AE-005`
- **Title**: AE User Guide 8.5 — AutomationEdge Server Overview
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/aeug/8.5/aeserver
- **Product / Service Area**: AutomationEdge Server
- **Version**: 8.5
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Server role, browser portal, tenant & agent coordination
- **Related Workday OQs & KB**: `WD-OQ-011`, `WD-OQ-017` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Confirms centralized AE Server architecture coordinating tenants, workflows, requests, credentials, and distributed Agents.

### SRC-AE-006 — AE User Guide 8.5 — Work with Plugins
- **Source ID**: `SRC-AE-006`
- **Title**: AE User Guide 8.5 — Work with Plugins
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/aeug/8.5/plugins/
- **Product / Service Area**: Plugin Administration (Tenant/Agent Properties)
- **Version**: 8.5
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: View plugins, Plugin Utilization, Tenant-level vs Agent-level plugin properties, PS time-skew sync warning
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Documents that Tenant-level properties propagate to all Agents on the tenant while Agent-level properties override per Agent; also notes PS/Server clock skew blocks plugin sync.

### SRC-AE-007 — AE System Administrator Guide 8.5 — Work With Plugins
- **Source ID**: `SRC-AE-007`
- **Title**: AE System Administrator Guide 8.5 — Work With Plugins
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/sag/8.5/plugins/plugins
- **Product / Service Area**: System Admin Plugin Lifecycle
- **Version**: 8.5
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Upload plugin zip/jar, Framework version compatibility, Assign plugins to tenants, Enable workflows
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Confirms System Admin uploads plugins to AE Server, assigns them to tenants, and Process Studio/Agents download only server-assigned compatible plugin versions (Framework 4).

### SRC-AE-008 — AE System Administrator Guide 8.4 — Work With Plugins
- **Source ID**: `SRC-AE-008`
- **Title**: AE System Administrator Guide 8.4 — Work With Plugins
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/sag/8.4/plugins/plugins
- **Product / Service Area**: System Admin Plugin Lifecycle (8.4)
- **Version**: 8.4
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Plugin upload, assignment and tenant parity across 8.4
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Supports backward compatibility assessment for the local PS 8.4.0 instance.
