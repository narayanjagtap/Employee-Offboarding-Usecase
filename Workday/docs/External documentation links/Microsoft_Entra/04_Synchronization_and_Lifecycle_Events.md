# Synchronization Jobs, WID Anchors & Lifecycle Events

- **Namespace**: `SRC-MSFT-*` (External Microsoft Entra Reference Library)
- **Purpose**: Workday WID SourceAnchor requirement, Microsoft Graph synchronizationJob schedules, and future hire/conversion timing.
- **Master Catalog**: [`MICROSOFT_ENTRA_SOURCE_CATALOG.json`](./MICROSOFT_ENTRA_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-MSFT-004 — Provisioning object connection identifiers in Microsoft Entra ID (Preview)
- **Source ID**: `SRC-MSFT-004`
- **Title**: Provisioning object connection identifiers in Microsoft Entra ID (Preview)
- **Publisher**: Microsoft Learn
- **Exact URL**: https://learn.microsoft.com/en-us/entra/identity/app-provisioning/object-connection-identifiers
- **Product / Service Area**: Entra Provisioning Identifiers & Anchors
- **Version**: Last updated 2026-10-23
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Source vs Target anchor table: Workday uses exact WID (NOT Worker_ID or Employee_ID) mapped to Entra user objectId GUID or Base64 AD objectGUID
- **Related Workday OQs & KB**: `WD-OQ-003`, `WD-OQ-008` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Crucial anchor rule: Workday WID is the authoritative matching key for Entra provisioning connections.

### SRC-MSFT-005 — Synchronization API overview (Microsoft Graph v1.0)
- **Source ID**: `SRC-MSFT-005`
- **Title**: Synchronization API overview (Microsoft Graph v1.0)
- **Publisher**: Microsoft Learn
- **Exact URL**: https://learn.microsoft.com/en-us/graph/api/resources/synchronization-overview?view=graph-rest-1.0
- **Product / Service Area**: Microsoft Graph Synchronization Resource
- **Version**: Microsoft Graph v1.0 (Last updated 2024-05-20)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: servicePrincipals/{id}/synchronization/jobs, synchronizationJob schedule object (e.g., interval PT20M, state Active), synchronizationSchema
- **Related Workday OQs & KB**: `WD-OQ-003`, `WD-OQ-005` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Proves Entra provisioning runs on periodic asynchronous schedules (`synchronizationJob`) rather than immediate guaranteed T0 second-level revocation.
