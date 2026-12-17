# AutomationEdge External Documentation Reference Library (`SRC-AE-*`)

- **Updated**: 2026-12-14
- **Total Sources**: 28 (`SRC-AE-001` through `SRC-AE-028`)
- **Catalog**: [`AUTOMATIONEDGE_SOURCE_CATALOG.json`](./AUTOMATIONEDGE_SOURCE_CATALOG.json)
- **Strict Namespace Rule**: Keeps all AutomationEdge environment and official `docs.automationedge.com` evidence isolated in `SRC-AE-*`, separate from canonical Workday sources (`SRC-WD-*`) and Microsoft sources (`SRC-MSFT-*`).

## Source Breakdown by Classification

- **`OFFICIAL_ENVIRONMENT_OBSERVED` (`3`)**: `SRC-AE-001`–`003` (4 local Process Studio installs `8.5.0`/`8.4.0`, 2 Agent installs `8.5.0 Build 12`, JAR bytecode + `ARCRestUtil.class`, local R4.0 reference manual).
- **`OFFICIAL_PUBLIC_VERIFIED` (`24`)**: `SRC-AE-004`–`027` (`docs.automationedge.com` `8.5` Platform/SAG/PSUG + `4.7`/`4.8` Standard Plugin Guides — all verified `HTTP 200`).
- **`OFFICIAL_GATED` (`1`)**: `SRC-AE-028` (AE Server REST Engine `/aeengine/rest` OpenAPI schemas — server not installed locally; `support.automationedge.com` & `ais/ais-main/sitemap.xml` gated/403).

## Key Findings Index

1. [`01_Server_and_Tenant_Administration.md`](./01_Server_and_Tenant_Administration.md) — Server overview, plugin upload & tenant/agent properties (`SRC-AE-005`–`008`).
2. [`02_Process_Studio_and_Runtime_Agents.md`](./02_Process_Studio_and_Runtime_Agents.md) — Local PS vs Agent plugin sync skew (`105`/`101` vs `4`/`6` synced plugins) (`SRC-AE-001`, `002`, `009`, `012`–`014`).
3. [`03_Plugins_and_Connectors.md`](./03_Plugins_and_Connectors.md) — Sitemap & local search confirming no public Workday connector (`SRC-AE-003`, `004`, `023`, `024`).
4. [`04_REST_SOAP_and_HTTP_Integration.md`](./04_REST_SOAP_and_HTTP_Integration.md) — `Advanced REST Client` `6.5-R4.7`/`6.6-R4.8` vs `Web Services Lookup`/`HTTP Post` (`SRC-AE-016`–`022`).
5. [`05_Authentication_and_Credentials.md`](./05_Authentication_and_Credentials.md) — `FetchAECredentialDetails`, Key Management v2.0 & secret protection (`SRC-AE-025`, `026`).
6. [`06_Workflow_Execution_and_Error_Handling.md`](./06_Workflow_Execution_and_Error_Handling.md) — `Try/Catch`, `StartLoop`, `ManualIntervention`, `SetWorkflowResult`, publishing & logs (`SRC-AE-010`, `011`, `015`, `025`).
7. [`07_Generic_Integration_Service.md`](./07_Generic_Integration_Service.md) — Tomcat Integration Service & gated AE Engine REST gap (`SRC-AE-027`, `028`).
