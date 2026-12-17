# Entra ID & On-Premises Active Directory Boundaries

- **Namespace**: `SRC-MSFT-*` (External Microsoft Entra Reference Library)
- **Purpose**: Workday-to-AD vs Workday-to-cloud-only Entra topologies, AD Provisioning Agent, and Entra Connect boundaries.
- **Master Catalog**: [`MICROSOFT_ENTRA_SOURCE_CATALOG.json`](./MICROSOFT_ENTRA_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-MSFT-002 — Tutorial: Configure Workday for automatic user provisioning with Microsoft Entra ID (Workday to AD)
- **Source ID**: `SRC-MSFT-002`
- **Title**: Tutorial: Configure Workday for automatic user provisioning with Microsoft Entra ID (Workday to AD)
- **Publisher**: Microsoft Learn
- **Exact URL**: https://learn.microsoft.com/en-us/entra/identity/saas-apps/workday-inbound-tutorial
- **Product / Service Area**: Workday to On-Premises Active Directory User Provisioning
- **Version**: Current Microsoft Learn (WWS v21.1 default / v30.0+ custom XPath)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Workday to AD Provisioning Gallery app, on-premises Provisioning Agent requirement, ISU username@tenant, accountDisabled attribute mapping, Workday Studio XPath extraction
- **Related Workday OQs & KB**: `WD-OQ-003`, `WD-OQ-008` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Shows AD forest/OU joiner-mover-leaver flow via on-prem agent + Entra Connect sync.

### SRC-MSFT-003 — Plan deployment: Provision users from Workday to Active Directory
- **Source ID**: `SRC-MSFT-003`
- **Title**: Plan deployment: Provision users from Workday to Active Directory
- **Publisher**: Microsoft Learn (Entra ID Governance)
- **Exact URL**: https://learn.microsoft.com/en-us/entra/id-governance/scenarios/provision-workday-to-active-directory
- **Product / Service Area**: Entra ID Governance — Workday to AD Scenario
- **Version**: Current Microsoft Learn
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Enterprise deployment planning, OU scoping, multi-forest/domain HR-driven provisioning
- **Related Workday OQs & KB**: `WD-OQ-003` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Enterprise governance checklist separating Workday HR authority from AD/Entra identity execution.
