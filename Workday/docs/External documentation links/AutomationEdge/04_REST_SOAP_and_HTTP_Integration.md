# REST, SOAP & HTTP Integration Steps

- **Namespace**: `SRC-AE-*` (External AutomationEdge Reference Library)
- **Purpose**: Detailed step capabilities (`Advanced REST Client` 4.7/4.8, `Web Services Lookup`, `HTTP Post`, `HTTP Client`, `REST Client`).
- **Master Catalog**: [`AUTOMATIONEDGE_SOURCE_CATALOG.json`](./AUTOMATIONEDGE_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-AE-016 — AE Standard Plugin Guide 4.7 — Advanced REST Client Step
- **Source ID**: `SRC-AE-016`
- **Title**: AE Standard Plugin Guide 4.7 — Advanced REST Client Step
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4.7/Utility/AdvancedRESTClient
- **Product / Service Area**: HTTP / REST / Raw XML Client Step
- **Version**: 4.7 (matches installed Advanced-REST-Client 6.5-R4.7)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: HTTP methods (incl. PATCH), Retry (0-10 retries, 100-300000 ms, status code list), PKCS#12 keystore/truststore, Ignore SSL, Proxy + No-Proxy hosts, Raw XML/JSON body (?{field}, ${var}), Output fields (ArcRespStatus/Headers/Body)
- **Related Workday OQs & KB**: `WD-OQ-001`, `WD-OQ-007`, `WD-OQ-011`, `WD-OQ-014` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Primary verified HTTP transport plugin synced onto both local Agents. Supports custom headers and raw XML bodies (needed for SOAP envelopes).

### SRC-AE-017 — AE Standard Plugin Guide 4.8 — Advanced REST Client Process Entry
- **Source ID**: `SRC-AE-017`
- **Title**: AE Standard Plugin Guide 4.8 — Advanced REST Client Process Entry
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4.8/Process%20Entries/Utility%20Entries/advanced-rest-client-entries
- **Product / Service Area**: HTTP / REST Process Entry & OAuth 2.0
- **Version**: 4.8 (Advanced-REST-Client 6.6-R4.8 in PS-NARAYAN_JAGTAP)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: HTTP Authorization (No Auth, Basic, Bearer, OAuth 2.0 Client Credentials/Password Credentials, NTLM), AE Server REST API checkbox (PS 8.5.1+), HTTP Response code PS variables
- **Related Workday OQs & KB**: `WD-OQ-007`, `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Documents exact OAuth 2.0 grant options (Client Credentials & Password only; no Refresh Token / Auth Code UI) and clarifies Client Credentials send Basic Auth or form body — not Workday 'ID <base64>'.

### SRC-AE-018 — AE Standard Plugin Guide 4.7 — Web Services Lookup Step
- **Source ID**: `SRC-AE-018`
- **Title**: AE Standard Plugin Guide 4.7 — Web Services Lookup Step
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4.7/Lookup/WebServicesLookup
- **Product / Service Area**: Legacy SOAP WSDL Step
- **Version**: 4.7 (matches installed Web-Services 4.4-R4.7 in PS-EDGEAI only)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: WSDL URL parsing, HTTP authentication (username/password only), complex XML limitation warning
- **Related Workday OQs & KB**: `WD-OQ-001`, `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Explicitly advises: 'For services with complex XML, consider using SOAP UI to generate the request XML and the HTTP Post step as an alternative approach.' Missing from both Agents and PS-NARAYAN.

### SRC-AE-019 — AE Standard Plugin Guide 4.7 — HTTP Post Step
- **Source ID**: `SRC-AE-019`
- **Title**: AE Standard Plugin Guide 4.7 — HTTP Post Step
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4.7/Lookup/HTTPPost
- **Product / Service Area**: HTTP POST Transport Step (Web-Services Plugin)
- **Version**: 4.7 (inside Web-Services 4.4-R4.7 in PS-EDGEAI only)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Request entity field, HTTP login/password, Proxy, Connection/Socket timeout (10000 ms), Put in Header?
- **Related Workday OQs & KB**: `WD-OQ-001`, `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Note: Resides inside Web-Services 4.4-R4.7 plugin, which is NOT synced to Agent-Default or T4 Agent.

### SRC-AE-020 — AE Standard Plugin Guide 4.7 — HTTP Client Step
- **Source ID**: `SRC-AE-020`
- **Title**: AE Standard Plugin Guide 4.7 — HTTP Client Step
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4.7/Lookup/HTTPClient
- **Product / Service Area**: HTTP GET Transport Step (Web-Services Plugin)
- **Version**: 4.7 (inside Web-Services 4.4-R4.7 in PS-EDGEAI only)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: HTTP GET only, Connection/Socket timeout, HTTP Basic Login/Password, Custom HTTP Headers
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: GET-only helper; superseded on synced Agents by Advanced REST Client.

### SRC-AE-021 — AE Standard Plugin Guide 4.7 — REST Client Step
- **Source ID**: `SRC-AE-021`
- **Title**: AE Standard Plugin Guide 4.7 — REST Client Step
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4.7/Lookup/RESTClient
- **Product / Service Area**: Legacy REST Client Step (Web-Services Plugin)
- **Version**: 4.7 (inside Web-Services 4.4-R4.7 in PS-EDGEAI only)
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: General (GET/PUT/DELETE/POST/HEAD/OPTIONS; note no PATCH), HTTP Basic Auth + Preemptive, Truststore, Headers tab
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Lacks PATCH, retries, PKCS#12 mutual TLS keystore, and Agent sync; Advanced REST Client should be used instead.

### SRC-AE-022 — AE Standard Plugin Guide 4 — REST Client (Overview Reference)
- **Source ID**: `SRC-AE-022`
- **Title**: AE Standard Plugin Guide 4 — REST Client (Overview Reference)
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/plugins/standard/4/Lookup/RESTClient
- **Product / Service Area**: Standard 4 REST Client Reference
- **Version**: 4.x
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Initial reference entry point baseline for REST Client
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Retained from Phase 2 prompt research entry points alongside version-matched 4.7 guide.
