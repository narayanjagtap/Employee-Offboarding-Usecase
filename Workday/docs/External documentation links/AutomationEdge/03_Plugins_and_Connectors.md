# AutomationEdge Plugins, Connectors & Sitemap Audit

- **Namespace**: `SRC-AE-*` (External AutomationEdge Reference Library)
- **Purpose**: Proof of `NOT_FOUND_AFTER_RESEARCH` for a dedicated public Workday connector, plus XML/JSON/Scripting plugin bytecode inspection.
- **Master Catalog**: [`AUTOMATIONEDGE_SOURCE_CATALOG.json`](./AUTOMATIONEDGE_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-AE-003 — Installed Plugin JAR Bytecode Inspection & AE R4.0 Standard Plugin Reference PDF
- **Source ID**: `SRC-AE-003`
- **Title**: Installed Plugin JAR Bytecode Inspection & AE R4.0 Standard Plugin Reference PDF
- **Publisher**: AutomationEdge Technologies, Inc. (Local JARs & Manual Archive)
- **Exact URL**: local://D:/Applications/Agent/ae-agent/psplugins & D:/Applications/Resources/Copilot PDF Extaction/texts/AE_R4.0_Standard_Plugin_Reference_Guide (2).txt
- **Product / Service Area**: Plugins & Bytecode Runtime Mechanics
- **Version**: ARC 6.5-R4.7 & 6.6-R4.8; Web-Services 4.4-R4.7; XML 6.1-R4.7; AE-Core 3.2-R4.7; OOTB 13.3-R4.7; Utility 7.6-R4.7
- **Access Status**: Environment Observed + Local Official R4.0 Reference Manual
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_ENVIRONMENT_OBSERVED`
- **Verified Content / Sections**: ARCRestUtil.class (javap bytecode), WebServiceMeta.class, HTTPPOSTMeta.class, FetchCredentialMeta.class, AE R4.0 PDF lines 10470-10580 (Web Services Lookup complex XML warning)
- **Related Workday OQs & KB**: `WD-OQ-001`, `WD-OQ-007`, `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Proves ARCRestUtil uses Basic header or form params for OAUTH2 (cannot emit Workday's 'Authorization: ID <base64>' natively) and URL_ENCODE body radio is commented out in 6.5-R4.7; Web Services Lookup fails on complex XML/multiple arrays and uses Basic auth only.

### SRC-AE-004 — AutomationEdge Documentation Portal & Complete Sitemap Catalog
- **Source ID**: `SRC-AE-004`
- **Title**: AutomationEdge Documentation Portal & Complete Sitemap Catalog
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/sitemap.xml
- **Product / Service Area**: AutomationEdge Official Docs Portal
- **Version**: AEUG 8.5 (87 URLs), SAG 8.5 (18 URLs), PSUG 8.5 (17 URLs), Standard Plugins 4.7 (274) & 4.8 (275), Advanced Plugins 4.7 (536) & 4.8 (541)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Complete URL enumeration of standard/advanced plugins and 8.5 platform guides
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Exhaustive substring check across all 1,748 indexed 8.5 / 4.7 / 4.8 public URLs confirms ZERO 'workday' documentation URLs exist. (Note: ais/ais-main/sitemap.xml returned HTTP 403).

### SRC-AE-023 — AE Standard Plugin Guide 4.7 — XML & JSON Parsing/Serialization Steps
- **Source ID**: `SRC-AE-023`
- **Title**: AE Standard Plugin Guide 4.7 — XML & JSON Parsing/Serialization Steps
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4.7/Input/GetDataFromXML
- **Product / Service Area**: XML and JSON Stream Steps
- **Version**: 4.7 (GetDataFromXML in XML 6.1-R4.7; JSONInput & JSONOutput in OOTB-Plugin 13.3-R4.7)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: GetDataFromXML XPath extraction; JSONInput JSONPath/row parsing; JSONOutput JSON construction (companion URLs: .../4.7/Input/JSONInput, .../4.7/Output/JSONOutput)
- **Related Workday OQs & KB**: `WD-OQ-001`, `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: JSONInput & JSONOutput ARE synced on both Agents via OOTB-Plugin 13.3-R4.7; GetDataFromXML (XML 6.1-R4.7) is installed in PS-EDGEAI and PS-NARAYAN but NOT synced to Agents.

### SRC-AE-024 — AE Standard Plugin Guide 4.7 — Scripting Steps (Python & PowerShell)
- **Source ID**: `SRC-AE-024`
- **Title**: AE Standard Plugin Guide 4.7 — Scripting Steps (Python & PowerShell)
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4.7/Scripting/ExecutePythonScript
- **Product / Service Area**: Custom Scripting Extensions
- **Version**: 4.7 (Python-Script 6.2-R4.7, Powershell-Script 6.1-R4.7; companion URL: .../4.7/Scripting/ExecutePowershellScript)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Python pandas DataFrame ingestion/output; PowerShell Windows execution & Strict Error checks
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Both steps exist in PS-EDGEAI & PS-NARAYAN but are NOT synced on Agent-Default or T4 Agent.
