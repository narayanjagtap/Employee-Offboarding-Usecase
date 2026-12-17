# Workday to Microsoft Entra HR-Driven Provisioning

- **Namespace**: `SRC-MSFT-*` (External Microsoft Entra Reference Library)
- **Purpose**: Inbound Get_Workers SOAP connector mechanics, Transaction Log incremental watermarks, and known connector limitations.
- **Master Catalog**: [`MICROSOFT_ENTRA_SOURCE_CATALOG.json`](./MICROSOFT_ENTRA_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-MSFT-001 — Microsoft Entra ID and Workday integration reference
- **Source ID**: `SRC-MSFT-001`
- **Title**: Microsoft Entra ID and Workday integration reference
- **Publisher**: Microsoft Learn
- **Exact URL**: https://learn.microsoft.com/en-us/entra/identity/app-provisioning/workday-integration-reference
- **Product / Service Area**: Microsoft Entra Cloud HR Provisioning (Workday)
- **Version**: WWS v21.1 default / v30.0+ supported
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Get_Workers SOAP queries, Transaction_Log_Criteria_Data incremental watermark, future-dated hires (Active 0->1), worker conversions (Provisioning Group), Known limitations (no calculated fields, no photos, no Last Day of Work advanced filter, APAC/ANZ termination sync delay)
- **Related Workday OQs & KB**: `WD-OQ-003`, `WD-OQ-005`, `WD-OQ-008` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Canonical Microsoft architecture reference proving Entra's native Workday integration polls Get_Workers SOAP + Transaction Log rather than subscribing to push events.

### SRC-MSFT-006 — Tutorial: Configure Workday for cloud-only user provisioning with Microsoft Entra ID
- **Source ID**: `SRC-MSFT-006`
- **Title**: Tutorial: Configure Workday for cloud-only user provisioning with Microsoft Entra ID
- **Publisher**: Microsoft Learn
- **Exact URL**: https://learn.microsoft.com/en-us/entra/identity/saas-apps/workday-inbound-cloud-only-tutorial
- **Product / Service Area**: Workday to Cloud-Only Microsoft Entra ID Provisioning
- **Version**: Current Microsoft Learn
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Direct cloud-only provisioning (Workday to Microsoft Entra User Provisioning app), WWS v21.1 vs v30.0+ XPaths, WorkerID matching, terminations & rehires
- **Related Workday OQs & KB**: `WD-OQ-003` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Closest native Microsoft equivalent when on-prem AD is absent (matches SupportFlo cloud simulator topology), yet still lacks SupportFlo approval checks, T0 revalidation gates, Activity 34 HR task reassignment, and immediate session/token revocation orchestration.
