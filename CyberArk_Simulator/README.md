# CyberArk PAM Simulator (SupportFlo offboarding demo)

A local stand-in for **CyberArk Privileged Access Manager** for the SupportFlo employee-offboarding demo (design doc §4,
§7 activities 13/56/60/61, §8.3, §10.1-10.2, §11.1 `pam.rotate_shared_secret`, §15.2, T19). It models only what the real
PAM REST API supports: PVWA v2 (`/PasswordVault/API/...`), the legacy PIMServices Applications API, the Central
Credential Provider (`/AIMWebService/api/Accounts`) and PSM live sessions and recordings.

**Synthetic data only.** No CyberArk product is called. No real secret exists: every retrieval returns a placeholder
`SIMULATED-SECRET-v<n>`.

- Port **8070**. Portal: <http://127.0.0.1:8070/ui> (user `pam.admin`, password `UI_DEMO_PASSWORD`, default `DemoPass!2026`).
- OpenAPI: <http://127.0.0.1:8070/docs>.
- Stack: FastAPI + SQLAlchemy + SQLite (`DATABASE_URL`, default `./data/cyberark_sim.db`, `/data/cyberark_sim.db` in Docker).

## Run

```bat
start_simulator.bat                 :: local (creates .venv with py -3.11 on first run)
docker compose up -d --build        :: container cyberark-sim on network supportflo-demo (must exist)
.venv\Scripts\python -m pytest -q   :: tests (fresh temp DB per test)
```

Configuration (`.env`, see `.env.example`): `SIM_SHARED_DEMO_TOKEN`, `CYBERARK_ADMIN_KEY`, `UI_DEMO_PASSWORD`,
`UI_SESSION_SECRET`, `SVC_SUPPORTFLO_PASSWORD`, `CPM_CYCLE_SECONDS` (default 3), `SIM_TOKEN_TTL_SECONDS`.

## Authentication

- `POST /PasswordVault/API/auth/CyberArk/Logon` `{"username","password"}` returns the session token as a JSON string.
  Users that can log on: `pam.admin` (`UI_DEMO_PASSWORD`) and `svc-supportflo` (`SVC_SUPPORTFLO_PASSWORD`). LDAP users
  cannot log on to the simulator.
- Send it as `Authorization: <token>` (raw, like PVWA). `Bearer <token>` is also accepted.
- The shared demo token `SIM_SHARED_DEMO_TOKEN` (at least 24 characters) acts as vault user **svc-supportflo**.
- `POST /PasswordVault/API/Auth/Logoff`.
- Missing or invalid token: `401 {"ErrorCode":"PASWS006E","ErrorMessage":...,"request_id":...}`.
- Every error body is `{"ErrorCode","ErrorMessage","request_id"}`. Every response has `X-Request-Id`.
- Optional `X-SupportFlo-Case-Id` header (simulator-only) is written to the simulator audit log.

Permissions are enforced the CyberArk way: vault authorizations for user management (`AuditUsers`, `AddUpdateUsers`)
and **safe member permissions** (direct, or inherited through a group) for everything in a safe. `svc-supportflo` is a
direct member of all four safes with `listAccounts, viewSafeMembers, manageSafeMembers,
initiateCPMAccountManagementOperations, viewAuditLog, accessWithoutConfirmation`. It has **no** `retrieveAccounts`.
`pam.admin` and `Administrator` belong to the `Vault Admins` group, which has full permissions on every safe.

## Endpoints

### PVWA v2 (`/PasswordVault/API`)
| Method and path | Notes |
|---|---|
| `GET /Users?search=&ExtendedDetails=true` | `{"Users":[...],"Total"}`. Search matches username, first and last name. `ExtendedDetails` adds `userDN`, `groupsMembership`, `vaultAuthorization` |
| `GET /Users/{id}` | adds `distinguishedName`, `lastSuccessfulLoginDate`, `vaultAuthorization` |
| `POST /Users/{id}/disable`, `/enable` | 200 with the user object. Repeating it still returns 200 |
| `POST /Users/{id}/Activate` | clears `suspended` only |
| `DELETE /Users/{id}` | **403 `SIM_POLICY_BLOCKED`** (design S4). The real API supports deletion |
| `GET /UserGroups?search=&includeMembers=true` | `{"value":[{id, groupName, groupType, members[]}],"count"}` |
| `GET /Safes`, `GET /Safes/{safeUrlId}` | `{"value":[...],"count"}`. Only safes the caller is a member of |
| `GET /Safes/{id}/Members?filter=` | `memberType eq user\|group`, `includePredefinedUsers eq true` (predefined members are hidden by default, as in PVWA) |
| `GET /Safes/{id}/Members/{memberName}` | one member |
| `POST /Safes/{id}/Members` | 201 |
| `PUT /Safes/{id}/Members/{memberName}` | merges `permissions` |
| `DELETE /Safes/{id}/Members/{memberName}` | 204. Non-member: 404 `SFWS0007`. Predefined member: 400 `SIM_PREDEFINED_MEMBER` |
| `GET /Accounts?search=&filter=safeName eq X&offset=&limit=` | `{"value":[account],"count"}` |
| `GET /Accounts/{id}` | `secretManagement.status`: `succeeded` \| `inProcess` \| `failed`. Times are epoch seconds |
| `POST /Accounts/{id}/Change` \| `/Verify` \| `/Reconcile` | 200, empty body. Only flags the account (`status=inProcess`) |
| `POST /Accounts/{id}/Password/Retrieve` `{"reason"}` | JSON string `SIMULATED-SECRET-v<n>`. Needs `retrieveAccounts`. Records an Activity |
| `GET /Accounts/{id}/Activities` | `{"Activities":[{Date, User, Action, ActionID, ClientID, Alert, Reason, MoreInfo}]}`, newest first |
| `GET /Accounts/{id}/dependentAccounts`, `GET /dependentAccounts?MasterAccountId=` | `{"dependentAccounts":[...],"count"}` |
| `GET /LiveSessions?Search=`, `GET /LiveSessions/{id}` | `{"LiveSessions":[...],"Total"}` (live only) |
| `POST /LiveSessions/{id}/Terminate` | 200. Creates a Recording. Ended session: 400 `SIM_SESSION_NOT_LIVE` |
| `GET /Recordings?Search=` | `{"Recordings":[...],"Total"}` |

### Legacy Applications (`/PasswordVault/WebServices/PIMServices.svc`)
`GET /Applications` → `{"application":[...]}`; `GET /Applications/{AppID}` → `{"application":{...}}`;
`GET /Applications/{AppID}/Authentications` → `{"authentication":[{AppID, AuthType, AuthValue, authID}]}`.

### Central Credential Provider
`GET /AIMWebService/api/Accounts?AppID=&Safe=&Object=<account name>`. There is no Authorization header. The header
`X-Sim-Client-Address` stands in for the caller's source IP. Returns 200 `{Content, UserName, Address, Safe, Folder,
Name, PolicyID, DeviceType, PasswordChangeInProcess}` when the AppID exists, is enabled, has `retrieveAccounts` on the
safe and the address matches a `machineAddress` authentication. Otherwise it returns 403 `APPAP008E`. An unknown object
returns 404 `APPAP004E`. CCP error bodies carry both `ErrorMessage` and the real CCP field `ErrorMsg`. Each success adds
an Activity "Retrieve password" with `User=<AppID>`.

### Simulator-only routes (not CyberArk API)
| Route | Auth | Purpose |
|---|---|---|
| `GET /health`, `GET /ready` | none | health |
| `GET /_sim/audit?case_id=` | runtime token | simulator audit rows `{at, actor, action, target, result, case_id, before, after, request_id, detail}` |
| `POST /_admin/reset` | `X-Admin-Key` | reseed |
| `GET/POST/DELETE /_admin/faults` | `X-Admin-Key` | fault rules `{operation, mode, occurrence, target_id}` |
| `POST /_admin/cpm/run-cycle` | `X-Admin-Key` | complete every pending CPM operation now |
| `GET/PUT /_admin/scenario` | `X-Admin-Key` | `{unknown_consumer: bool, cpm_cycle_seconds: int}` |
| `/_ui/*` | portal cookie | portal back end. Actions use the same service functions and are audited as `portal:<user>` |

## Asynchronous CPM

Change, Verify and Reconcile set `status="inProcess"` and queue a CPM operation. It completes `cpm_cycle_seconds`
later, on the next request of any kind (advance-on-read), or at once through `POST /_admin/cpm/run-cycle`. On
completion: `status="succeeded"`, `lastModifiedTime` = completion time, and the internal secret version goes up by 1.
For Change and Reconcile, every dependent account is updated as well. Verify only sets `lastVerifiedTime`.

## Seed (deterministic; reset restores it)

- **Vault users:** Administrator (built-in), svc-supportflo (integration), pam.admin, LDAP users `rmehta`
  (`CN=Rahul Mehta,OU=Users,OU=IT Operations,DC=contoso,DC=sim`), `rmehta-admin` (`...OU=Admin Accounts,OU=Tier1...`),
  `rmehta2` (Finance, **decoy**), `adesai`, `pnair`. Component users PasswordManager, PSMApp_srv and PSMGw_srv.
- **Groups:** `ITOps-PAM-Users` (Directory group mapped from AD `GG-IT-Operations`; members rmehta, adesai, pnair) and
  `Vault Admins`.
- **Applications:** APP-Monitoring-Nagios (10.10.20.11), APP-AE-WF77-ProdMonitor (AutomationEdge WF-77, 10.10.20.15),
  APP-Finance-Reporting (10.20.5.40, decoy side).
- **Safes and accounts:**
  1. `ITOps-Monitoring-Shared`: `svc-monitoring` (id `21_5`, WinDomain). Members: rmehta (use/retrieve/list), adesai
     (list/use), both monitoring AppIDs (retrieve/list), Vault Admins, svc-supportflo and predefined members.
     Dependents: `31_1` WinService MonitoringAgentSvc on srv-mon-01 and `31_2` WinScheduledTask NightlyHealthCheck on
     srv-mon-02. Activities: daily retrievals by both AppIDs, rmehta "Retrieve password" 3 days ago, CPM verify.
  2. `Tier1-Admin-rmehta`: `rmehta-admin` (id `22_3`, `platformAccountProperties.Owner="EMP-10482"`). Member: rmehta.
  3. `ITOps-Windows-Servers`: `Administrator` on srv-mon-01 (`23_1`) and srv-mon-02 (`23_2`), WinServerLocal.
     Members: rmehta (direct) **and** group ITOps-PAM-Users.
  4. `Finance-Shared` (**decoy**): `svc-fin-reporting` (`24_1`). Members: rmehta2 and APP-Finance-Reporting.
- **PSM:** live session `psm-7f3a91` (rmehta, PSM-RDP, Administrator@srv-mon-01, started 25 minutes before seed time).
  Decoy live session `psm-5c2e04` (rmehta2). Two historic recordings.

## Scenario and faults

- `unknown_consumer=true` adds a "Retrieve password" Activity on `svc-monitoring` from 2 hours ago by
  `APP-LEGACY-REPORTING` (client 10.10.30.77). That AppID is neither a registered application nor a safe member. Read it
  as an AppID that was later deleted while its retrievals stay in the account history. The caller must treat it as an
  unattributed consumer and block rotation (T19). Setting it to false removes the Activity.
- Fault operations: `disable_user`, `remove_member`, `change`, `terminate_session`, `ccp_retrieve`. The `target_id`
  matches the username, user id, `safe/member`, member name, account id, session id or AppID.
- Fault modes:
  - `HTTP_503`
  - `HTTP_429` (sends `Retry-After: 5`)
  - `PERMISSION_DENIED` (403 `SIM_PERMISSION_DENIED`)
  - `TIMEOUT_AFTER_MUTATION` (the change is applied, then 504 `SIM_TIMEOUT_AFTER_MUTATION`)
  - `SUCCESS_NO_MUTATION` (returns 200 or 204 and changes nothing)
  - `CPM_CHANGE_FAILED` (`change` only: the CPM finishes with `status=failed` and `secretManagement.CPMErrorDetails`)
  - `DEPENDENT_UPDATE_FAILED` (`change` only: the master succeeds and the last dependent ends `failed`)

  Unknown modes or operations get 422. Each rule fires once, on its `occurrence`-th matching call.

## Real-product basis

Each endpoint was checked against the CyberArk PAM Self-Hosted REST API documentation (docs.cyberark.com). The check
used the official page titles and excerpts plus the psPAS command reference (`Get-PASUser`, `Disable-PASUser`/
`Enable-PASUser`, `Get-PASSafe`, `Get-PASSafeMember`, `Add/Set/Remove-PASSafeMember`, `Get-PASAccount`,
`Invoke-PASCPMOperation`, `Get-PASAccountPassword`, `Get-PASAccountActivity`, `Get-PASDependentAccount`,
`Get-PASApplication`, `Get-PASApplicationAuthenticationMethod`, `Get-PASPSMSession`, `Stop-PASPSMSession`,
`Get-PASPSMRecording`). It was not tested against a live Vault.

| Simulator endpoint | Real CyberArk API it mirrors |
|---|---|
| `POST /API/auth/CyberArk/Logon`, `/API/Auth/Logoff` | PVWA v2 Logon (CyberArk authentication) / Logoff |
| `GET /API/Users`, `/API/Users/{id}` | Get users / Get user details |
| `POST /API/Users/{id}/disable` \| `enable` | Disable user / Enable user (PVWA 12.6+) |
| `POST /API/Users/{id}/Activate` | Activate user (unsuspend) |
| `DELETE /API/Users/{id}` | Delete user (blocked here by demo policy) |
| `GET /API/UserGroups` | Get groups |
| `GET /API/Safes[/{id}]` | Get all Safes / Get Safe details (Gen2) |
| `GET/POST/PUT/DELETE /API/Safes/{id}/Members[/{name}]` | List / Add / Update / Delete Safe member (Gen2) |
| `GET /API/Accounts[/{id}]` | Get accounts / Get account details (v10+) |
| `POST /API/Accounts/{id}/Change\|Verify\|Reconcile` | Change credentials immediately / Verify / Reconcile (flags the CPM) |
| `POST /API/Accounts/{id}/Password/Retrieve` | Retrieve password |
| `GET /API/Accounts/{id}/Activities` | Get account activity |
| `GET /API/Accounts/{id}/dependentAccounts`, `/API/dependentAccounts` | Get dependent accounts (usages) of a master account / all dependents |
| `GET /API/LiveSessions`, `POST /API/LiveSessions/{id}/Terminate` | PSM Get live sessions / Terminate live session |
| `GET /API/Recordings` | PSM Get recordings |
| `GET /WebServices/PIMServices.svc/Applications[...]` | Legacy List applications / application details / authentication methods |
| `GET /AIMWebService/api/Accounts` | Central Credential Provider REST GetPassword |

Simulator-assigned values: `ActionID` numbers, user, safe and account ids, and the `SIM_*` error codes. The real codes
for these cases vary by version and are not reproduced. The real codes used are `PASWS006E`, `ITATS004E`, `SFWS0007`,
`APPAP008E` and `APPAP004E`.

## Real-product limits / not modelled

- **No rotation approval in CyberArk.** Dual control (`requestsAuthorizationLevel1/2`) approves *access* requests, not
  password rotation. The S3 approval gate for shared-secret rotation belongs to SupportFlo, not this simulator.
- **Change is asynchronous.** Change, Verify and Reconcile only flag the account. Poll `secretManagement.status` and
  `lastModifiedTime`. A 200 from Change does not mean the password changed.
- **No "consumers of an account" endpoint.** Consumers come from safe members with `retrieveAccounts` (AppIDs and
  users), the Applications API, dependent accounts and Activities. The portal's `#consumers/<id>` view is a
  simulator-only composition of exactly those calls.
- **No built-in owner attribute.** `Owner` on `rmehta-admin` is a customer-defined platform property in
  `platformAccountProperties`.
- **Group-inherited access.** Deleting a direct member does not remove access through a vault or LDAP group
  (`ITOps-PAM-Users` on `ITOps-Windows-Servers`). The group is managed in AD.
- Disabling a vault user does not terminate existing PSM sessions.
- Predefined safe members cannot be removed.
- Not in this version: IncomingRequests / MyRequests (dual-control workflow), DiscoveredAccounts, account onboarding,
  platform management, LDAP logon, PSM suspend/resume, SAML/RADIUS authentication.
