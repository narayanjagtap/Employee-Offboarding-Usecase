# Active Directory Domain Services REST Simulator & Portal (v2.1)

A complete, self-contained Windows Active Directory Domain Controller (AD DC) simulator and real-time Web Management Portal. Designed for testing Identity & Access Management (IAM), Robotic Process Automation (RPA), AutomationEdge Process Studio workflows, and IT service desk automation without requiring a live domain controller.

---

## ⚡ Quick Start Options

### Option 1: 1-Click Launch on Windows (Recommended)
Simply double-click:
```cmd
start_simulator.bat
```
* **Auto-detects Python** and installs required dependencies (`flask`, `requests`) if missing.
* Starts the server on port `5000`.
* Automatically launches the Web Portal in your default web browser at **http://127.0.0.1:5000/**.

---

### Option 2: Run via Python (Cross-Platform: Windows / Linux / macOS)
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the simulator:
   ```bash
   python start.py
   ```
   *(Or run directly: `python ad_rest_server.py`)*
3. Open your browser at **http://127.0.0.1:5000/**.

---

### Option 3: Run with Google Antigravity / VS Code
1. Open this folder in **Antigravity** or **VS Code**.
2. **With Antigravity AI**: Simply prompt:
   > *"Start the AD simulator"*
   Antigravity will launch the server in the background and give you the live portal link.
3. **With VS Code / Antigravity Run & Debug**:
   * Press **`F5`** or go to the **Run & Debug** pane and select **"Start AD Simulator"**.
   * Or press `Ctrl+Shift+B` to trigger the build task.

---

## 🧪 Validating the Installation

A comprehensive automated test suite is included. Run:
```bash
python test_simulator.py
```
This tests all 11 endpoints (portal, listing users, lock/unlock, password reset, user creation with email, user deletion, and CORS preflight).

---

## 🌐 Web Management Portal Features

When the server is running, navigate to **http://127.0.0.1:5000/**:

* **Real-time Live Sync (2s)**: Polling updates user states immediately as external workflows modify accounts.
* **Easy Quick Create User**:
  * **Full Display Name**: Auto-suggests username and email.
  * **Username**: `sAMAccountName`.
  * **Email Address**: Custom domain support or auto-suggested `@bank.corp`.
  * **Employee ID**: Automatically assigns next sequential ID (e.g. `EP_108`, `EP_109`).
  * **1-Click Presets**: Random test employee, Locked branch staff, CSD specialist, Inspection auditor, Disabled ex-staff.
* **Live Search & Filter**: Filter by *All*, *Locked*, *Active*, or *Disabled*, or search across names, employee IDs, and emails.
* **Account Actions**:
  * 🔓 **Unlock**: Clears `badPwdCount` and resets `lockoutTime` to `0`.
  * 🔒 **Lock**: Simulates 5 failed logins and sets `is_locked=True`.
  * 🔑 **Reset Password**: Generates a secure temporary password and flags `pwdLastSet=0`.
  * ✏️ **Edit User**: Modal to modify display name, email, department, employee ID, and status flags.
  * 🗑️ **Delete Account**: Safe deletion directly from the table or from inside the edit modal.
* **Re-seed Default Accounts**: 1-click button to reset standard directory users back to factory state.

---

## 🔌 REST API Endpoints Reference

All endpoints support `http://127.0.0.1:5000/api/ad/...` and include complete CORS headers (`*`).

| Method | Endpoint | Description | Query / Body Parameters |
|---|---|---|---|
| `GET` | `/api/ad/users` | List all accounts in directory | None (sorted by `updated_at` desc) |
| `GET` | `/api/ad/user/<username>` | Retrieve details for a single account | Path: `username` or `employeeID` |
| `GET` | `/api/ad/next_emp_id` | Generate the next unique Employee ID | None (returns e.g. `EP_108`) |
| `GET`, `POST` | `/api/ad/is_user_exists` | Check if account exists | `?username=<name_or_empid>` |
| `GET`, `POST` | `/api/ad/is_account_locked` | Check if account is locked out | `?username=<name_or_empid>` |
| `GET`, `POST` | `/api/ad/is_account_disabled` | Check if account is disabled (UAC 514) | `?username=<name_or_empid>` |
| `GET`, `POST` | `/api/ad/unlock_account` | Unlock account and reset bad password count | `?username=<name_or_empid>` or JSON body |
| `GET`, `POST` | `/api/ad/lock_account` | Lock account for testing | `?username=<name_or_empid>` or JSON body |
| `GET`, `POST` | `/api/ad/reset_password` | Reset password and issue temp password | `?username=<name_or_empid>&temp_password=<optional>` |
| `POST` | `/api/ad/create_user` | Create new unified domain account | JSON: `username`, `displayName`, `mail`, `employeeID`, `department`, `is_locked` |
| `POST` | `/api/ad/update_user` | Update existing user properties | JSON: `username`, `displayName`, `mail`, `employeeID`, etc. |
| `GET`, `POST`, `DELETE` | `/api/ad/delete_user` | Delete user account from directory | `?username=<name_or_empid>` or JSON body |
| `GET`, `POST` | `/api/ad/reset_test_data` | Re-seed default demo accounts | None |

---

## 📁 Package Structure

```
ActiveDirectory_Simulator/
├── ad_rest_server.py          # Flask Web Portal and REST API server
├── ad_simulator.py            # Active Directory core engine and business logic
├── ad_directory.json          # Persistent JSON database (pre-seeded with 51 accounts)
├── requirements.txt           # Python dependencies (flask, requests)
├── start_simulator.bat        # 1-Click launcher for Windows
├── start_simulator.sh         # 1-Click launcher for Linux / macOS
├── start.py                   # Cross-platform Python launcher with auto-pip check
├── test_simulator.py          # Automated verification test suite (11 tests)
├── README.md                  # This documentation
├── .vscode/
│   ├── launch.json            # VS Code / Antigravity debug configurations
│   └── tasks.json             # Build task configuration
├── .antigravity/
│   └── instructions.md        # Antigravity assistant workspace guidance
└── .agent/
    └── rules/
        └── ad_simulator.md    # Antigravity workspace rule
```

---

## 💡 Notes for Moving to Another Machine

* **No fixed paths**: The simulator dynamically determines its root directory using `os.path.dirname(os.path.abspath(__file__))`. You can extract it anywhere.
* **Pre-seeded Accounts**: All accounts created earlier (`Harsh.Makadiya`, `hritik.sontakke`, `apoorva.giri`, and standard bank users) are included in `ad_directory.json`.
* **Port Availability**: If port `5000` is used by another service on the target machine, you can change `port=5000` on the last line of `ad_rest_server.py`.


---

## Offboarding (SupportFlo)

The simulator also plays the on-prem **Active Directory** role in the SupportFlo employee-offboarding demo
(Step 10 "Deactivate on-prem AD account"). Everything above keeps working unchanged.

### Demo data (domain `contoso.sim`)
Added to the default seed, applied idempotently to an existing `ad_directory.json` at startup, and re-created by
`/api/ad/reset_test_data` (which also clears the offboarding audit, Idempotency-Key store and faults).

| sAMAccountName | Who | Link to worker | Type | OU |
|---|---|---|---|---|
| `rmehta` | Rahul Mehta, rahul.mehta@contoso.sim, immutable id `imm-emp-10482-ad-guid==` | employeeID `EMP-10482` | PRIMARY | OU=Users,OU=IT Operations |
| `rmehta-admin` | Rahul Mehta (Admin) | owner_worker_id `EMP-10482` (PAM owner attribute, employeeID empty) | ADMIN | OU=Admin Accounts,OU=Tier1 |
| `rmehta2` | Rahul S. Mehta - **decoy**, never modified for EMP-10482 | employeeID `EMP-10483` | PRIMARY | OU=Users,OU=Finance |
| `adesai` | Anita Desai (manager) | `EMP-20001` | STANDARD | OU=Users,OU=IT Operations |
| `pnair` | Priya Nair (successor) | `EMP-20002` | STANDARD | OU=Users,OU=IT Operations |

Groups and OUs (incl. target `OU=Disabled Users,OU=Offboarding,DC=contoso,DC=sim`) plus the audit trail,
idempotency store and fault rules live in `ad_directory_offboarding_state.json` next to the user store
(user records stay in the flat `ad_directory.json`). Legacy `bank.corp` users get defaults when read
(`memberOf=["Domain Users"]`, `account_type=STANDARD`, `ou=CN=Users,DC=bank,DC=corp`).

### Canonical API (`/v1`, bearer token)
`Authorization: Bearer <SIM_SHARED_DEMO_TOKEN>` from `AD_Simulator/.env` (falls back to the process environment).
If the token is empty, `/v1` accepts any request. Wrong/missing token: `401 {"error":{"code":"InvalidAuthenticationToken"}}`.

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | `{"status":"UP","service":"Active Directory Simulator","port":5000}` (no auth) |
| GET | `/v1/ad/accounts?worker_id=EMP-10482` | Match by employeeID (`EMPLOYEE_ID`) or owner_worker_id (`PAM_OWNER_ATTRIBUTE`), never by name; `coverage: COMPLETE` |
| GET | `/v1/ad/accounts/{sam}` | Account read-back; 404 `{"result_code":"NOT_FOUND"}` |
| POST | `/v1/ad/accounts/{sam}/disable` | UAC 512 -> 514, description `Disabled by SupportFlo <case_id> (<exit_authority_ref>) on <utc>` |
| POST | `/v1/ad/accounts/{sam}/remove-groups` | Removes all but the primary group; `retained: [{"group":"Domain Users","reason":"PRIMARY_GROUP"}]` |
| POST | `/v1/ad/accounts/{sam}/move` | `target_ou` optional (default Disabled Users OU, must be a known OU else 400) |
| GET | `/v1/ad/audit?case_id=&target=` | Newest first: at, actor (`runtime`/`portal`), action, target, worker_id, before, after, result, case_id, idempotency_key, request_id |
| GET | `/v1/ad/groups`, `/v1/ad/ous` | Groups with computed members; known OUs |

Write body: `{"expected_worker_id": "EMP-10482" (required), "exit_authority_ref", "case_id", "execution_id"}` and optional
`Idempotency-Key` header. Results: `200 COMPLETED | ALREADY_IN_DESIRED_STATE`; `409 {"result_code":"CONFLICT","reason":"IDENTITY_MISMATCH"}`
when expected_worker_id matches neither employeeID nor owner_worker_id (no mutation, audited); `400` when it is missing.
A replayed Idempotency-Key returns the original status and body (header `Idempotent-Replayed: true`); only 200
results are stored, so a retry after a 503 executes. `case_id` falls back to the `OFF-xxxx-xxxx` prefix of the Idempotency-Key.

### Fault injection (demo admin, no auth)
`POST /api/ad/faults {"operation":"disable|remove_groups|move","mode":"HTTP_503|SUCCESS_NO_MUTATION","occurrence":1,"target":null}`,
`GET /api/ad/faults`, `DELETE /api/ad/faults`. Faults apply to `/v1` calls only (not portal buttons). `HTTP_503` returns 503
with no change; `SUCCESS_NO_MUTATION` returns `200 COMPLETED` with nothing changed (not audited, not cached), so only
the caller's read-back catches it.

### Portal views (hash routes)
| URL | View |
|---|---|
| `http://127.0.0.1:5000/` or `/#directory` | Existing Help Desk directory |
| `/#offboarding` | Offboarding accounts for the focus worker (UAC badge, type, worker link, decoy "same name, different worker", groups, OU/DN, description) with Disable / Remove groups / Move to Disabled OU buttons (actor `portal`, same identity check) |
| `/#user/<sam>` | Same view focused on one account with a full attribute panel |
| `/#audit`, `/#audit/<case_id>` | Audit trail, optionally pre-filtered to a case, before -> after diff |
| `/#faults` | Fault-injection panel |

Portal helper endpoints (no auth): `GET /api/ad/offboarding/accounts[?all=1]`,
`POST /api/ad/offboarding/accounts/<sam>/<disable|remove-groups|move>`, `GET /api/ad/offboarding/audit`.

### Additions (response metadata, LDAP faults, collisions, eligible groups, reconciliation)
All additive; existing fields, endpoints and seed data are unchanged.

- **Metadata.** Every `/v1` write response carries `observed_at` (UTC ISO) and echoes `execution_id` when the caller
  sent one (body `execution_id` or header `X-Execution-Id`; body wins). `GET /v1/ad/accounts/<sam>` adds `observed_at`,
  `request_id` and `worker_id` (employeeID, or owner_worker_id for admin accounts). Account views also expose
  `givenName`, `sn`, `whenCreated` and `recreated`.
- **Discovery classification.** Each item of `GET /v1/ad/accounts?worker_id=` has `match_status: CONFIRMED`,
  `actionable: true` and `match_method`. When the worker has confirmed accounts the response adds `name_collisions`:
  accounts whose givenName+sn or displayName matches but whose worker id differs (e.g. `rmehta2` / EMP-10483), tagged
  `match_status: AMBIGUOUS_NAME_ONLY`, `actionable: false`. They are never in `items`. (The verified-empty response
  for an unknown worker keeps its original three-field shape.)
- **Eligible-group removal.** `remove-groups` accepts optional `"parameters": {"groups": ["GG-VPN-Users",
  "CN=GG-ServiceNow-ITIL,OU=Groups,DC=contoso,DC=sim"]}` (CNs or DNs). Without it, all non-primary groups are removed
  as before. Responses add `removed_groups` and `retained_groups` (primary group plus anything not requested);
  `retained` gives reasons `PRIMARY_GROUP` / `NOT_REQUESTED`; requested groups the account is not in are listed in
  `not_member`. A non-list `parameters.groups` is `400 INVALID_GROUPS`.
- **Fault modes** (same operation / target / occurrence rules, `/v1` only, also in the portal dropdown):

  | mode | HTTP | result_code | LDAP | state |
  |---|---|---|---|---|
  | `HTTP_503` (existing) | 503 + Retry-After | RETRYABLE_ERROR | - | unchanged |
  | `SUCCESS_NO_MUTATION` (existing) | 200 | COMPLETED (lie) | - | unchanged |
  | `TIMEOUT_AFTER_MUTATION` | 504 | **UNKNOWN_OUTCOME** | 85 timeout (client side) | **changed and persisted**; Idempotency-Key replay returns the real 200, a re-run returns ALREADY_IN_DESIRED_STATE |
  | `PERMISSION_DENIED` | 403 | **PERMISSION_DENIED** | 50 insufficientAccessRights | unchanged |
  | `NOT_FOUND` | 404 | NOT_FOUND | 32 noSuchObject | unchanged |
  | `BUSY` | 503 + `Retry-After: 2` | RETRYABLE_ERROR | 51 busy | unchanged |

  Failure bodies carry `ldap: {resultCode, resultName, diagnosticMessage}` and `mutation_applied: false`; all are audited
  (`injected_fault`), none is stored for Idempotency-Key replay, so a retry executes.
- **Reconciliation test admin** (design 13.3 / T24; not part of `/v1`, never used by the runtime):
  `POST /api/ad/test/reenable/<sam>` clears the disable bit (the account stays in its current OU);
  `POST /api/ad/test/recreate/<sam>` recreates the account as a new object in its original OU with employeeID kept,
  `recreated: true`, `whenCreated` = now, a new source anchor and the provisioning-template groups (or body `groups`).
  Both write audit entries with actor `test-admin`; afterwards worker-id discovery finds the account and GET shows
  `enabled: true`. `reset_test_data` restores the seed. The portal offboarding rows have
  "Reconciliation test (test admin)" Re-enable / Recreate buttons.
- **Optional admin key.** If env `AD_ADMIN_KEY` is set at startup, `/api/ad/faults*`, `/api/ad/reset_test_data` and
  `/api/ad/test/*` require header `X-Admin-Key` (401 `AdminKeyRequired` otherwise). Unset = unchanged open behaviour.
  The key is never embedded in the portal page: when a protected call returns 401 the portal prompts the operator
  once and keeps the key in sessionStorage. `/v1`, the legacy `/api/ad/*` API and the portal page itself are not affected.

### Not modelled (real AD does not do this)
- **Async operations**: LDAP modifies are synchronous; there are no operation IDs or ACCEPTED/202 states.
- **Tenants**: AD has no tenant concept; no tenant checks.
- **Employment scope**: AD stores `employeeID` but knows nothing about employment status, exit dates or authority;
  that comes from HR. The simulator only revalidates `expected_worker_id` against employeeID / owner_worker_id.
- **VPN live-session termination**: disabling the account or removing `GG-VPN-Users` does not end an established
  VPN session; that is the VPN concentrator's job and is out of scope.
- **Badge / physical access**: not stored in AD here; out of scope.

### Tests
```bat
.venv\Scripts\python -m pytest -q                       :: all suites (test_offboarding*.py use a temp DB copy, no server)
.venv\Scripts\python test_simulator.py                  :: legacy suite (uses a running server or starts one)
```
`start_simulator.bat` creates `.venv` with `py -3.11` on first run and installs `requirements.txt`.
