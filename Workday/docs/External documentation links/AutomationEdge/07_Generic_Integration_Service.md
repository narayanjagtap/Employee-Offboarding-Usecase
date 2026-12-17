# Generic Integration Service & Server Triggering

- **Namespace**: `SRC-AE-*` (External AutomationEdge Reference Library)
- **Purpose**: Tomcat Generic Integration Service (`8.5`/`8.2`), request polling/push, and gated AE Server REST API note (`GAP-01`).
- **Master Catalog**: [`AUTOMATIONEDGE_SOURCE_CATALOG.json`](./AUTOMATIONEDGE_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-AE-027 — AE System Administrator Guide 8.5 & 8.2 — Work With Integration / Generic Integration Service
- **Source ID**: `SRC-AE-027`
- **Title**: AE System Administrator Guide 8.5 & 8.2 — Work With Integration / Generic Integration Service
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/sag/8.5/integration/integration
- **Product / Service Area**: Generic Integration Service (Tomcat)
- **Version**: 8.5 & 8.2 (companion URL: https://docs.automationedge.com/platform/sag/8.2/integration)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Tomcat Integration Service, Integration Type JARs, Poller vs Target Push into AE Server, status/response forwarding
- **Related Workday OQs & KB**: `WD-OQ-005`, `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Both SAG 8.5 and SAG 8.2 URLs verified HTTP 200; demonstrates how SupportFlo/ITSM triggers AE workflows via Integration Service or direct Server REST push.

### SRC-AE-028 — AutomationEdge Server REST Engine (/aeengine/rest) & Enterprise EPD Portal Packages
- **Source ID**: `SRC-AE-028`
- **Title**: AutomationEdge Server REST Engine (/aeengine/rest) & Enterprise EPD Portal Packages
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://support.automationedge.com/ (and https://docs.automationedge.com/ais/ais-main/sitemap.xml)
- **Product / Service Area**: AE Server REST APIs & Commercial EPD Connectors
- **Version**: Server 8.5 (Remote / Not Installed Locally)
- **Access Status**: Gated / HTTP 403 (`ais-main` sitemap returned 403; `support.automationedge.com` requires customer/partner login)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_GATED`
- **Verified Content / Sections**: AE Server authenticate/execute/status REST OpenAPI schemas (`GAP-01` from Entra evidence) & commercial EPD connector catalog beyond Standard/Advanced 4.7/4.8 docs
- **Related Workday OQs & KB**: `WD-OQ-005`, `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: AE Server is not installed locally (PS/Agents point to remote HTTPS servers) and EPD/AIS catalogs require login; tracked explicitly as a documented Phase 2 limitation (cannot rule out unindexed commercial Workday package behind EPD login without Admin confirmation).
