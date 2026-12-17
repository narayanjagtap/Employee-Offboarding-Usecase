# Active Directory Password Reset & Account Unlock Automation

Comprehensive technical specification, process workflow, API reference, and operational runbook for the automated **Active Directory (AD) Password Reset** and **Account Unlock** system.

---

## 1. Executive Summary

In enterprise banking and corporate IT service desks, **Password Reset** and **Account Unlock** requests represent over **40% of all incoming Level 1 support tickets**. 

This automated solution eliminates manual helpdesk intervention by integrating:
- **ITSM Service Desk** (GLPI)
- **Identity Provider / Domain Controller** (Active Directory / [AD Simulator](file:///d:/DEMO/ad_simulator.py))
- **Workflow Automation Engine** (AutomationEdge Process Studio / Python Workflow)
- **Web Administration Portal** ([http://127.0.0.1:5000/](http://127.0.0.1:5000/))

### Key Objectives & Security Controls:
1. **Zero-Touch Execution**: Automatic identity verification, policy checks, unlocking, password generation, and ticket resolution.
2. **Security-First Gatekeeping**:
   - **Identity Validation**: Accounts must exist in Active Directory before any action.
   - **Status Check**: Disabled accounts (UAC `514`) are strictly blocked and escalated to Security/HR.
   - **Audit Trail**: Every action logs timestamp, technician/bot ID, and previous states in the domain directory and ITSM ticket.
3. **Domain Policy Enforcement**:
   - Generates complex, non-predictable temporary passwords (e.g. `Bank@8qWzL2!`).
   - Sets `pwdLastSet = 0` ("User must change password at next logon").
   - Clears failed login counters (`badPwdCount = 0`) and lockout timestamps (`lockoutTime = 0`).

---

## 2. End-to-End Workflow Architecture

```mermaid
flowchart TD
    A["Ticket / Request Intake<br/>(GLPI / Email / Self-Service)"] --> B["Extract Target Identifier<br/>(Username or Employee ID)"]
    B --> C{"Step 1: Check AD Existence<br/>(find_user_key)"}

    C -- "Not Found" --> D["Log Incident Note:<br/>'User Not Found in AD'<br/>Assign to Level-1 Service Desk"]
    C -- "Found" --> E{"Step 2: Check Account Status<br/>(userAccountControl)"}

    E -- "Disabled (UAC 514)" --> F["Security Alert:<br/>'Account is DISABLED'<br/>Escalate to Security / HR"]
    E -- "Active (UAC 512)" --> G{"Step 3: Check Account Lock<br/>(lockoutTime &gt; 0 OR badPwdCount &ge; 3)"}

    G -- "Locked" --> H["AD: Unlock Account<br/>Set lockoutTime = 0<br/>Set badPwdCount = 0"]
    G -- "Not Locked" --> I{"Step 4: Password Reset Requested?"}

    H --> I
    I -- "Yes" --> J["AD: Generate Temp Password<br/>Enforce pwdLastSet = 0<br/>(Change at Next Logon)"]
    I -- "Unlock Only" --> K["Skip Reset<br/>Log 'Account Unlocked'"]

    J --> L["Send Credentials Securely<br/>(Registered Mail / SMS)"]
    L --> M["Add Private Follow-up to Ticket<br/>(Audit Log without Plaintext Pwd)"]
    K --> M

    M --> N["Post Official ITIL Solution<br/>Document Actions Taken"]
    N --> O["Close Ticket<br/>(GLPI Status: Solved / Closed 6)"]
```

---

## 3. Interaction Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Staff as Requester / Staff
    participant ITSM as GLPI Service Desk
    participant Bot as Automation Bot (WF_Route_Ticket_GLPI)
    participant AD as Active Directory (Domain Controller)
    participant Mail as SMTP Mail Gateway

    Staff->>ITSM: Submit Ticket: "Domain password reset reg"
    Bot->>ITSM: Poll Open Tickets (Category: Domain Login)
    ITSM-->>Bot: Ticket #ID, Content, Requester: CUB8785

    Bot->>AD: GET /api/ad/is_user_exists?username=cub8785
    AD-->>Bot: { exists: true, sAMAccountName: "cub8785", employeeID: "EP_8785" }

    Bot->>AD: GET /api/ad/is_account_disabled?username=cub8785
    AD-->>Bot: { is_disabled: false, is_active: true }

    Bot->>AD: GET /api/ad/is_account_locked?username=cub8785
    AD-->>Bot: { is_locked: true, badPwdCount: 5 }

    Bot->>AD: POST /api/ad/unlock_account { username: "cub8785" }
    AD-->>Bot: { status: "SUCCESS", message: "Account unlocked" }

    Bot->>AD: POST /api/ad/reset_password { username: "cub8785" }
    AD-->>Bot: { status: "SUCCESS", temp_password: "Bank@6Fd7pO36!", pwdLastSet: 0 }

    Bot->>Mail: Send Temp Password to Registered Email (cub8785@bank.corp)
    Mail-->>Staff: Receive Email with Temp Password

    Bot->>ITSM: POST /ITILFollowup (Private Audit Note)
    Bot->>ITSM: POST /ITILSolution (Resolution Summary)
    Bot->>ITSM: PUT /Ticket/{id} (status: 6 Closed)
    ITSM-->>Staff: Ticket Closed Notification
```

---

## 4. Active Directory Attributes & Business Rules

| Attribute | LDAP Name | Type | Reset/Unlock Behavior |
|---|---|---|---|
| **Username** | `sAMAccountName` | String | Unique login identifier (e.g. `cub8785`, `hritik.sontakke`). Case-insensitive lookup. |
| **Employee ID** | `employeeID` | String | Enterprise HR ID (e.g. `EP_101`). Supported across all API endpoints as an alternate key. |
| **User Account Control** | `userAccountControl` | Bitmask Integer | **`512`** (`0x0200`): Normal account (Allowed).<br/>**`514`** (`0x0202`): Disabled account (**Blocked** from automated unlock/reset). |
| **Lockout Timestamp** | `lockoutTime` | Int64 (Epoch) | Set to `0` upon unlocking. Values `> 0` indicate the domain controller has locked the account. |
| **Bad Password Count** | `badPwdCount` | Integer | Increments on failed logon attempts. Threshold $\ge 3$ triggers lockout. Reset to `0` upon unlock/reset. |
| **Password Last Set** | `pwdLastSet` | Int64 (Epoch) | **Set to `0`** on reset. Forces Windows to prompt *"The user's password must be changed before signing in"*. |
| **Domain Email** | `mail` | String | Official mailbox used for sending temporary credentials. Stored as both `mail` and `email`. |

---

## 5. Security & Verification Lifecycle

### Phase 1: Identity & Existence Verification
- **Endpoint**: `GET /api/ad/is_user_exists?username=<identifier>`
- **Logic**: Resolves the identifier against `sAMAccountName`, `employeeID`, `mail`, and `userPrincipalName`.
- **Handling**:
  - If **Not Found**: The ticket receives an internal note: `User account '<username>' was not found in Active Directory` and is re-routed to the Customer Service Desk (`CSD`) for manual review.

### Phase 2: Account Health & Status Verification
- **Endpoint**: `GET /api/ad/is_account_disabled?username=<identifier>`
- **Logic**: Reads the `userAccountControl` bitmask.
- **Handling**:
  - If **Disabled (`514`)**: Automated unlock/reset is immediately aborted. An escalation note is posted: `Account is DISABLED in Active Directory. Automated unlock/reset blocked for security compliance.` Assigned to IT Security / HR.

### Phase 3: Lockout Clearing
- **Endpoint**: `POST /api/ad/unlock_account`
- **Logic**: Sets `lockoutTime = 0`, `is_locked = false`, and `badPwdCount = 0`.
- **Audit**: Records `last_action = "Unlocked by IT Helpdesk"` and updates `updated_at`.

### Phase 4: Password Reset & Temporary Credential Generation
- **Endpoint**: `POST /api/ad/reset_password`
- **Logic**:
  - Generates a cryptographically strong temporary password conforming to bank domain requirements:
    - Minimum length: 12-16 characters
    - At least 1 uppercase letter (`A-Z`)
    - At least 1 lowercase letter (`a-z`)
    - At least 1 numeric digit (`0-9`)
    - At least 1 special symbol (`!@#$%^&*`)
    - Example: `Bank@9kXyP2!`, `Bank@HRxZBh84!`
  - Flags `pwdLastSet = 0` ensuring one-time use.
  - Clears `badPwdCount = 0` and `lockoutTime = 0`.

---

## 6. REST API Reference

The Active Directory Simulator exposes standard REST API endpoints on `http://127.0.0.1:5000/api/ad/`:

### 6.1 Check User Existence
```http
GET /api/ad/is_user_exists?username=cub8785 HTTP/1.1
Host: 127.0.0.1:5000
Accept: application/json
```
**Response (200 OK)**:
```json
{
  "exists": true,
  "username": "cub8785",
  "sAMAccountName": "cub8785",
  "employeeID": "EP_8785",
  "displayName": "Priyadharshini",
  "message": "User 'cub8785' found in Active Directory"
}
```

### 6.2 Check Account Lock Status
```http
GET /api/ad/is_account_locked?username=cub8785 HTTP/1.1
Host: 127.0.0.1:5000
Accept: application/json
```
**Response (200 OK)**:
```json
{
  "exists": true,
  "username": "cub8785",
  "is_locked": true,
  "badPwdCount": 5,
  "sAMAccountName": "cub8785",
  "employeeID": "EP_8785",
  "message": "Account 'cub8785' is Locked"
}
```

### 6.3 Unlock Account
```http
POST /api/ad/unlock_account HTTP/1.1
Host: 127.0.0.1:5000
Content-Type: application/json

{
  "username": "cub8785"
}
```
**Response (200 OK)**:
```json
{
  "status": "SUCCESS",
  "success": true,
  "username": "cub8785",
  "sAMAccountName": "cub8785",
  "employeeID": "EP_8785",
  "message": "Account 'cub8785' successfully unlocked in Active Directory."
}
```

### 6.4 Reset Account Password
```http
POST /api/ad/reset_password HTTP/1.1
Host: 127.0.0.1:5000
Content-Type: application/json

{
  "username": "cub8785",
  "temp_password": null
}
```
**Response (200 OK)**:
```json
{
  "status": "SUCCESS",
  "success": true,
  "username": "cub8785",
  "sAMAccountName": "cub8785",
  "employeeID": "EP_8785",
  "temp_password": "Bank@6Fd7pO36!",
  "pwdLastSet": 0,
  "must_change_at_next_logon": true,
  "message": "Password for user 'cub8785' has been reset successfully. Temporary password: Bank@6Fd7pO36!"
}
```

---

## 7. Web Management Portal Interface

The simulator includes a real-time management dashboard accessible at **[http://127.0.0.1:5000/](http://127.0.0.1:5000/)**:

### Portal Capabilities:
1. **Directory Overview**:
   - Total Domain Accounts counter.
   - Real-time counts of Locked (`badPwdCount > 0`), Active (`UAC 512`), and Disabled (`UAC 514`) accounts.
2. **Interactive Password Reset**:
   - Click the **🔑 Reset Pwd** button on any user row.
   - Displays a popup toast with the generated temporary password.
   - Immediately sets `pwdLastSet = 0` and un-locks the account.
3. **Interactive Account Unlock**:
   - Click **🔓 Unlock** to clear lockout state in 1 click.
4. **Quick Account Creator**:
   - Create test users with custom **Display Name**, **Username**, **Email Address**, and **Employee ID**.
   - Presets available for instant 1-click test scenarios (*Locked Branch Staff*, *CSD Support*, *Auditor*, *Disabled Account*).

---

## 8. Exception & Escalation Matrix

| Scenario | Trigger / Condition | Automated Action | Ticket Update | Escalation Group | Final Ticket Status |
|---|---|---|---|---|---|
| **Normal Password Reset** | User exists in AD, Active, Locked or Expired | Unlocks account, generates temp password, sets `pwdLastSet=0`, dispatches email | Adds ITIL Solution with resolution details | Resolved by Bot | **Closed (Status 6)** |
| **Account Unlock Only** | User locked (`lockoutTime > 0`), no reset requested | Sets `lockoutTime = 0`, sets `badPwdCount = 0` | Adds Solution: "Account Unlocked" | Resolved by Bot | **Closed (Status 6)** |
| **User Not Found** | Identifier not found in AD | Aborts reset action | Adds internal follow-up: "User account not found in Active Directory" | **CSD / Helpdesk** | **In-Progress (Status 2)** |
| **Disabled Account** | `userAccountControl == 514` | Blocks unlock and reset | Adds security alert: "Account is Disabled. Automated reset blocked" | **IT Security / HR** | **In-Progress (Status 2)** |
| **Missing Email** | User has no `mail` attribute in AD | Password reset held | Adds internal note: "No registered email address on file" | **Service Desk** | **In-Progress (Status 2)** |
| **System Error** | AD or GLPI connection failure | Logs error, rolls back transaction | Adds private note: "AD connection error during password reset" | **IT Infrastructure** | **In-Progress (Status 2)** |

---

## 9. Verification & Testing Guide

### 9.1 Automated Suite (11/11 Tests)
Run the built-in validation test script:
```powershell
python d:\DEMO\test_simulator.py
```

### 9.2 Verification against GLPI Ticket Automation
Run the full ticket routing and reset automation:
```powershell
python d:\DEMO\wf_route_ticket_glpi.py
```

### 9.3 Sample cURL Commands
```bash
# 1. Check if user exists
curl -X GET "http://127.0.0.1:5000/api/ad/is_user_exists?username=cub8785"

# 2. Check if user is locked
curl -X GET "http://127.0.0.1:5000/api/ad/is_account_locked?username=cub8785"

# 3. Unlock account
curl -X POST "http://127.0.0.1:5000/api/ad/unlock_account" \
     -H "Content-Type: application/json" \
     -d '{"username": "cub8785"}'

# 4. Reset password
curl -X POST "http://127.0.0.1:5000/api/ad/reset_password" \
     -H "Content-Type: application/json" \
     -d '{"username": "cub8785"}'
```

---

## 10. Related Project Files

- 🖥️ **Web Portal & REST API Server**: [`ad_rest_server.py`](file:///d:/DEMO/ad_rest_server.py)
- ⚙️ **Active Directory Engine**: [`ad_simulator.py`](file:///d:/DEMO/ad_simulator.py)
- 📁 **Active Directory Database**: [`ad_directory.json`](file:///d:/DEMO/ad_directory.json)
- 🤖 **GLPI Workflow Automation Engine**: [`wf_route_ticket_glpi.py`](file:///d:/DEMO/wf_route_ticket_glpi.py)
- 📋 **Process Studio Workflow**: [`WF_Route_Ticket_GLPI.psw`](file:///d:/DEMO/WF_Route_Ticket_GLPI.psw)
- 🧪 **Automated Test Suite**: [`test_simulator.py`](file:///d:/DEMO/test_simulator.py)
- 🚀 **1-Click Windows Launcher**: [`start_simulator.bat`](file:///d:/DEMO/start_simulator.bat)

