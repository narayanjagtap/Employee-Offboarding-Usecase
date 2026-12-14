# AutomationEdge Integration & ARC 6.5-R4.7 Canonical Mapping Guide (`DEC-05`)

> **Governance Boundary (`DEC-05`)**: Live AutomationEdge workflow execution (`Integration A` & `Integration B`) remains **deferred to the integration stage (`AUTOMATIONEDGE_TEST_PENDING`)**. This guide maps the implemented canonical simulator APIs against the verified installed AutomationEdge baseline (`Process Studio 8.4.0/8.5.0`, `Runtime Agents 8.5.0 Build 12`, `Advanced REST Client 6.5-R4.7`, `OOTB-Plugin 13.3-R4.7`, `Utility 7.6-R4.7` from [ENTRA_AUTOMATIONEDGE_ENVIRONMENT_EVIDENCE.md](./ENTRA_AUTOMATIONEDGE_ENVIRONMENT_EVIDENCE.md)). Live AutomationEdge workflow execution has not yet been performed.

---

## 1. Installed Baseline Constraints (`ARC 6.5-R4.7`)
1. **No Native M365/AD/Azure Plugins on Runtime Agents**: All Entra simulator steps execute via `Advanced REST Client 6.5-R4.7` HTTP steps wrapped in `Try` / `Catch` error-handling hops.
2. **Isolated OAuth Token Acquisition (`DEC-01`)**: `ARC 6.5-R4.7` lacks shared cross-step OAuth token caching; workflows call `POST ${SIM_BASE_URL}/v1/oauth/token` (`grant_type=client_credentials`) once upstream, extract `access_token` (`simtok_...`) using `JSON Input`, and pass `Authorization: Bearer ${SIM_TOKEN}` into subsequent steps. Refresh cleanly when expired (`expires_in=3600`).
3. **URL Binding & RFC 3986 Encoding**: Construct full target URLs cleanly in `Modified Java Script Value` / formula steps (encoding `#` -> `%23` and spaces -> `%20` for `#EXT#` B2B guest UPNs before binding via **`Get URL from field?` (`urlField`)**).
4. **Pagination Cursor Loop**: Use explicit `Filter Rows` check on `next_cursor != null` and loop `GET /v1/apps/entra/accounts?cursor=${next_cursor}` cleanly without skipping pages.
5. **Retry & `Retry-After` Compliance**: `ARC 6.5-R4.7` built-in retry uses fixed `retryDelayMs` and ignores dynamic HTTP `Retry-After` headers. Wrap runtime steps in explicit `Filter Rows` on `ArcRespCode == 429 || ArcRespCode == 503` -> parse `Retry-After` header -> timed wait -> idempotent retry using the **identical `idempotency_key`**.
6. **60-Second Timeout & Unknown-Outcome Recovery**: Configure HTTP timeout `>= 60`s; on socket timeout / `504 UNKNOWN_OUTCOME`, immediately verify true target state using `GET /v1/apps/entra/accounts/{account_id}` or `GET /v1/operations/{operation_id}` before replaying.

---

## 2. Canonical Simulator Action Mapping (`18` Confirmed P0 Actions)

| Action ID | AutomationEdge Logical Step | HTTP Method & Canonical Route | Auth & Required Body Keys | Expected Success / Known Exception Behaviour |
|---|---|---|---|---|
| `ENTRA-ACT-01` | Resolve Account Detail | `GET /v1/apps/entra/accounts/{account_id}` | Bearer `entra.accounts.read` | `200 OK`; supports UUID & `%23EXT%23` UPN; returns `aliases`, `sign_in_allowed`, `sign_in_sessions_valid_from` |
| `ENTRA-ACT-02` | Correlate Accounts by Worker / Alias | `GET /v1/apps/entra/accounts?worker_id=...` | Bearer `entra.accounts.read` | `200 OK`; cursor pagination (`limit`/`next_cursor`); excludes `EMP-10483` decoy |
| `ENTRA-ACT-03` | Inspect Soft-Deleted Directory | `GET /v1/apps/entra/accounts?lifecycle_state=soft_deleted` | Bearer `entra.accounts.read` | `200 OK` within `30` scenario days; `403 CAPABILITY_DISABLED` if `deleted_account_read=false` |
| `ENTRA-ACT-04` | Block Cloud Sign-In | `POST /v1/apps/entra/accounts/{id}/disable` | Bearer `entra.accounts.disable` + `case_id`, `task_id`, `execution_id`, `idempotency_key`, `expected_owner`, `exit_authority_ref` | `200 COMPLETED` / `202 ACCEPTED` / `ALREADY_IN_DESIRED_STATE`; `409` on owner/worker mismatch |
| `ENTRA-ACT-05` | Revoke Supported Sessions | `POST /v1/apps/entra/accounts/{id}/revoke-sessions` | Bearer `entra.sessions.revoke` + `expected_owner` + §11.2 envelope | `200`/`202`; resets `sign_in_sessions_valid_from`; separates propagation lag, `60–90` min (`~75` min avg) non-CAE lifetime, and CAE long-lived tokens |
| `ENTRA-ACT-06` | Verify Containment & Watermark | `GET .../accounts/{id}` & `GET .../accounts/{id}/sessions` | Bearer `entra.accounts.read` | `200 OK`; `observable=false`, `live_sessions_status="unknown"`, `sessions=[]` (`DEC-06`) |
| `ENTRA-ACT-07` | List Standing & Active PIM Roles | `GET /v1/apps/entra/accounts/{id}/entitlements` | Bearer `entra.entitlements.read` | `200 OK` distinguishing `standing_directory_role` vs `active_pim_directory_role` |
| `ENTRA-ACT-08` | List Eligible PIM Roles | `GET .../entitlements?assignment_kind=eligible_pim_directory_role` | Bearer `entra.entitlements.read` | `200 OK`; `403 CAPABILITY_DISABLED` when `pim_directory_roles=false` (`DEC-03`) |
| `ENTRA-ACT-09` | Remove Direct Standing Role | `POST .../entitlements/{eid}/remove` | Bearer `entra.pim_roles.revoke` + §11.2 envelope | `200 COMPLETED`; refuses `Group`-inherited grants (`409 POLICY_BLOCKED`) |
| `ENTRA-ACT-10` | Remove Active PIM Role | `POST .../entitlements/{eid}/remove` | Bearer `entra.pim_roles.revoke` + §11.2 envelope (NO `scheduleInfo`) | `200 COMPLETED`; preserves `PARTIALLY VERIFIED` Graph wire limitation (`DEC-06`) |
| `ENTRA-ACT-11` | Remove Eligible PIM Role | `POST .../entitlements/{eid}/remove` | Bearer `entra.pim_roles.revoke` + §11.2 envelope | `200 COMPLETED` separately revoking JIT eligibility |
| `ENTRA-ACT-12` | Verify Privilege Cleanup | `GET /v1/apps/entra/accounts/{id}/entitlements` | Bearer `entra.entitlements.read` | `200 OK` confirming direct/active/eligible PIM grants absent |
| `ENTRA-ACT-13` | Discover MFA Factors | `GET /v1/apps/entra/accounts/{id}/auth-methods` | Bearer `entra.auth_methods.read` (**no query params**) | `200 OK`; omits `is_default_azure_mfa`; rejects query params `400 unsupported` |
| `ENTRA-ACT-14` | Patch / Remove MFA Methods | `PATCH .../auth-methods/{mid}` & `POST .../auth-methods/{mid}/remove` | Bearer `entra.auth_methods.delete` + `method_type` + §11.2 envelope | Enforces `alternateMobile`-before-`mobile`, `400 unsupported` (`password`/`external`/`qrCodePin`), and **`409 POLICY_BLOCKED DEFAULT_MFA_PHONE_PROTECTED` (`DEC-02`)** |
| `ENTRA-ACT-15` | Verify Remaining MFA Factors | `GET /v1/apps/entra/accounts/{id}/auth-methods` | Bearer `entra.auth_methods.read` | `200 OK`; confirms partial state + preserved exception without false green |
| `ENTRA-ACT-16` | Discover B2B Guests | `GET /v1/apps/entra/accounts?account_type=Guest&worker_id=...` | Bearer `entra.accounts.read` | `200 OK` correlating `#EXT#` B2B guest records |
| `ENTRA-ACT-17` | Contain B2B Guest Non-Destructively | `POST /v1/apps/entra/accounts/{guestId}/disable` | Bearer `entra.accounts.disable` + §11.2 envelope | `200`/`202`; blocks resource-tenant sign-in, keeps `lifecycle_state="active"`, leaves home tenant untouched |
| `ENTRA-ACT-25` | Query Audit & Sign-In Telemetry | `GET /v1/apps/entra/audit-events` & `GET .../accounts/{id}/sign-ins` | Bearer `entra.audit.read` / `entra.signins.read` | `200 OK`; `403 CAPABILITY_DISABLED` if toggle off (`DEC-03`); supports `+24h`/`+7d`/`+30d` reconciliation |
