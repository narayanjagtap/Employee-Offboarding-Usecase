# Microsoft Entra ID Action Inventory & Offboarding Workflow Analysis (`Phase 3`)

> **Purpose**: Comprehensive, evidence-bound Microsoft Entra ID action inventory and dependency-aware execution workflow for **SupportFlo Enterprise Employee Offboarding**.  
> **Scope Guardrails**: Every action traces directly to [SupportFlo_Enterprise_Offboarding_Prototype_Design.md](./source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md) and is grounded in [MICROSOFT_ENTRA_ID_TECHNICAL_KNOWLEDGE_BASE.md](./Official%20documentation%20links/MICROSOFT_ENTRA_ID_TECHNICAL_KNOWLEDGE_BASE.md) and [ENTRA_AUTOMATIONEDGE_ENVIRONMENT_EVIDENCE.md](./ENTRA_AUTOMATIONEDGE_ENVIRONMENT_EVIDENCE.md). Per Phase 4.3 (`DEC-01`–`DEC-06`, [ENTRA_DECISION_REGISTER.md](./ENTRA_DECISION_REGISTER.md)), **SupportFlo canonical simulator APIs (`/v1/apps/{app}/...`) are the primary simulator interface**, while the Microsoft Graph specifications in Section 2 serve as the authoritative **original-platform behavior reference**. Counts remain preserved (`18` Confirmed P0 + `4` P0 Candidates + `1` Conditional Edge + `2` S4 Policy-Gated), and Entra, M365, Active Directory, and application-native ownership stay strictly separate (`DEC-04`). Contains **no** application code, **no** database schema, and **no** invented AutomationEdge native action names.

---

## 1. Action Classification & Scope Summary

| Classification Label | Meaning & Inclusion Criteria | Inventory Count |
| :--- | :--- | :---: |
| **`CONFIRMED P0 CORE`** | Explicitly required by SupportFlo Entra ID Profile (`L103`), Flagship Rahul Mehta (`L933`), State Transitions (`L876`), or Core Security/Verification Catalogue (`09, 10, 13, 19, 53, 54, 56, 64, 65, 79, 88–90`). | **18 actions** (`ENTRA-ACT-01..17`, `ENTRA-ACT-25`) |
| **`P0 CANDIDATE — PENDING CONFIRMATION`** | Supported by Microsoft Graph and adjacent SupportFlo activities (`11, 36, 57`) or cross-profile boundaries (`AD` groups `L102`, `M365` groups `L104`, SaaS `App profiles`), awaiting explicit scope ownership sign-off under Entra ID vs. sibling profiles. | **4 actions** (`ENTRA-ACT-19..22`) |
| **`CONDITIONAL EDGE CASE`** | Applicable only to hybrid-synced exception cutover (`onPremisesSyncBehavior` `beta` doc conflict). | **1 action** (`ENTRA-ACT-23`) |
| **`S4 POLICY-GATED`** | Destructive deletion or restore guarded by SupportFlo Tier `S4` (`L534`, `L1205` `allow_unapproved_data_deletion: false`) and Legal Hold (`43, 50`). | **2 actions** (`ENTRA-ACT-18`, `ENTRA-ACT-24`) |
| **`NOT APPLICABLE`** | Microsoft Entra / M365 / Purview / Intune capabilities explicitly excluded from Entra P0 scope (`Section 3`). | **5 documented boundaries** |

*(Total Action Entries Detailed: `25` operational actions across Categories A–F—specifically `18 CONFIRMED P0 CORE` [`ENTRA-ACT-01..17` + `ENTRA-ACT-25`], `4 P0 CANDIDATE — PENDING CONFIRMATION` [`ENTRA-ACT-19..22`], `1 CONDITIONAL EDGE CASE` [`ENTRA-ACT-23`], and `2 S4 POLICY-GATED` [`ENTRA-ACT-18`, `ENTRA-ACT-24`] — plus `5 NOT APPLICABLE` boundary records.)*

> **AutomationEdge Mapping Rule**: **No AutomationEdge native plugin (`Office365-11.5-R4.7`, `active-directory-10.1-R4.7`, `Azure-2.2-R4.7`) contains Entra sign-in blocking, `revokeSignInSessions`, PIM, `appRoleAssignment`, or MFA factor steps (`VERIFIED (ENV)`), and none of those three plugins are synced onto the installed Runtime Agents (`8.5.0`)**. Live AutomationEdge workflow testing is deferred until the integration stage (`DEC-05`); all workflow steps map as **proposed logical operations** using `Advanced REST Client` (`6.5-R4.7` / `6.6-R4.8`) against the **canonical simulator APIs** (`DEC-01`), remaining **`UNVERIFIED` live (`ENV-UNVERIFIED`)** until integration evidence is collected.

---

## 2. Entra ID Action Inventory (`Categories A – F`)

### Category A: Identity Discovery

#### `ENTRA-ACT-01` — Resolve Cloud User by Immutable ID or UPN
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-01` |
| **Action name** | Resolve Cloud User by Object ID or UPN |
| **Business purpose** | Bind the HR/Workday exit worker to the exact Microsoft Entra cloud user object and read baseline flags (`accountEnabled`, `userType`, `onPremisesSyncEnabled`, `signInSessionsValidFromDateTime`). |
| **SupportFlo activity** | Activity `09` (*Discover AD and Entra identities*), Profile `L103`, Flagship `L933` |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read) |
| **Original Microsoft API** | `GET /users/{id \| userPrincipalName}?$select=id,userPrincipalName,mail,otherMails,proxyAddresses,accountEnabled,userType,creationType,externalUserState,onPremisesSyncEnabled,onPremisesImmutableId,onPremisesSamAccountName,signInSessionsValidFromDateTime,refreshTokensValidFromDateTime,deletedDateTime` |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | `id` (UUID) or `userPrincipalName` (string; encode `#` as `%23` for `#EXT#`; wrap leading `$` UPN as `('/users(\'$x@y.com\')')`); optional `$select` field list |
| **Outputs** | `user` JSON object (`200 OK`) with requested baseline identity, hybrid sync, guest state, and session cutoff properties |
| **Authentication** | OAuth 2.0 Bearer Token (App-only Client Credentials or Delegated work/school) |
| **Permissions** | **App**: `User.Read.All` (least) -> `User.ReadWrite.All`, `Directory.Read.All`<br>**Delegated**: `User.ReadBasic.All` -> `User.Read.All` (`employeeLeaveDateTime` adds `User-LifeCycleInfo.Read.All`) |
| **Dependencies** | Authorised Workday exit validated (`Activity 02` / `06`) |
| **Execution sequence** | Step `2` (initial identity resolution prior to containment/discovery fan-out) |
| **State transition** | Read-only (`S0`): `Unknown Link -> Verified Identity Inventory (identity_link)` |
| **Side effects** | None (read-only) |
| **Error conditions** | `400 Bad Request` (unencoded `#EXT#`, leading `$` UPN, invalid `$select`), `403 Forbidden`, `404 Not Found` (absent/soft-deleted), `429`/`503` throttling |
| **Verification** | Self-read returns `id` matching target worker aliases; repeat if searching aliases via `ENTRA-ACT-02` |
| **AutomationEdge mechanism** | Proposed logical workflow operation via **`Advanced REST Client`** (`GET`, URL from variable/field, `JSON Input` to parse `ArcRespBody`) — *no native Office365 read-user step documented (`23` O365 steps checked); live AE execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `user-get`, `resources/user`, `external-id/user-properties`; SupportFlo `L103`, `L262` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` (live AE) |
| **Open questions** | Confirm correlation key precedence (`onPremisesImmutableId` vs `userPrincipalName` vs `mail`) during API Contract phase (`Activity 10`). |

---

#### `ENTRA-ACT-02` — Search Candidate Identities, Correlate Aliases & Classify Account Authority
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-02` |
| **Action name** | Search & Correlate Entra User Identities (`Member` vs `Guest`, Hybrid vs Cloud, Decoy Filter) |
| **Business purpose** | Discover secondary/admin cloud accounts, alternate UPN/`mail`/`proxyAddresses` aliases, decoy disambiguation (`EMP-10483`), and post-exit recreated accounts (`88–90`). |
| **SupportFlo activity** | Activities `09`, `10` (*Correlate aliases*), `88–90` (*Reconcile*), Flagship `L932–933`, `L963` |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read) |
| **Original Microsoft API** | `GET /users?$filter=...&$select=id,userPrincipalName,mail,otherMails,proxyAddresses,accountEnabled,userType,onPremisesSyncEnabled,employeeId&$count=true` (+ optional `@odata.nextLink` paging) |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | Filter expression (e.g., `mail eq '...'`, `otherMails/any(...)`, `endsWith(userPrincipalName,'...')`, `startswith(...)`), `$select` (no single-user-only fields like `aboutMe`), `$top` (max `999`), header `ConsistencyLevel: eventual` |
| **Outputs** | `value[]` array of matching `user` objects, `@odata.count`, optional `@odata.nextLink` pagination URL |
| **Authentication** | OAuth 2.0 Bearer Token (Client Credentials / Delegated; **Guests cannot call `GET /users`**) |
| **Permissions** | **App**: `User.Read.All` (least) -> `Directory.Read.All`<br>**Delegated**: `User.ReadBasic.All` -> `User.Read.All` |
| **Dependencies** | HR worker employment/decoy identifiers loaded |
| **Execution sequence** | Step `2–3` (parallel alias sweep & post-exit `24h/7d/30d` reconciliation Step `12`) |
| **State transition** | Read-only: populates `identity_link`, classifies `userType` (`Member`/`Guest`) & `onPremisesSyncEnabled` (`true`/`false`), flags unexpected newly created active matching accounts (`recreated_account`) |
| **Side effects** | Uses Entra Eventually Consistent Index when `ConsistencyLevel: eventual` is supplied |
| **Error conditions** | `400 Bad Request` (`$skip` unsupported on `/users`; single-user `$select` fields rejected; missing `ConsistencyLevel: eventual` for `ne`/`not`/`endsWith`/`$count`), `DirectoryPageTokenNotFoundException` on reused retry tokens, `429`/`503` |
| **Verification** | Cross-match returned `employeeId` / `onPremisesImmutableId` / `mail` strictly against confirmed departing worker to exclude decoys (`EMP-10483`) |
| **AutomationEdge mechanism** | Proposed logical workflow loop using **`Advanced REST Client`** (`GET`, static `ConsistencyLevel: eventual` header re-sent on `@odata.nextLink` URLs) + `JSON Input` — *live paging loop `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `user-list`, `aad-advanced-queries`, `paging`; SupportFlo `L262–263`, `L932`, `L963` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` (live loop) |
| **Open questions** | Confirm whether SupportFlo simulator will index custom `employeeId` / `onPremisesImmutableId` attributes cleanly (`GAP-05` header replay test needed). |

---

#### `ENTRA-ACT-03` — List Soft-Deleted Users for Recreated/Restored Anomaly Detection
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-03` |
| **Action name** | Query Recently Soft-Deleted User Recycle Bin |
| **Business purpose** | Distinguish whether a missing user was soft-deleted (<30d), permanently purged, or restored/recreated during `24h/7d/30d` post-exit reconciliation. |
| **SupportFlo activity** | Activities `88`, `89`, `90` (*Post-exit reconciliation*), Rule `L963` |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read) |
| **Original Microsoft API** | `GET /directory/deletedItems/microsoft.graph.user?$count=true&$orderby=deletedDateTime desc` |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | OData cast `microsoft.graph.user`, optional `$filter`/`$orderby`/`$select`, header `ConsistencyLevel: eventual` when using `$count`/`$orderby`/`$filter` |
| **Outputs** | Collection of soft-deleted `user` objects with `id`, `deletedDateTime`, `userPrincipalName` (`200 OK`) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `User.Read.All` (for `.user` cast; `.group`/`.servicePrincipal` use respective `*.Read.All`) |
| **Dependencies** | None (`S0` read) |
| **Execution sequence** | Step `3` (if absent from `/users`) and Step `12` (`24h/7d/30d` reconciliation) |
| **State transition** | Read-only classification (`Active` vs `SoftDeleted [<30d]` vs `PermanentlyDeleted/Missing`) |
| **Side effects** | None |
| **Error conditions** | `400 Bad Request` (missing `ConsistencyLevel: eventual` with `$orderby`/`$count`), `403 Forbidden`, `429`/`503` |
| **Verification** | Confirms presence/absence and `deletedDateTime` of soft-deleted identity alongside live `GET /users` |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`GET`, URL-encoded query) + `JSON Input` — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `directory-deleteditems-list`, `users-restore`; SupportFlo `L241`, `L963` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | None. |

---

### Category B: Sign-In & Session Containment

#### `ENTRA-ACT-04` — Block Cloud Sign-In
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-04` |
| **Action name** | Disable Cloud Account Sign-In (`accountEnabled = false`) |
| **Business purpose** | Execute immediate `T0` containment blocking new interactive/silent cloud authentications and future token issuance without destroying identity audit links or legal-hold objects. |
| **SupportFlo activity** | Activity `53` (*Block cloud sign-in*), Profile `L103`, State `L876` (`sign_in_allowed=true -> false`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S2` immediate containment at `T0`) |
| **Original Microsoft API** | `PATCH /users/{id \| userPrincipalName}` |
| **API version** | `v1.0` |
| **HTTP method** | `PATCH` |
| **Inputs** | Path: `{id}` or encoded `{upn}` (`%23` for `#EXT#`); Header: `Content-Type: application/json`; Body: `{"accountEnabled": false}` |
| **Outputs** | Empty body (`204 No Content`) |
| **Authentication** | OAuth 2.0 Bearer Token (Client Credentials / Delegated) |
| **Permissions** | **Least-Privilege App/Delegated**: `User.EnableDisableAccount.All` + `User.Read.All` (-> `User.ReadUpdate.All`, `User.ReadWrite.All`, `Directory.ReadWrite.All`).<br>**Delegated Roles**: User Admin (non-admins), Entra SOC Identity Responder, Privileged Auth Admin (admin/role-assignable targets). |
| **Dependencies** | Authorised HR exit validated, `ENTRA-ACT-01` identity resolved, approved effective time `T0` reached (`L507`) |
| **Execution sequence** | Step `7` (Immediate `T0` containment — runs in parallel/independently of handover/assets) |
| **State transition** | `user.accountEnabled: true -> false` (`sign_in_allowed=true -> false`) |
| **Side effects** | Blocks new sign-ins and refresh renewals; CAE-capable apps revoke tokens in near real time (`minutes`); **non-CAE access tokens remain valid until expiry (`60–90`m default)**; hybrid AD sync may re-enable if on-prem AD account stays enabled! |
| **Error conditions** | `400 Bad Request` (malformed UPN/JSON), `403 Forbidden` (insufficient perms/role for admin target), `404 Not Found`, `409 Conflict` / `429` / `503` |
| **Verification** | Mandatory independent read-back via `ENTRA-ACT-06` confirming `accountEnabled === false` |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`PATCH`, `raw` `application/json` body) — *installed `Office365-11.5-R4.7` has `CreateUser`/`DeleteUser`/`ResetPassword` ONLY, **no UpdateUser step (`VERIFIED (ENV)`)**; ARC `PATCH` live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `user-update`, `access-tokens`, `permissions-reference`; SupportFlo `L103`, `L321`, `L876` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` (live AE) |
| **Open questions** | Confirm delayed propagation simulation window (`L876`) in Simulator API Contract stage. |

---

#### `ENTRA-ACT-05` — Revoke Supported Sign-In Sessions
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-05` |
| **Action name** | Reset Refresh & Entra SSO Session Cutoff (`revokeSignInSessions`) |
| **Business purpose** | Invalidate all previously issued Entra refresh tokens and Entra browser SSO session cookies at `T0`. |
| **SupportFlo activity** | Activity `54` (*Revoke supported sessions...*), Profile `L103`, Flagship `L933`, State `L876` |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S2` immediate containment at `T0`) |
| **Original Microsoft API** | `POST /users/{id \| userPrincipalName}/revokeSignInSessions` |
| **API version** | `v1.0` |
| **HTTP method** | `POST` |
| **Inputs** | Path: `{id}` or encoded `{upn}`; Header: `Content-Type: application/json`; Empty body |
| **Outputs** | `200 OK` `{"@odata.context": "https://graph.microsoft.com/v1.0/$metadata#Edm.Boolean", "value": true}` |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App**: **`User.RevokeSessions.All`** (only permission documented for app-only)<br>**Delegated**: `User.RevokeSessions.All` (-> `User.ReadWrite.All`, `Directory.ReadWrite.All`) |
| **Dependencies** | `ENTRA-ACT-01` resolved, `T0` reached; recommended immediately after/with `ENTRA-ACT-04` (`accountEnabled=false`) |
| **Execution sequence** | Step `7` (T0 containment alongside `ENTRA-ACT-04`) |
| **State transition** | `user.signInSessionsValidFromDateTime: <prior> -> <T_revoked_utc>`; `refreshTokensValidFromDateTime` reset; synthetic `session.state: ACTIVE -> REVOKED` (`L876`) |
| **Side effects** | **Critical Constraints**: (1) **Propagation delay of a few minutes**; (2) **Non-CAE access tokens remain valid until expiry (`60–90`m default)**; (3) **Application-local session cookies are NOT revoked** by Entra; (4) **Does NOT revoke sessions for B2B external guests** (`userType == "Guest"` / `#EXT#` home-tenant sessions)! |
| **Error conditions** | `400 Bad Request` / `403 Forbidden` (missing `User.RevokeSessions.All`), `404 Not Found`, `429` / `503` |
| **Verification** | Mandatory read-back via `ENTRA-ACT-06` confirming `signInSessionsValidFromDateTime >= T0_revocation_call` |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`POST`, empty body) — *no native AE plugin step exists (`VERIFIED (ENV)`); live AE execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `user-revokesigninsessions`, `users-revoke-access`, `access-tokens`; SupportFlo `L103`, `L322`, `L876`, `L933` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | Confirm how SupportFlo represents `"supported sessions"` disclaimer for non-CAE tokens and external B2B guests (`Activity 54`, `1022–1027`). |

---

#### `ENTRA-ACT-06` — Verify Account Disabled State & Session Revocation Watermark
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-06` |
| **Action name** | Independent Read-Back of Account State & Session Valid-From Watermark |
| **Business purpose** | Verify independently of `PATCH`/`POST` write responses that the target directory state actually converged (`accountEnabled == false` & `signInSessionsValidFromDateTime >= T0`), catching delayed propagation or AD sync re-enablement. |
| **SupportFlo activity** | Activities `65`, `79`, `88–90`, Profile `L103` (`verify`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read) |
| **Original Microsoft API** | `GET /users/{id \| upn}?$select=id,accountEnabled,signInSessionsValidFromDateTime,refreshTokensValidFromDateTime,onPremisesSyncEnabled,deletedDateTime` |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | User `{id}` or encoded `{upn}`; expected `T0_revoked_at` baseline timestamp |
| **Outputs** | `200 OK` JSON containing observed `accountEnabled`, `signInSessionsValidFromDateTime`, `refreshTokensValidFromDateTime` |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App**: `User.Read.All` -> `Directory.Read.All`<br>**Delegated**: `User.ReadBasic.All` -> `User.Read.All` |
| **Dependencies** | Execution of `ENTRA-ACT-04` and/or `ENTRA-ACT-05` (allowing bounded polling/backoff for propagation delay fixtures) |
| **Execution sequence** | Step `10` (post-containment independent verification) & Step `12` (`24h/7d/30d` reconciliation) |
| **State transition** | Read-only verification (`PENDING_VERIFY -> VERIFIED` or `PARTIAL/FAILED/UNKNOWN` classification `Activity 81`) |
| **Side effects** | Graph `v1.0` has **no** live session enumeration endpoint; verifies cutoff watermark rather than per-browser session tokens |
| **Error conditions** | `404 Not Found` (cross-check `ENTRA-ACT-03` if deleted), `429`/`503`, verification mismatch (`accountEnabled == true` or stale timestamp due to replication lag / AD sync overwrite) |
| **Verification** | Assert `observed.accountEnabled === false` AND `observed.signInSessionsValidFromDateTime >= revocationRequestTimestamp` |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`GET`) + `JSON Input` + `Filter Rows` comparison — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `user-get`, `user-revokesigninsessions`; SupportFlo `L103`, `L333`, `L357`, `L876` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | Define bounded polling wait/retry count for delayed propagation fixture (`L876`) in API Contract stage. |

---

### Category C: Privileged Access (Directory Roles & PIM v3)

#### `ENTRA-ACT-07` — Discover Direct Standing & Active PIM Directory Role Assignments
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-07` |
| **Action name** | Enumerate Active & Direct Standing Entra Directory Roles (and Role Definitions) |
| **Business purpose** | Discover all currently active directory role grants held by the user (permanent standing, scheduled active, or currently JIT-activated PIM roles) and resolve human role names. |
| **SupportFlo activity** | Activity `13` (*Discover privileged identities and eligibility*), `56`, Profile `L103` (`roles`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read) |
| **Original Microsoft API** | `GET /roleManagement/directory/roleAssignmentScheduleInstances?$filter=principalId eq '{userId}'`<br>+ fallback/standing view `GET /roleManagement/directory/roleAssignments?$filter=principalId eq '{userId}'`<br>+ lookup `GET /roleManagement/directory/roleDefinitions` |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | `{userId}` (or role-assignable `{groupId}` if group-inherited roles apply); optional `$select`, `$expand` |
| **Outputs** | `200 OK` collection of `unifiedRoleAssignmentScheduleInstance` (`id`, `roleDefinitionId`, `principalId`, `directoryScopeId`, `assignmentType`: `"Assigned"`/`"Activated"`), `unifiedRoleAssignment`, `unifiedRoleDefinition` |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **Active Schedules/Instances App & Delegated**: `RoleAssignmentSchedule.Read.Directory` -> `.ReadWrite.Directory`, `RoleManagement.Read.Directory`<br>**Role Definitions/Assignments**: `RoleManagement.Read.Directory`<br>**Delegated Roles**: Global Reader, Security Operator/Reader/Admin, Privileged Role Admin |
| **Dependencies** | `ENTRA-ACT-01` resolved (`userId`) |
| **Execution sequence** | Step `4` (pre-containment discovery) |
| **State transition** | Read-only: populates privileged active grant inventory (`inventory_resource`) |
| **Side effects** | Microsoft PIM v3 guidance recommends `unifiedRoleAssignmentScheduleInstances` over legacy `directoryRole` (no paging) |
| **Error conditions** | `400 Bad Request` (filter syntax), `403 Forbidden` (missing `RoleAssignmentSchedule.Read.Directory` / `RoleManagement.Read.Directory`), `429`/`503` |
| **Verification** | Re-run identically after `ENTRA-ACT-09` / `ENTRA-ACT-10` in `ENTRA-ACT-12` |
| **AutomationEdge mechanism** | Proposed logical operations via **`Advanced REST Client`** (`GET` with URL-encoded `$filter`) + `JSON Input` — *no native AE plugin step (`VERIFIED (ENV)`); live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `rbacapplication-list-roleassignmentscheduleinstances`, `rbacapplication-list-roleassignments`, `rbacapplication-list-roledefinitions`; SupportFlo `L103`, `L266` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | Confirm whether SupportFlo P0 simulator also evaluates group-inherited role assignments (`principalId eq '{groupId}'`). |

---

#### `ENTRA-ACT-08` — Discover Eligible PIM Directory Role Schedules
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-08` |
| **Action name** | Enumerate PIM Eligible Entra Directory Role Schedule Instances |
| **Business purpose** | Discover latent JIT-activatable directory role eligibilities (which standard `roleAssignments` omits) so the departing employee cannot activate elevated access before or during exit. |
| **SupportFlo activity** | Activity `13` (*Discover privileged identities and eligibility*), `56`, Flagship `L933` (`privileged eligibility`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read; *Note: PIM for Groups is separate — see `ENTRA-ACT-19`/`GAP-14`*) |
| **Original Microsoft API** | `GET /roleManagement/directory/roleEligibilityScheduleInstances?$filter=principalId eq '{userId}'` (and `.../roleEligibilitySchedules`) |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | `{userId}` in `$filter`; optional `$expand=roleDefinition,principal` |
| **Outputs** | `200 OK` collection of `unifiedRoleEligibilityScheduleInstance` (`id`, `principalId`, `roleDefinitionId`, `directoryScopeId`, `startDateTime`, `endDateTime`) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `RoleEligibilitySchedule.Read.Directory` -> `.ReadWrite.Directory`, `RoleManagement.Read.*` (Delegated roles: Global Reader, Security Operator/Reader/Admin, Privileged Role Admin) |
| **Dependencies** | `ENTRA-ACT-01` resolved; tenant requires Entra ID P2 / Governance for PIM |
| **Execution sequence** | Step `4` (parallel discovery with `ENTRA-ACT-07`) |
| **State transition** | Read-only: populates eligible role inventory |
| **Side effects** | Service principals cannot hold eligible assignments (user or role-assignable group only) |
| **Error conditions** | `403 Forbidden`, license error if non-P2 tenant queries PIM endpoints, `429`/`503` |
| **Verification** | Re-run identically in `ENTRA-ACT-12` to assert `value: []` |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`GET`) + `JSON Input` — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `rbacapplication-list-roleeligibilityscheduleinstances`, `rbacapplication-list-roleeligibilityschedules`, `privilegedidentitymanagementv3-overview`; SupportFlo `L266`, `L933` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | Confirm whether `PIM for Groups` (`GAP-14`) is required in addition to Directory Role PIM. |

---

#### `ENTRA-ACT-09` — Revoke Direct Standing Directory Role Assignment
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-09` |
| **Action name** | Delete Direct Standing `unifiedRoleAssignment` (Non-PIM) |
| **Business purpose** | Remove non-PIM direct standing directory role grants discovered outside PIM schedule management (if any direct assignment is not removable via `roleAssignmentScheduleRequests`). |
| **SupportFlo activity** | Activity `56` (*Remove privileged role eligibility and grants*), Profile `L103` (`revoke roles`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S2`/`S3` policy-authorized privilege removal) |
| **Original Microsoft API** | `DELETE /roleManagement/directory/roleAssignments/{id}` |
| **API version** | `v1.0` |
| **HTTP method** | `DELETE` |
| **Inputs** | `unifiedRoleAssignment.id` discovered in `ENTRA-ACT-07` |
| **Outputs** | Empty body (`204 No Content`) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `RoleManagement.ReadWrite.Directory` (Delegated role: **Privileged Role Administrator**) |
| **Dependencies** | `ENTRA-ACT-07` discovery; policy authorization (execute **before** any `S4` `DELETE /users` per `GAP-08`) |
| **Execution sequence** | Step `8` (privileged role cleanup; can run alongside or right after `T0` containment) |
| **State transition** | `unifiedRoleAssignment: Active -> Deleted` |
| **Side effects** | For PIM-managed assignments, Microsoft recommends `ENTRA-ACT-10` (`roleAssignmentScheduleRequests` `adminRemove`) instead |
| **Error conditions** | `400 Bad Request` / `403 Forbidden` (missing `RoleManagement.ReadWrite.Directory` or Privileged Role Admin; or target grant inherited via role-assignable group rather than direct `principalId`), `404 Not Found` |
| **Verification** | Verify absence in `ENTRA-ACT-12` (`roleAssignments` + `roleAssignmentScheduleInstances`) |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`DELETE`) — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `unifiedroleassignment-delete`, `privilegedidentitymanagementv3-overview`; SupportFlo `L103`, `L324` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | None. |

---

#### `ENTRA-ACT-10` — Revoke Active or Activated PIM Role Assignment (`adminRemove`)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-10` |
| **Action name** | Submit PIM Active Role `adminRemove` Schedule Request |
| **Business purpose** | Revoke active standing/scheduled or currently JIT-activated PIM directory role grants using Microsoft's recommended PIM v3 API. |
| **SupportFlo activity** | Activity `56`, Profile `L103` (`revoke roles`), Flagship `L933` |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S2`/`S3`) |
| **Original Microsoft API** | `POST /roleManagement/directory/roleAssignmentScheduleRequests` |
| **API version** | `v1.0` |
| **HTTP method** | `POST` |
| **Inputs** | JSON: `{"action":"adminRemove","justification":"...","roleDefinitionId":"{roleDefId}","directoryScopeId":"/","principalId":"{userId}"}` |
| **Outputs** | `201 Created` + `unifiedRoleAssignmentScheduleRequest` JSON (`id`, `status`) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `RoleAssignmentSchedule.ReadWrite.Directory` (least) -> `RoleAssignmentSchedule.Remove.Directory`, `RoleManagement.ReadWrite.Directory` (Delegated: **Privileged Role Administrator**) |
| **Dependencies** | `ENTRA-ACT-07` (`roleDefinitionId`, `directoryScopeId`) |
| **Execution sequence** | Step `8` |
| **State transition** | `Active/Activated Role Schedule Instance -> Revoked/Terminated` |
| **Side effects** | Immediately terminates activated JIT elevation window; check `directoryScopeId` matches exact scope (`/` vs `/administrativeUnits/{id}`) |
| **Error conditions** | `400 Bad Request` (mismatched `directoryScopeId` or non-existent assignment), `403 Forbidden`, `429`/`503` |
| **Verification** | Verify zero matching instances in `ENTRA-ACT-12` (`GET roleAssignmentScheduleInstances`) |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`POST`, `raw` JSON body) + `JSON Input` — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `rbacapplication-post-roleassignmentschedulerequests`, `privilegedidentitymanagementv3-overview`; SupportFlo `L103`, `L324` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | Confirm required `ticketInfo` / `justification` auditing fields in Simulator API Contract. |

---

#### `ENTRA-ACT-11` — Revoke Eligible PIM Directory Role Schedule (`adminRemove`)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-11` |
| **Action name** | Submit PIM Role Eligibility `adminRemove` Request |
| **Business purpose** | Revoke latent JIT eligibility so the offboarded employee can never re-activate privileged Entra roles. |
| **SupportFlo activity** | Activity `56` (*Remove privileged role eligibility and grants*), Flagship `L933` (`privileged eligibility`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S2`/`S3`) |
| **Original Microsoft API** | `POST /roleManagement/directory/roleEligibilityScheduleRequests` |
| **API version** | `v1.0` |
| **HTTP method** | `POST` |
| **Inputs** | JSON: `{"action":"adminRemove","justification":"...","roleDefinitionId":"{roleDefId}","directoryScopeId":"/","principalId":"{userId}"}` |
| **Outputs** | `201 Created` + `unifiedRoleEligibilityScheduleRequest` JSON (`status`: `"Revoked"`, `completedDateTime`: `null` or timestamp) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `RoleEligibilitySchedule.ReadWrite.Directory` -> `RoleManagement.ReadWrite.Directory` (Delegated: **Privileged Role Administrator**) |
| **Dependencies** | `ENTRA-ACT-08` (`roleDefinitionId`, `directoryScopeId`) |
| **Execution sequence** | Step `8` |
| **State transition** | `Eligible Schedule Instance -> Revoked` |
| **Side effects** | Removes future JIT eligibility; if eligibility was via a **role-assignable group**, must remove user from the group instead (`ENTRA-ACT-20`) |
| **Error conditions** | `400 Bad Request` (missing/already removed eligibility or wrong scope), `403 Forbidden`, `429`/`503` |
| **Verification** | Verify zero remaining eligibility instances in `ENTRA-ACT-12` |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`POST`, `raw` JSON body) + `JSON Input` — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `rbacapplication-post-roleeligibilityschedulerequests`, `unifiedroleeligibilityschedulerequest`; SupportFlo `L324`, `L933` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | None (for Directory Role eligibility; group-inherited PIM tracked under `GAP-14`). |

---

#### `ENTRA-ACT-12` — Verify Privileged Role & Eligibility Removal
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-12` |
| **Action name** | Independent Read-Back of Active Roles & Eligible PIM Schedules |
| **Business purpose** | Independently confirm zero active standing assignments, zero activated PIM roles, and zero eligible PIM directory role schedules remain for the departing user. |
| **SupportFlo activity** | Activities `65`, `79`, `88–90`, Profile `L103` (`verify`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read) |
| **Original Microsoft API** | `GET /roleManagement/directory/roleAssignmentScheduleInstances?$filter=principalId eq '{userId}'`<br>+ `GET /roleManagement/directory/roleEligibilityScheduleInstances?$filter=principalId eq '{userId}'`<br>(+ `GET /roleManagement/directory/roleEligibilityScheduleRequests/{requestId}` optional request tracking) |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | `{userId}` |
| **Outputs** | `200 OK` JSON collections; expected empty `value: []` after complete revocation |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | `RoleAssignmentSchedule.Read.Directory`, `RoleEligibilitySchedule.Read.Directory` (Note: `GET /roleEligibilityScheduleRequests/{id}` requires `RoleEligibilitySchedule.ReadWrite.Directory` app permission) |
| **Dependencies** | Completion of `ENTRA-ACT-09..11` |
| **Execution sequence** | Step `10` (independent verification) & Step `12` (`24h/7d/30d` reconciliation) |
| **State transition** | Read-only check confirming `remaining_active_roles == 0 && remaining_eligible_roles == 0` |
| **Side effects** | None |
| **Error conditions** | Non-empty `value[]` indicates failed/incomplete revocation or residual group-inherited privilege -> triggers retry/exception (`Activity 81–83`) |
| **Verification** | Self-verifying read-back |
| **AutomationEdge mechanism** | Proposed logical operations via **`Advanced REST Client`** (`GET`) + `JSON Input` + row-count check — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `rbacapplication-list-roleassignmentscheduleinstances`, `rbacapplication-list-roleeligibilityscheduleinstances`, `unifiedroleeligibilityschedulerequest-get`; SupportFlo `L333`, `L357` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | None. |

---

### Category D: Authentication Methods (MFA Factors)

#### `ENTRA-ACT-13` — Discover Registered Authentication Methods
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-13` |
| **Action name** | Enumerate Registered User Authentication / MFA Factors |
| **Business purpose** | Discover registered employee MFA factors (`phone`, `microsoftAuthenticator`, `fido2`, `softwareOath`, `email`, `windowsHelloForBusiness`, `temporaryAccessPass`, `platformCredential`) prior to policy-driven revocation. |
| **SupportFlo activity** | Activity `54` (*Revoke supported sessions and employee MFA methods per policy*), Profile `L103` (`MFA factors`), Flagship `L933` |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read) |
| **Original Microsoft API** | `GET /users/{id \| userPrincipalName}/authentication/methods` |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | `{id}` or `%23`-encoded `{upn}` (NO optional OData query params supported) |
| **Outputs** | `200 OK` `value[]` polymorphic `authenticationMethod` objects (`@odata.type`, `id`, `lastUsedDateTime` best-effort) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `UserAuthenticationMethod.Read.All` (-> `UserAuthenticationMethod.ReadWrite.All`).<br>**Delegated Roles**: Global Reader, Authentication Admin (masked phone), Privileged Auth Admin. |
| **Dependencies** | `ENTRA-ACT-01` resolved |
| **Execution sequence** | Step `4` (pre-containment factor inventory) |
| **State transition** | Read-only: records MFA method types and method IDs in `inventory_resource` |
| **Side effects** | **Unsupported in `v1.0`**: Default MFA method, Per-user MFA state, Hardware OATH tokens, Security questions are NOT returned (`GAP-06`) |
| **Error conditions** | `400 Bad Request` (any `$select`/`$filter` supplied!), `403 Forbidden`, `504` / `60`-second timeout, **unavailable in China 21Vianet** |
| **Verification** | Re-run in `ENTRA-ACT-15` after deletions |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`GET`, no query params) + `JSON Input` parsing `@odata.type` & `id` — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `authentication-list-methods`, `authenticationmethods-overview`; SupportFlo `L103`, `L322`, `L933` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | `GAP-06` (default MFA method visibility absent in `v1.0`). |

---

#### `ENTRA-ACT-14` — Revoke Supported Employee MFA Factors (Per Policy & Method Constraints)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-14` |
| **Action name** | Delete Supported Registered User MFA Authentication Methods |
| **Business purpose** | Remove authorised MFA factors (`phone`, `microsoftAuthenticator`, `fido2`, `softwareOath`, `email`, `windowsHelloForBusiness`, `temporaryAccessPass`, `platformCredential`) per SupportFlo exit policy to prevent factor reuse/re-enrollment. |
| **SupportFlo activity** | Activity `54` (*Revoke supported sessions and employee MFA methods per policy*), Profile `L103`, Flagship `L933` |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S2` / `S3` per exit policy — bounded by `GAP-06` phone lock!) |
| **Original Microsoft API** | Method-specific `v1.0` endpoints:<br>- `DELETE /users/{id}/authentication/phoneMethods/{phoneMethodId}` (Mobile=`3179e48a-750b-4051-897c-87b9720928f7`, AltMobile=`b6332ec1-7057-4abe-9331-3d72feddfe41`, Office=`e37fc753-ff3b-4958-9484-eaa9425c82bc`)<br>- `DELETE /users/{id}/authentication/microsoftAuthenticatorMethods/{id}`<br>- `DELETE /users/{id}/authentication/fido2Methods/{id}`<br>- `DELETE /users/{id}/authentication/softwareOathMethods/{id}`<br>- `DELETE /users/{id}/authentication/emailMethods/3ddfcfc8-9383-446f-83cc-3ab9be4be18f`<br>- `DELETE /users/{id}/authentication/windowsHelloForBusinessMethods/{id}`<br>- `DELETE /users/{id}/authentication/temporaryAccessPassMethods/{id}`<br>- `DELETE /users/{id}/authentication/platformCredentialMethods/{id}` |
| **API version** | `v1.0` |
| **HTTP method** | `DELETE` |
| **Inputs** | `{id}` + method type segment + `{methodId}` (from `ENTRA-ACT-13` or fixed phone/email GUIDs) |
| **Outputs** | Empty body (`204 No Content`) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **FIDO2 App**: **`UserAuthMethod-Passkey.ReadWrite.All`** (least) -> `UserAuthenticationMethod.ReadWrite.All`<br>**All Other Documented Methods App**: `UserAuthenticationMethod.ReadWrite.All` (higher method-specific: `UserAuthMethod-*.ReadWrite.All`)<br>**Delegated Roles**: Authentication Admin (non-admins) / **Privileged Authentication Administrator** (admins & role-assignable group members/owners). Self `/me` calls require MFA <= 10m (`ngcmfa` challenge). |
| **Dependencies** | `ENTRA-ACT-13` inventory; policy authorization; **delete `alternateMobile` BEFORE `mobile`**; run alongside/after `T0` sign-in block |
| **Execution sequence** | Step `8` (containment/factor cleanup per policy; non-blocking to `ENTRA-ACT-04/05`) |
| **State transition** | `Registered Auth Method -> Deleted` (except blocked default Azure MFA phone -> `Policy Exception` if refused by Graph!) |
| **Side effects** | Removes FIDO2, Authenticator, TAP, WHfB, OATH, SSPR email, or non-default phone credentials |
| **Error conditions** | **Documented Microsoft Graph Locks (`400 Bad Request` / Conflict)**: (1) **Cannot delete phone method if it is user's default Azure MFA method** (`GAP-06`); (2) **Cannot delete `mobile` while `alternateMobile` exists**; (3) `403 Forbidden` if Authentication Admin acts on privileged admin / role-assignable group member/owner; (4) `404 Not Found` |
| **Verification** | Mandatory read-back via `ENTRA-ACT-15` (`GET .../methods`); inspect unresolved/blocked default phone methods transparently (`L1132`) |
| **AutomationEdge mechanism** | Proposed logical workflow loop via **`Advanced REST Client`** (`DELETE`, dynamic path via `Get URL from field?` routing by `@odata.type`) — *no native AE plugin step exists (`VERIFIED (ENV)`); live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `phoneauthenticationmethod-delete`, `microsoftauthenticatorauthenticationmethod-delete`, `fido2authenticationmethod-delete`, `softwareoathauthenticationmethod-delete`, `emailauthenticationmethod-delete`, `windowshelloforbusinessauthenticationmethod-delete`, `temporaryaccesspassauthenticationmethod-delete`, `platformcredentialauthenticationmethod-delete`; SupportFlo `L103`, `L322`, `L1132` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | `GAP-06` fallback policy when default Azure MFA phone cannot be removed in `v1.0`; `GAP-16` (`externalAuthenticationMethod` / `qrCodePinAuthenticationMethod` if seeded). |

---

#### `ENTRA-ACT-15` — Verify Resulting Authentication Method State
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-15` |
| **Action name** | Independent Read-Back of Remaining User MFA Factors |
| **Business purpose** | Verify all targeted MFA factors were removed and accurately classify any retained factor (e.g., default MFA phone lock or `passwordAuthenticationMethod`) as an explicit exception or policy-retained state rather than false 100% completion (`L1132`). |
| **SupportFlo activity** | Activities `65`, `79`, `81`, `88–90`, Profile `L103` (`verify`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read) |
| **Original Microsoft API** | `GET /users/{id \| userPrincipalName}/authentication/methods` |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | `{id}` or `%23`-encoded `{upn}` |
| **Outputs** | `200 OK` JSON `value[]` of remaining `authenticationMethod` records |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | `UserAuthenticationMethod.Read.All` |
| **Dependencies** | Completion of `ENTRA-ACT-14` |
| **Execution sequence** | Step `10` & Step `12` (`24h/7d/30d` reconciliation) |
| **State transition** | Read-only state check comparing expected vs observed MFA method list (`Activity 80–81`) |
| **Side effects** | None (`60`s timeout; unavailable in 21Vianet) |
| **Error conditions** | `403`, `404` (if user deleted), `429`/`503`/`504` |
| **Verification** | Assert zero unauthorized non-password MFA methods remain OR any blocked default phone method matches logged policy exception |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`GET`) + `JSON Input` — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `authentication-list-methods`; SupportFlo `L333`, `L357`, `L1132` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | None beyond `GAP-06`. |

---

### Category E: Guest Identity Handling

#### `ENTRA-ACT-16` — Discover Associated Guest Identities & Grants
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-16` |
| **Action name** | Enumerate B2B Guest Identities (`#EXT#`) Associated With Offboarding Context |
| **Business purpose** | Identify B2B external/guest accounts or linked external identities (`userType eq 'Guest'`, `#EXT#` UPNs, `externalUserState`) requiring access removal or external owner tracking. |
| **SupportFlo activity** | Activity `19` (*Discover guest/customer/vendor access*), Profile `L103` (`guest accounts`), Flagship `L933` (`guest grant`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read) |
| **Original Microsoft API** | `GET /users?$filter=userType eq 'Guest' and ...&$select=id,userPrincipalName,mail,accountEnabled,userType,creationType,externalUserState,externalUserStateChangeDateTime`<br>*(or `GET /users/{encodedUpn}` where `#` is `%23`)* |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | Filter on `userType`, `mail`, `endsWith(userPrincipalName,'%23EXT%23@...')`, `ConsistencyLevel: eventual` + `$count=true` if using `endsWith`/advanced filters |
| **Outputs** | `200 OK` collection of Guest `user` objects |
| **Authentication** | OAuth 2.0 Bearer Token (**Guests themselves cannot call `GET /users`**) |
| **Permissions** | **App**: `User.Read.All` -> `Directory.Read.All` |
| **Dependencies** | Exit case identifiers / sponsor/external identity correlation |
| **Execution sequence** | Step `5` (pre-containment guest discovery) |
| **State transition** | Read-only discovery of guest identities & `externalUserState` (`PendingAcceptance` / `Accepted`) |
| **Side effects** | Must RFC 3986 encode `#` -> `%23` in any UPN path or filter literal! |
| **Error conditions** | `400 Bad Request` (`URISyntaxException` in ARC or malformed `#` without `%23`), `403`, `429`/`503` |
| **Verification** | Match guest email/sponsor/link unambiguously before guest containment (`Activity 19`, `64`) |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`GET`, `%23`-encoded path/query) + `JSON Input` — *live `#EXT#` URL encoding test pending (`GAP-05`)* |
| **Evidence** | Microsoft Learn `user-list`, `external-id/user-properties`, `what-is-b2b`; SupportFlo `L103`, `L272`, `L933` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | Confirm exact entity link model between an employee exit (`EMP-10482`) and associated `"guest grant"` / external accounts (`Flagship L933` vs `Activity 64`). |

---

#### `ENTRA-ACT-17` — Contain Guest Identity Access Non-Destructively
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-17` |
| **Action name** | Block Guest Account Sign-In in Resource Tenant (`accountEnabled = false`) |
| **Business purpose** | Immediately block resource-tenant access for a scoped guest identity without premature destructive deletion (`allow_unapproved_data_deletion: false`), and track external owner completion where human-owned. |
| **SupportFlo activity** | Activity `64` (*Remove guest/client access or track external owner completion*), Profile `L103` (`Block sign-in`), Flagship `L933` (`guest grant`) |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S2` non-destructive containment) |
| **Original Microsoft API** | `PATCH /users/{guestId \| encodedUpnWith%23EXT%23}` |
| **API version** | `v1.0` |
| **HTTP method** | `PATCH` |
| **Inputs** | `{guestId}` or `{alias_domain.com%23EXT%23@tenant.onmicrosoft.com}`; Body: `{"accountEnabled": false}` |
| **Outputs** | `204 No Content` |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `User.EnableDisableAccount.All` + `User.Read.All` (-> `User.ReadWrite.All`, `Directory.ReadWrite.All`) |
| **Dependencies** | `ENTRA-ACT-16` discovery; authorized target match |
| **Execution sequence** | Step `9` (guest containment; non-blocking to employee `T0` Step `7`) |
| **State transition** | `guest.accountEnabled: true -> false` in resource tenant |
| **Side effects** | **CRITICAL B2B BOUNDARY**: Blocks new resource-tenant access, **does NOT disable home-tenant identity**, and **`revokeSignInSessions` does NOT revoke B2B external guest sessions** (calling `revokeSignInSessions` on external B2B guests is ineffective for home-tenant sessions!). Any local resource-tenant group/appRole grants should also be removed if confirmed (`ENTRA-ACT-20`/`22`). |
| **Error conditions** | `400 Bad Request` (unescaped `#EXT#` -> `URISyntaxException` or Graph parse error), `403`, `404`, `429`/`503` |
| **Verification** | Read back `GET /users/{guestId}?$select=accountEnabled` confirming `false` (and log limitation that home-tenant sessions are outside resource-tenant control) |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`PATCH`, `raw` JSON, `%23`-encoded URL) — *live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `user-update`, `user-revokesigninsessions`, `external-id/user-properties`; SupportFlo `L103`, `L332`, `L933` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | Clarify whether SupportFlo guest grant offboarding means disabling the guest user, removing guest group/appRole grants (`ACT-20`/`22`), or both. |

---

#### `ENTRA-ACT-18` — Soft-Delete Guest Identity (`S4` Policy-Gated)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-18` |
| **Action name** | Delete Guest User Identity from Resource Tenant (Soft-Delete) |
| **Business purpose** | Remove B2B guest user record from active directory when explicitly authorized under SupportFlo Tier `S4` deletion policy (beyond non-destructive disablement). |
| **SupportFlo activity** | Activity `64` (destructive option) governed by Tier `S4` (`L534`, `L1205` `allow_unapproved_data_deletion: false`) |
| **Priority** | `S4 POLICY-GATED` *(Requires explicit dual/policy approval; NOT automatic at `T0`)* |
| **Original Microsoft API** | `DELETE /users/{guestId \| encodedUpnWith%23EXT%23}` |
| **API version** | `v1.0` |
| **HTTP method** | `DELETE` |
| **Inputs** | `{guestId}` or `%23`-encoded guest UPN |
| **Outputs** | `204 No Content` (moves guest to 30-day deletedItems recycle bin) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `User.ReadWrite.All` (Delegated roles: User Admin / Privileged Auth Admin; higher role required if guest holds admin roles!) |
| **Dependencies** | Explicit SupportFlo `S4` approval + role removal (`ENTRA-ACT-09..11`) |
| **Execution sequence** | Step `9` (only if `S4` approved; otherwise remains at Step `9` non-destructive containment `ENTRA-ACT-17`) |
| **State transition** | `Active/Disabled Guest -> SoftDeleted (30d)` |
| **Side effects** | Removes resource-tenant group memberships and license links; recoverable for `30` days; permanently removable only via separate hard delete (Protected Action hazard) |
| **Error conditions** | `403 Forbidden` (if guest holds privileged role & caller lacks higher role per `GAP-08`), `404`, `429`/`503` |
| **Verification** | `GET /users/{guestId}` returns `404` AND `GET /directory/deletedItems/microsoft.graph.user` lists `{guestId}` |
| **AutomationEdge mechanism** | Proposed **`Advanced REST Client`** (`DELETE`) — *Note: installed `Office365-11.5-R4.7` has native `Office 365: Delete User` step (by email only; doc permission typo `Group.ReadWrite.All`, absent from Agents) — do NOT use for unapproved T0* |
| **Evidence** | Microsoft Learn `user-delete`, `how-to-create-delete-users`; AE `DeleteUser` & JAR audit; SupportFlo `L332`, `L534`, `L1205` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | Confirm exact policy condition promoting guest cleanup from `ENTRA-ACT-17` (disable) to `ENTRA-ACT-18` (soft-delete). |


---

### Category F: Cross-Profile Candidates, Hybrid Exception, S4 Lifecycle & Audit Verification

#### `ENTRA-ACT-19` — Discover User Group Memberships & Group Ownership (`P0 CANDIDATE — PENDING CONFIRMATION`)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-19` |
| **Action name** | Discover Direct & Transitive Group Memberships and Owned Cloud Groups |
| **Business purpose** | Identify cloud security groups, Microsoft 365 groups, role-assignable groups, and groups where the departing employee is the sole owner (preventing orphaned ownership or inherited access). |
| **SupportFlo activity** | Activities `09`, `11`, `13`, `36` *(Note: AD owns `remove eligible groups` L102; M365 owns `groups`/`assign owners` L104)* |
| **Priority** | `P0 CANDIDATE — PENDING CONFIRMATION` *(Cross-profile ownership check required between AD, Entra ID, and M365)* |
| **Original Microsoft API** | `GET /users/{id}/transitiveMemberOf/microsoft.graph.group?$count=true&$select=id,displayName,groupTypes,mailEnabled,securityEnabled,isAssignableToRole,onPremisesSyncEnabled`<br>+ `GET /users/{id}/ownedObjects/microsoft.graph.group?$count=true` (or `GET /groups/{id}/owners`) |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | `{userId}`, Header `ConsistencyLevel: eventual` + `$count=true` |
| **Outputs** | `200 OK` collection of `group` objects distinguishing Dynamic (`groupTypes` contains `DynamicMembership`), M365 (`Unified`), Mail-Enabled Security, Distribution, Synced (`onPremisesSyncEnabled`), and Role-Assignable (`isAssignableToRole`) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App**: `User.Read.All` / `GroupMember.Read.All` / `Directory.Read.All` (+ `Member.Read.Hidden` for hidden memberships). Note: `/memberOf` app-only lists `Directory.Read.All` while `/transitiveMemberOf` lists `User.Read.All`. |
| **Dependencies** | `ENTRA-ACT-01` resolved |
| **Execution sequence** | Step `4` (only if cross-profile group scope is confirmed under Entra) |
| **State transition** | Read-only inventory of modifiable vs read-only groups & last-owner risks |
| **Side effects** | Service principal owners are not listed in `v1.0` staged rollout (`group-list-owners`); inaccessible member types return `null` properties |
| **Error conditions** | `400 Bad Request` (missing `ConsistencyLevel: eventual` + `$count=true` on cast/filter), `403`, `429`/`503` |
| **Verification** | Compare group list before/after `ENTRA-ACT-20` |
| **AutomationEdge mechanism** | Proposed logical operations via **`Advanced REST Client`** (`GET`) — *Native `Office365-11.5-R4.7` has `ListGroups` (PS only, not Agents); live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `user-list-transitivememberof`, `user-list-memberof`, `group-list-owners`, `resources/group`; SupportFlo `L102–104`, `L294` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `PARTIALLY VERIFIED` (SupportFlo profile split) / `ENV-UNVERIFIED` |
| **Open questions** | Confirm whether Entra Simulator owns cloud security & role-assignable groups while AD/M365 simulators own synced & M365 groups. |

---

#### `ENTRA-ACT-20` — Remove Cloud Group Membership & Transfer/Remove Group Ownership (`P0 CANDIDATE — PENDING CONFIRMATION`)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-20` |
| **Action name** | Remove Member `/$ref` and Replace/Remove Group Owner `/$ref` |
| **Business purpose** | Revoke group-based access (including non-nested role-assignable groups or group-inherited SaaS `appRoleAssignments`) and transfer ownership before removing a sole owner. |
| **SupportFlo activity** | Activity `36` (*Transfer Teams, SharePoint or group ownership*), `56`, `57` |
| **Priority** | `P0 CANDIDATE — PENDING CONFIRMATION` *(Cross-profile with AD `L102` / M365 `L104`; Owner transfer sits in Tier `S3` approval `L533`)* |
| **Original Microsoft API** | Remove member: `DELETE /groups/{groupId}/members/{userId}/$ref`<br>Add successor owner: `POST /groups/{groupId}/owners/$ref`<br>Remove owner: `DELETE /groups/{groupId}/owners/{userId}/$ref` |
| **API version** | `v1.0` |
| **HTTP method** | `DELETE` (`members/$ref`, `owners/$ref`), `POST` (`owners/$ref`) |
| **Inputs** | `{groupId}`, `{userId}`; for add owner Body: `{"@odata.id":"https://graph.microsoft.com/v1.0/users/{successorId}"}` |
| **Outputs** | `204 No Content` |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **Regular Groups App/Delegated**: `GroupMember.ReadWrite.All` (members) / `Group.ReadWrite.All` (owners)<br>**Role-Assignable Groups (`isAssignableToRole=true`)**: **`RoleManagement.ReadWrite.Directory`** (`Group.ReadWrite.All` fails!) + Privileged Role Admin. |
| **Dependencies** | `ENTRA-ACT-19`; authorised successor (`Activity 36`/`42`) **before** removing last owner |
| **Execution sequence** | Step `8` (or parallel continuity track for owner transfer, non-blocking to `T0` containment) |
| **State transition** | `Group Member/Owner Reference -> Removed` (after optional `Successor Owner -> Added`) |
| **Side effects** | **OMITTING `/$ref` HAZARD**: Missing `/$ref` on `DELETE /groups/{id}/members/{id}` **deletes the user object itself** if caller holds `User.ReadWrite.All`! Cannot remove members of **Dynamic**, **Mail-Enabled Security**, **Distribution**, or **AD-synced** groups via Graph! |
| **Error conditions** | `400 Bad Request` (**Last-Owner Lock**: cannot delete last user owner; dynamic/synced/mail-security group rejected), `403` (`GAP-03` role-assignable group owner conflict), `404` |
| **Verification** | Read back `GET /users/{id}/transitiveMemberOf/microsoft.graph.group` & `GET /groups/{id}/owners` |
| **AutomationEdge mechanism** | Proposed **`Advanced REST Client`** (`DELETE`/`POST` with `/$ref`) — *Installed `Office365-11.5-R4.7` has native `RemoveMemberFromGroup` (capped 100 groups UI; fails Mail-Enabled Security), `AddGroupOwner`, `RemoveGroupOwner`, none synced onto Agents (`VERIFIED (ENV)`)* |
| **Evidence** | Microsoft Learn `group-delete-members`, `group-post-owners`, `group-delete-owners`, `groups-concept`, `groups-dynamic-membership`; AE JARs; SupportFlo `L102–104`, `L294` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `PARTIALLY VERIFIED` (`GAP-03` & SF scope split) / `ENV-UNVERIFIED` |
| **Open questions** | Cross-profile ownership confirmation; `GAP-03` role-assignable group owner enforcement. |

---

#### `ENTRA-ACT-21` — Discover User Enterprise Application Role Assignments (`P0 CANDIDATE — PENDING CONFIRMATION`)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-21` |
| **Action name** | List Direct and Group-Inherited Enterprise App Role Assignments (`appRoleAssignments`) |
| **Business purpose** | Identify SaaS enterprise application role grants assigned directly to the departing user or inherited via groups before revocation. |
| **SupportFlo activity** | Activity `11` (*Discover SaaS access and entitlements*), `57` *(Pending confirmation of Entra vs individual SaaS App profile ownership)* |
| **Priority** | `P0 CANDIDATE — PENDING CONFIRMATION` *(Entra L103 omits app role assignments; Activity 11 points to `Application APIs / IGA`)* |
| **Original Microsoft API** | `GET /users/{id \| upn}/appRoleAssignments` (plus `GET /servicePrincipals/{resourceId}/appRoleAssignedTo` if checking by app) |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | `{userId}` or encoded `{upn}`; optional `ConsistencyLevel: eventual` + `$count=true` if large indirect count |
| **Outputs** | `200 OK` collection of `appRoleAssignment` (`id`, `appRoleId`, `principalId`, `resourceId`, `resourceDisplayName`) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App-only**: **`Directory.Read.All`** -> `AppRoleAssignment.ReadWrite.All` (for SP `appRoleAssignedTo`: `Application.Read.All`)<br>**Delegated**: `AppRoleAssignment.ReadWrite.All` |
| **Dependencies** | `ENTRA-ACT-01` resolved |
| **Execution sequence** | Step `4` (if Entra SaaS role plane confirmed in P0) |
| **State transition** | Read-only inventory differentiating direct (`principalId == userId`) vs group-inherited (`principalId == groupId`) grants |
| **Side effects** | None |
| **Error conditions** | `403 Forbidden`, `404 Not Found`, `429`/`503` |
| **Verification** | Re-run identically after `ENTRA-ACT-22` |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`GET`) + `JSON Input` — *no native AE plugin step (`VERIFIED (ENV)`); live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `user-list-approleassignments`, `serviceprincipal-list-approleassignedto`, `resources/approleassignment`; SupportFlo `L264` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `PARTIALLY VERIFIED` (SF ownership split) / `ENV-UNVERIFIED` |
| **Open questions** | Confirm whether enterprise SSO app role assignments reside in Entra Simulator or individual SaaS app profiles (`SAP`, `Salesforce`, etc.). |

---

#### `ENTRA-ACT-22` — Revoke Enterprise Application Role Assignments (`P0 CANDIDATE — PENDING CONFIRMATION`)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-22` |
| **Action name** | Delete User Enterprise `appRoleAssignment` via Resource Service Principal |
| **Business purpose** | Remove user's direct SaaS enterprise application access roles so JWT `roles` claims and SP assignments are terminated cleanly (noting disabling an `appRole` definition does NOT remove existing grants or token claims). |
| **SupportFlo activity** | Activity `57` (*Deactivate local/SaaS account and revoke supported sessions*) |
| **Priority** | `P0 CANDIDATE — PENDING CONFIRMATION` *(Pending Entra vs App-profile responsibility boundary)* |
| **Original Microsoft API** | Recommended: `DELETE /servicePrincipals/{resourceId}/appRoleAssignedTo/{appRoleAssignmentId}`<br>*(Fallback direct-user path: `DELETE /users/{userId}/appRoleAssignments/{appRoleAssignmentId}`)* |
| **API version** | `v1.0` |
| **HTTP method** | `DELETE` |
| **Inputs** | `resourceId` (enterprise app SP UUID) + `appRoleAssignmentId` from `ENTRA-ACT-21` |
| **Outputs** | `204 No Content` |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `AppRoleAssignment.ReadWrite.All` -> `Application.ReadWrite.All` (Delegated roles: Cloud App Admin, Privileged Role Admin, User Admin, App Admin, Identity Governance Admin) |
| **Dependencies** | `ENTRA-ACT-21` (`principalId == userId` direct grants; **if `principalId == groupId`, must execute `ENTRA-ACT-20` group removal instead!**) |
| **Execution sequence** | Step `8` |
| **State transition** | `appRoleAssignment: Granted -> Deleted` |
| **Side effects** | Eventual consistency replication lag applies before read-back reflects deletion; does **not** remove user-consented `oauth2PermissionGrants` (`GAP-10`) |
| **Error conditions** | `400 Bad Request` / `403` when attempting to delete group-inherited assignment directly via user path, `404`, `429`/`503` |
| **Verification** | Read back `GET /users/{id}/appRoleAssignments` confirming target direct `id` absent |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`DELETE`) — *no native AE step (`VERIFIED (ENV)`); live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `serviceprincipal-delete-approleassignedto`, `user-delete-approleassignments`, `howto-add-app-roles-in-apps`; SupportFlo `L325` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `PARTIALLY VERIFIED` (SF ownership split) / `ENV-UNVERIFIED` |
| **Open questions** | Confirm Entra vs SaaS profile boundary and whether user-scoped `oauth2PermissionGrants` (`GAP-10`) are required. |

---

#### `ENTRA-ACT-23` — Convert Hybrid User Source of Authority (`CONDITIONAL EDGE CASE` — `beta` API Conflict)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-23` |
| **Action name** | Transfer Hybrid User Source of Authority to Cloud (`isCloudManaged = true`) |
| **Business purpose** | Decouple a departing hybrid-synced user from on-premises AD sync updates when policy requires cloud-mastered retention without AD sync overwrites (`AccountEnabled` re-enable / resurrection). |
| **SupportFlo activity** | Hybrid AD + Entra exception handling (`L102–103`, `L518` exception edge case) |
| **Priority** | `CONDITIONAL EDGE CASE` *(NOT routine T0; subject to unresolved `v1.0` vs `beta` conflict `GAP-02`)* |
| **Original Microsoft API** | `PATCH /users/{id}/onPremisesSyncBehavior` *(API ref exists **only in `graph-rest-beta`**; conceptual how-to shows **`v1.0`**!)* |
| **API version** | **`beta` (official REST reference) / `v1.0` (unreconciled conceptual doc conflict — `GAP-02`)** |
| **HTTP method** | `PATCH` |
| **Inputs** | `{userId}`, Header `Content-Type: application/json`, Body: `{"isCloudManaged": true}` |
| **Outputs** | `204 No Content` (`GET .../onPremisesSyncBehavior` returns `isCloudManaged: true`) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `User-OnPremisesSyncBehavior.ReadWrite.All` (Delegated: **Hybrid Identity Administrator**) |
| **Dependencies** | Hybrid user verified (`onPremisesSyncEnabled === true`), explicit policy approval, `GAP-02` endpoint check against tenant |
| **Execution sequence** | Conditional Post-T0 / Exception path (never part of default T0 containment) |
| **State transition** | `onPremisesSyncEnabled: true (AD-Mastered) -> isCloudManaged: true (Cloud-Mastered)` *(rollback requires `beta` `onPremisesSynchronization` hard-match block)* |
| **Side effects** | Stops AD Connect synchronization overwrites on user attributes permanently unless explicitly rolled back |
| **Error conditions** | `400 Bad Request` / `404` if `/v1.0/` route unavailable in tenant, `403 Forbidden`, `409`/`429`/`503` |
| **Verification** | `GET .../onPremisesSyncBehavior` (`isCloudManaged === true`) + `ENTRA-ACT-06` confirms `accountEnabled` persists `false` |
| **AutomationEdge mechanism** | Proposed logical operation via **`Advanced REST Client`** (`PATCH`) — *no native AE step; unverified in live tenant (`GAP-02`)* |
| **Evidence** | Microsoft Learn `onpremisessyncbehavior-update` (`graph-rest-beta`), `how-to-user-source-of-authority-configure`; SupportFlo `L102–103` |
| **Confidence** | `PARTIALLY VERIFIED` (`v1.0` vs `beta` API version discrepancy) / `ENV-UNVERIFIED` |
| **Open questions** | `GAP-02` target tenant endpoint availability on `v1.0` vs `beta`. |

---

#### `ENTRA-ACT-24` — Soft-Delete or Restore Cloud User (`S4` Policy-Gated Lifecycle)
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-24` |
| **Action name** | Soft-Delete (`DELETE /users`) or Restore Within 30 Days (`/directory/deletedItems/{id}/restore`) |
| **Business purpose** | Execute guarded post-retention account deletion (`Retention expiry` `L242`) or authorized rollback restoration on exit cancellation/rehire (`T30` cancellation/rehire check). |
| **SupportFlo activity** | Retention expiry (`L242`), cancellation/rollback (`L1105`), Guarded Tier **`S4`** (`L534`, `L1205` `allow_unapproved_data_deletion: false`), Legal Hold gate (`43, 50`) |
| **Priority** | `S4 POLICY-GATED` *(Deny by default at `T0`; strictly gated behind preservation/legal hold clearance & `S4` approval)* |
| **Original Microsoft API** | Soft-Delete: `DELETE /users/{id \| upn}`<br>Restore (<30d): `POST /directory/deletedItems/{id}/restore` |
| **API version** | `v1.0` |
| **HTTP method** | `DELETE` / `POST` |
| **Inputs** | `{id}`; Restore optional JSON `{"autoReconcileProxyConflict": true, "newUserPrincipalName": "..."}` |
| **Outputs** | Delete: `204 No Content`; Restore: `200 OK` + `user` JSON |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **Delete**: `User.ReadWrite.All` (+ higher privileged role if target holds admin roles per `GAP-08`)<br>**Restore**: `User.DeleteRestore.All` |
| **Dependencies** | Legal hold check (`Activities 43, 50`) clear; explicit `S4` approval (`L534`); privileged roles revoked (`ACT-09..11`); hybrid check (`onPremisesSyncEnabled === false` or AD already deprovisioned!) |
| **Execution sequence** | Post-retention / Rollback exception ONLY (NEVER T0) |
| **State transition** | `Disabled Cloud User -> SoftDeleted (30d)` OR `SoftDeleted -> Active/Disabled Restored User` *(permanent purge irreversible & may hit Protected Action `microsoft.directory/deletedItems/delete`)* |
| **Side effects** | **Hybrid Resurrection**: Deleting `onPremisesSyncEnabled=true` user in Entra recovers on next Entra Connect cycle if AD remains active! **Restore Over-Allocation**: Restoring recovers licenses even when tenant pool is over-allocated (`users-restore`). |
| **Error conditions** | `403 Forbidden` (target holds privileged roles without higher app role; or Protected Action CA step-up on hard delete), `404` (>30d permanently purged), `409` proxy conflict on restore |
| **Verification** | Check `ENTRA-ACT-01` & `ENTRA-ACT-03` (`/users` vs `/directory/deletedItems/microsoft.graph.user`) |
| **AutomationEdge mechanism** | Proposed **`Advanced REST Client`** (`DELETE`/`POST`) — *Installed `Office365-11.5-R4.7` has `Office 365: Delete User` (doc permission typo `Group.ReadWrite.All`, absent on Agents, lacks restore step)* |
| **Evidence** | Microsoft Learn `user-delete`, `directory-deleteditems-restore`, `how-to-create-delete-users`, `users-restore`, `protected-actions-overview`; SupportFlo `L242`, `L508`, `L534`, `L1105`, `L1205` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | `GAP-08` minimum app role for admin deletion (mitigated by revoking roles first). |

---

#### `ENTRA-ACT-25` — Query Directory Audit Trail & Sign-In Telemetry for Verification & 24h/7d/30d Reconciliation
| Field | Specification |
| :--- | :--- |
| **Action ID** | `ENTRA-ACT-25` |
| **Action name** | Collect Directory Audit Events & Post-T0 Sign-In Telemetry |
| **Business purpose** | Capture immutable change audit evidence (`directoryAudits`) supporting clearance reports (`Activity 86`) and detect post-T0 residual token or re-compromise sign-in attempts (`signIns`) during `24h`, `7d`, and `30d` reconciliation. |
| **SupportFlo activity** | Activities `65`, `79`, `86`, `88`, `89`, `90` (*Verification, Clearance Evidence, 24h/7d/30d Reconciliation*), L963 |
| **Priority** | `CONFIRMED P0 CORE` (Tier `S0` read; *Note: `signIns` requires Entra ID P1/P2 in real tenants*) |
| **Original Microsoft API** | `GET /auditLogs/directoryAudits?$filter=activityDateTime ge {T_start} and targetResources/any(t: t/id eq '{userId}')`<br>+ `GET /auditLogs/signIns?$filter=createdDateTime ge {T_revoked} and userId eq '{userId}'&$top=100` |
| **API version** | `v1.0` |
| **HTTP method** | `GET` |
| **Inputs** | Time-bounded `$filter` (`eq`, `ge`, `le`, `startswith`), `$top` (up to `1000` on `signIns`), `$orderby`, `@odata.nextLink` / `$skiptoken` |
| **Outputs** | `200 OK` collections of `directoryAudit` (`activityDisplayName`, `correlationId`, `result`, `initiatedBy`) and `signIn` (`createdDateTime`, `status.errorCode`, `userPrincipalName`, `appDisplayName`) |
| **Authentication** | OAuth 2.0 Bearer Token |
| **Permissions** | **App & Delegated**: `AuditLog.Read.All` (Delegated roles: Reports Reader, Security Reader, Security Admin; `signIns` also allows Global Reader, Security Operator). **CA Policy Visibility**: `appliedConditionalAccessPolicies` omitted unless app/user ALSO holds `Policy.Read.All` / `Policy.Read.ConditionalAccess`. |
| **Dependencies** | `ENTRA-ACT-01` (`userId`) & `T0` execution timestamps |
| **Execution sequence** | Step `10–11` (evidence recording) and Step `12` (`24h/7d/30d` scheduled reconciliation) |
| **State transition** | Read-only telemetry & immutable audit logging (flags residual sign-ins or unexpected admin re-enable/recreate events) |
| **Side effects** | **`signIns` License Gate**: Requires **Entra ID P1 or P2**. **Guest UPN Quirk**: `signIns.userPrincipalName` stores lowercase home/external address rather than `#EXT#` (filter by `userId` instead!). Does **not** substitute for direct state verification (`ACT-06`, `ACT-12`, `ACT-15`)! |
| **Error conditions** | `400 Bad Request` (missing time-range / unsupported filter -> timeout), `403` (missing `AuditLog.Read.All` or P1/P2 license on `signIns`), `429`/`503` |
| **Verification** | Correlate `correlationId` / `activityDateTime >= T0` with independent current-state read-backs (`ACT-06`, `ACT-12`, `ACT-15`) |
| **AutomationEdge mechanism** | Proposed logical operations via **`Advanced REST Client`** (`GET`, URL-encoded `$filter`) + `JSON Input` — *no native AE audit step exists (`VERIFIED (ENV)`); live execution `UNVERIFIED`* |
| **Evidence** | Microsoft Learn `directoryaudit-list`, `signin-list`, `resources/directoryaudit`, `resources/signin`, `concept-audit-logs`, `concept-sign-ins`; SupportFlo `L241`, `L333`, `L357`, `L364–368` |
| **Confidence** | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` / `ENV-UNVERIFIED` |
| **Open questions** | Confirm synthetic P1/P2 telemetry generation for delayed propagation & post-exit sign-in attempt simulation fixtures (`L876`). |

---

## 3. Out-of-Scope Capabilities (`NOT APPLICABLE` to Entra P0)

| Boundary ID | Platform / Endpoint Area | Reason Marked `NOT APPLICABLE` | Cross-Reference |
| :--- | :--- | :--- | :--- |
| **`ENTRA-OOS-01`** | Tenant-wide `PATCH /policies/authenticationMethodsPolicy` & `CrossTenantAccessPolicy` | Global tenant security posture settings; must never be altered per exiting employee. | KB Sections 9.3, 10.2 |
| **`ENTRA-OOS-02`** | `POST /invitations`, App Registration (`POST /applications`), Credential/Secret Rotation, `TokenLifetimePolicy` CRUD | App onboarding / tenant infrastructure setup, not employee offboarding. | KB Sections 2.2, 2.3, 10.2 |
| **`ENTRA-OOS-03`** | Entitlement Management (`/roleManagement/entitlementManagement/...`), Access Reviews, Lifecycle Workflows, `beta` PIM Security Alerts | IGA / preview telemetry outside P0 containment scope (`GAP-11`). | KB Sections 6.1, 7.1, `GAP-11` |
| **`ENTRA-OOS-04`** | M365 Mailboxes, OneDrive, Teams, M365 License Reclamation (`Activity 84`) & Purview Litigation Holds (`Activities 43, 50`) | Owned by independent **M365** (`L104`) and **Purview** (`L105`) simulator profiles (`GAP-09`). | SupportFlo `L104–105`, `GAP-09` |
| **`ENTRA-OOS-05`** | Intune Managed Device Lock/Retire/Wipe (`Activity 63`) & On-Prem AD (`Activity 52`) | Owned by independent **Intune** (`L110`) and **Active Directory** (`L102`) adapters/profiles (`GAP-12`). | SupportFlo `L102`, `L110`, `GAP-12` |

---

## 4. Proposed Dependency-Aware Execution Sequence & Workflow Analysis (`Section 15`)

### 4.1 12-Step Offboarding Workflow Sequence

Following SupportFlo architecture rules (`L504–514`: **security containment NEVER waits for manager handover, asset pickup, or finance clearance**):

1. **Validate Authorised Offboarding Event** (`HR / SupportFlo Policy Gate`, `Activities 01–06`, `51`): Verify latest Workday approved exit event, matching `employment_id`, concurrent employment / rehire status, and version.
2. **Resolve Employee & Cloud Identity** (`ENTRA-ACT-01`, `ACT-02`, `Activities 09–10`): Resolve primary cloud user ID/UPN, enumerate candidate/secondary aliases, and exclude decoys (`EMP-10483`).
3. **Validate Ownership, Member/Guest Classification & Hybrid Flag** (`ENTRA-ACT-01`, `ACT-02`, `ACT-03`): Classify `userType` (`Member` vs `Guest`), record `onPremisesSyncEnabled` (`true`/`false`), and inspect `/directory/deletedItems/microsoft.graph.user` if missing.
4. **Discover Privileged Roles, PIM Eligibility, MFA Factors & Candidates** (`ENTRA-ACT-07`, `ACT-08`, `ACT-13`, + candidate `ACT-19`/`21`): Enumerate direct standing assignments, active/activated PIM schedule instances, eligible PIM schedules, registered MFA methods (`#phone`, Authenticator, FIDO2, OATH, Email, WHfB, TAP, Platform Credential), and (if confirmed) cloud groups / `appRoleAssignments`.
5. **Identify Associated Guest Identities & Grants** (`ENTRA-ACT-16`, `Activity 19`): Discover scoped `#EXT#` guest accounts / resource-tenant grants linked to the offboarded employee/engagement.
6. **Revalidate Approved Effective Time (`T0`)** (`Activity 51`, Rule `L507`): Pause until approved effective time `T0` arrives (preventing premature lockout). Re-verify no HR cancellation/date shift occurred.
7. **Execute Approved `T0` Security Containment (`S2`)** (`ENTRA-ACT-04`, `ACT-05` — **Non-Blocking Parallel Track**):
   - Execute `PATCH /users/{id}` `{"accountEnabled": false}` (`ACT-04`).
   - Execute `POST /users/{id}/revokeSignInSessions` (`ACT-05`).
   - *(Workflow Retry/Error Handling)*: Apply bounded exponential/fixed retries (`429`, `503`, `409`) observing `Retry-After` headers where parsed via `JsonInput`; trap unhandled exceptions in `Try`/`Catch`. Note explicitly in state record: propagation takes a few minutes and **non-CAE access tokens survive up to `60–90` min**.
8. **Execute Separately Authorised Role, MFA & Candidate Cleanup (`S2`/`S3`)** (`ENTRA-ACT-09`, `10`, `11`, `14`, + candidate `20`/`22`):
   - Revoke active/activated PIM directory roles (`adminRemove` `ACT-10`), direct standing assignments (`ACT-09`), and eligible PIM directory role schedules (`adminRemove` `ACT-11`).
   - Delete policy-authorised employee MFA factors (`ACT-14`), obeying Microsoft's `PATCH mobile -> DELETE alternateMobile` or offboarding `alternateMobile`-before-`mobile` rules and catching documented default Azure MFA phone deletion refusal cleanly (`DEC-02`, `GAP-06` -> log policy exception, never fabricate completion!).
   - *(If confirmed in P0)*: Remove cloud group memberships (`/$ref`) / transfer sole ownership (`ACT-20` with `S3` successor approval without delaying Step `7`), and remove direct SaaS `appRoleAssignments` via `/servicePrincipals/{id}/appRoleAssignedTo/{id}` (`ACT-22`).
9. **Execute Guest Access Containment** (`ENTRA-ACT-17`, conditional `S4` `ACT-18`, `Activity 64`): Disable scoped guest accounts non-destructively (`accountEnabled=false`, `%23`-encoded `#EXT#` UPN); do **not** claim `revokeSignInSessions` revoked external home-tenant sessions; track external owner sign-off where applicable. Enforce `S4` deny-by-default before any `DELETE /users/{guest}` (`ACT-18`).
10. **Perform Independent Post-Action Verification** (`ENTRA-ACT-06`, `ACT-12`, `ACT-15`, `ACT-25`, `Activities 65, 79`): After bounded propagation wait/retry, read back actual live directory objects directly (`accountEnabled == false`, `signInSessionsValidFromDateTime >= T0`, zero active/eligible PIM role instances, zero unauthorized MFA methods) and collect `directoryAudits` correlation IDs.
11. **Classify & Persist Outcomes (`Activity 80–83`)**: Classify every target cleanly as `VERIFIED`, `PARTIAL`, `FAILED`, or `UNKNOWN` (`L1132` — e.g., record `GAP-06` default MFA phone lock or delayed propagation timeout honestly as an exception with owner & SLA in ServiceNow `Activity 83`, never fabricating 100% completion).
12. **Execute 24-Hour, 7-Day & 30-Day Reconciliation (`ENTRA-ACT-02`, `03`, `06`, `12`, `15`, `25`, `Activities 88–90`, `L963`)**: Re-query active users, deleted items, roles/eligibilities, and `auditLogs/signIns` telemetry to detect **hybrid sync re-enable/resurrection**, **recreated accounts**, unauthorized role re-assignments, or post-T0 residual authentication anomalies.

### 4.2 End-to-End Dependency & Containment Workflow Diagram

```mermaid
flowchart TD
    S1["1. Validate HR Exit Event & Employment (Activities 01-06)"] --> S2["2. Resolve User & Correlate Aliases (ENTRA-ACT-01, ACT-02)"]
    S2 --> S3["3. Classify Member/Guest & Hybrid Sync Flag (ACT-01..03)"]
    S3 --> S4["4. Discover Direct Roles, Active/Eligible PIM, MFA Factors & Candidates (ACT-07, 08, 13, 19, 21)"]
    S3 --> S5["5. Identify Guest Identities & Grants (ACT-16)"]
    S4 --> S6{"6. Approved T0 Reached & Valid? (Activity 51)"}
    S5 --> S6
    S6 -->|"Wait / Cancelled"| S1
    S6 -->|"T0 Approved (Non-Blocking to Handover/Assets)"| S7["7. T0 Containment: Block Sign-In & Revoke Sessions (ENTRA-ACT-04, ACT-05)"]
    S7 -->|"Retry 429/503/409 + Propagation Note (non-CAE 60-90m)"| S8["8. Revoke Direct/PIM Roles & Grants (ACT-09..11) + Policy MFA Delete (ACT-14) + Candidate Groups/AppRoles (ACT-20, 22)"]
    S7 --> S9["9. Guest Non-Destructive Containment (ENTRA-ACT-17) / Guarded S4 Only (ACT-18, 24)"]
    S8 --> S10["10. Independent State Read-Back & Audit Log Capture (ACT-06, 12, 15, 25)"]
    S9 --> S10
    S10 --> S11{"11. Outcome Evaluation (Activities 80-83)"}
    S11 -->|"Verified"| S12["12. Reconcile at 24h, 7d & 30d (ACT-02, 03, 06, 12, 25: Check Sync Resurrection / Recreated User)"]
    S11 -->|"Default Phone Lock (GAP-06) / Timeout / Partial"| EXC["Record Explicit Exception & Escalate Owner/SLA (Never Fabricate Completion)"]
    EXC --> S12
```
