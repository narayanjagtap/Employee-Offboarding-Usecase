# Authentication, Credentials & Key Management

- **Namespace**: `SRC-AE-*` (External AutomationEdge Reference Library)
- **Purpose**: `FetchAECredentialDetails`, Key Management v2.0, secret encryption, and OAuth/WS-Security compatibility.
- **Master Catalog**: [`AUTOMATIONEDGE_SOURCE_CATALOG.json`](./AUTOMATIONEDGE_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-AE-025 — AE Standard Plugin Guide 4.7 — Core Control Flow, Credentials, Looping, HITL & Workflow Result
- **Source ID**: `SRC-AE-025`
- **Title**: AE Standard Plugin Guide 4.7 — Core Control Flow, Credentials, Looping, HITL & Workflow Result
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4.7/AutomationEdge_Core/FetchAECredentialDetails
- **Product / Service Area**: AE-Core, OOTB-Plugin & Human-in-Loop
- **Version**: 4.7 (FetchAECredentialDetails, AutomationEdgeCoreTryCatch, StartLoop, ManualIntervention, SetWorkflowResult)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: FetchAECredentialDetails (AE 8.5+, Credential/Pool, Secret masking); Try/Catch paired validation & Loop nesting; StartLoop; ManualIntervention (Human-in-Loop only in PS-EDGEAI); SetWorkflowResult (encrypted Secret plaintext=N flag, 128-char output param cap)
- **Related Workday OQs & KB**: `WD-OQ-007`, `WD-OQ-011`, `WD-OQ-014` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Companion URLs verified HTTP 200: .../AutomationEdgeCoreTryCatch/AutomationEdgeCoreTryCatch, .../AutomationEdgeCoreLooping/StartLoop, .../AutomationEdge_Core/ManualIntervention, .../AutomationEdge_Core/SetWorkflowResult.

### SRC-AE-026 — AE System Administrator Guide 8.5 — Work With Key Management
- **Source ID**: `SRC-AE-026`
- **Title**: AE System Administrator Guide 8.5 — Work With Key Management
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/sag/8.5/key-management/keyManagement
- **Product / Service Area**: Credential Encryption & Vault Rotation
- **Version**: 8.5 (Key Management v2.0)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Encrypted tenant credential storage, automatic 30-day & manual key rotation, v2.0 irreversible upgrade
- **Related Workday OQs & KB**: `WD-OQ-007` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Establishes how AE Server stores credentials fetched by FetchAECredentialDetails.
