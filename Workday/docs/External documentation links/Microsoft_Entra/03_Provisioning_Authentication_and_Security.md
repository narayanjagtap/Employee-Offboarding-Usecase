# Provisioning Authentication, Security & Workday Writeback

- **Namespace**: `SRC-MSFT-*` (External Microsoft Entra Reference Library)
- **Purpose**: Constrained ISSGs, authentication policies, API-driven provisioning, Lifecycle Workflows, and Change_Work_Contact_Information v30.0 writeback.
- **Master Catalog**: [`MICROSOFT_ENTRA_SOURCE_CATALOG.json`](./MICROSOFT_ENTRA_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-MSFT-007 — What is HR-driven provisioning with Microsoft Entra ID?
- **Source ID**: `SRC-MSFT-007`
- **Title**: What is HR-driven provisioning with Microsoft Entra ID?
- **Publisher**: Microsoft Learn
- **Exact URL**: https://learn.microsoft.com/en-us/entra/identity/app-provisioning/what-is-hr-driven-provisioning
- **Product / Service Area**: HR-Driven Provisioning & Entra Lifecycle Workflows
- **Version**: Current Microsoft Learn
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Cloud HR (Workday/SuccessFactors) vs API-driven inbound provisioning, Entra ID Governance Lifecycle Workflows (Joiner-Mover-Leaver extension), audit logging
- **Related Workday OQs & KB**: `WD-OQ-003` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Documents API-driven inbound provisioning and Lifecycle Workflows as distinct complementary mechanisms alongside gallery Workday connectors.

### SRC-MSFT-008 — Tutorial: Configure Workday writeback in Microsoft Entra ID
- **Source ID**: `SRC-MSFT-008`
- **Title**: Tutorial: Configure Workday writeback in Microsoft Entra ID
- **Publisher**: Microsoft Learn
- **Exact URL**: https://learn.microsoft.com/en-us/entra/identity/saas-apps/workday-writeback-tutorial
- **Product / Service Area**: Workday Attribute Writeback
- **Version**: WWS v30.0 (Change_Work_Contact_Information)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Writeback of work email, username, work/mobile phone via SOAP Change_Work_Contact_Information (v30.0), Maintain Reference IDs Type_ID alignment, pre-hire timing
- **Related Workday OQs & KB**: `WD-OQ-003` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Demonstrates IT-to-Workday writeback scope (contact/username only — never account disablement or termination).
