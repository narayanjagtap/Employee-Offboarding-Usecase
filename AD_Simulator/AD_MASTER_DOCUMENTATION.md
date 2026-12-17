# Active Directory Domain Services REST Simulator & Automation Suite
## Enterprise Master Technical Specification & Architecture Manual

---

### Document Control & Governance
* **Document Identifier**: `AD-MSTR-DOC-2026-V2`
* **Classification**: Internal Technical Architecture & Engineering Manual
* **Author / Architect**: Antigravity AI & Core Automation Engineering Team
* **Target Audience**: RPA Engineers, AutomationEdge Developers, ITSM Administrators, DevOps, Security Operations (SecOps)
* **Target System**: Active Directory Domain Services Simulator & Automation Suite
* **Active Working Directory**: `D:\DEMO\`
* **Web Management Portal**: [http://127.0.0.1:5000/](http://127.0.0.1:5000/)
* **Version**: `2.1.0` (Production-Ready Release)
* **Last Modified**: November 2026

---

## 1. Executive Summary & Solution Architecture

### 1.1 Executive Summary
In corporate IT service management and banking operations, **Identity & Access Management (IAM)** requests—specifically **Password Resets**, **Account Unlocks**, and **User Provisioning**—account for more than **45% of incoming Level 1 Service Desk volume**. Resolving these tickets manually introduces human error, high operational latency (often 15–45 minutes MTTR), and credential exposure risks.

The **Active Directory Domain Services REST Simulator & Automation Suite** provides a lightweight, enterprise-accurate, zero-dependency emulation of a Windows Active Directory Domain Controller (AD DC). Coupled with **AutomationEdge Process Studio** workflows and **GLPI ITSM**, this platform delivers:
1. **Zero-Touch Automated Incident Resolution**: Autonomous ticket intake, identity validation, status verification, account unlocking, password reset, and ticket closure in under **5 seconds**.
2. **Deterministic & Safe Testing Harness**: Full emulation of standard Microsoft Active Directory schema attributes (`sAMAccountName`, `employeeID`, `userAccountControl`, `lockoutTime`, `badPwdCount`, `pwdLastSet`) without risking production domain controllers.
3. **Full Lifecycle Web Management Portal**: Real-time glass-morphism web portal for administrators to inspect directory states, simulate lockouts, provision new employees with custom or auto-suggested email addresses, and test API interactions.
4. **Universal REST & CORS Support**: Seamless integration with RPA bots, cURL, Postman, web apps, and external Python microservices.

### 1.2 High-Level System Architecture

```mermaid
flowchart TD
    subgraph Client_Layer ["Requester & Operations Layer"]
        A1["ITSM User / Employee<br/>(GLPI Self-Service / Email)"]
        A2["Service Desk Administrator<br/>(Web Browser / Portal UI)"]
        A3["External RPA Bot / Script<br/>(AutomationEdge / Python / cURL)"]
    end

    subgraph Service_Desk ["ITSM Ticketing Layer (GLPI)"]
        B1["GLPI Service Desk API<br/>(/apirest.php)"]
        B2["Ticket Queue (Category 5: Domain Login)"]
        B3["Resolution Engine (ITILSolution & Followups)"]
    end

    subgraph Automation_Layer ["Workflow Automation Engine"]
        C1["AutomationEdge Workflow<br/>(WF_Route_Ticket_GLPI.psw)"]
        C2["Python Routing Microservice<br/>(wf_route_ticket_glpi.py)"]
        C3["4-Gate Validation Logic<br/>(Exists -> Status -> Lock -> Reset)"]
    end

    subgraph AD_Platform ["Active Directory Simulator Suite (Port 5000)"]
        D1["Web Management Portal<br/>(HTML5 / CSS / Vanilla JS)"]
        D2["REST API Gateway (Flask)<br/>(ad_rest_server.py)"]
        D3["AD Domain Controller Engine<br/>(ad_simulator.py)"]
        D4["Thread-Safe Reentrant Lock<br/>(threading.RLock)"]
        D5["Persistent Directory Store<br/>(ad_directory.json)"]
    end

    A1 -->|Submit Password Reset Ticket| B1
    A2 -->|Access http://127.0.0.1:5000/| D1
    A3 -->|HTTP REST Calls| D2

    B1 <-->|Poll Open Tickets / Update Status| C2
    C1 <-->|Run Process Studio Steps| C2
    C2 -->|Execute 4-Gate Policy| C3

    C3 -->|1. is_user_exists?<br/>2. is_account_disabled?<br/>3. unlock_account<br/>4. reset_password| D2

    D1 <-->|Live Sync (2s Polling) / REST Actions| D2
    D2 <-->|CRUD & Authentication Methods| D3
    D3 <-->|Thread-Safe Operations| D4
    D4 <-->|Atomic Disk Reads / Writes| D5
```

---

## 2. Directory Data Model & Schema Dictionary

The simulator implements authentic Microsoft Active Directory LDAP object schemas. Every user account in the directory store ([ad_directory.json](file:///d:/DEMO/ad_directory.json)) adheres to the schema below.

### 2.1 Core Directory Attributes

| LDAP Attribute | JSON Field | Data Type | AD Spec Description | Example Value |
| :--- | :--- | :--- | :--- | :--- |
| `sAMAccountName` | `sAMAccountName` | `String` | Unique Pre-Windows 2000 user logon name (Primary Key) | `"cub8785"` |
| `employeeID` | `employeeID` | `String` | Enterprise Employee Number (Normalized format `EP_XXX`) | `"EP_8785"` |
| `displayName` | `displayName` | `String` | Full user display name presented in address books | `"Aakash Agarwal"` |
| `userPrincipalName` | `userPrincipalName` | `String` | User Principal Name in Internet email format (`UPN`) | `"aakash.agarwal@bank.corp"` |
| `mail` / `email` | `mail` | `String` | Primary corporate RFC 5322 SMTP email address | `"aakash.agarwal@bank.corp"` |
| `userAccountControl` | `userAccountControl` | `Integer` | Bitmask flags defining account state (Active vs Disabled) | `512` (Active) / `514` (Disabled) |
| `lockoutTime` | `lockoutTime` | `Integer` | Lockout state (`0` = Unlocked; `> 0` = Epoch lockout timestamp) | `0` or `1700000000` |
| `badPwdCount` | `badPwdCount` | `Integer` | Consecutive failed logon attempts ($\ge 3$ triggers lockout) | `0` (Normal) / `5` (Locked) |
| `pwdLastSet` | `pwdLastSet` | `Integer` | Password timestamp (`0` = Force change at next logon) | `0` (Temp password active) |
| `department` | `department` | `String` | Business division or organizational unit (OU) | `"Treasury"` / `"Retail Banking"` |
| `updated_at` | `updated_at` | `String` | ISO 8601 UTC timestamp of last directory state mutation | `"2026-11-04T11:20:00Z"` |

### 2.2 Active Directory `userAccountControl` (UAC) Bitmask Definitions

The simulator models Microsoft UAC bitwise logic:

```
+-------------+-------+-------------------------------------------------------+
| Flag Name   | Value | Description & Automation Behavior                     |
+-------------+-------+-------------------------------------------------------+
| SCRIPT      | 0x001 | Logon script executed                                 |
| ACCOUNTDISABLE | 0x002| Account is disabled. AUTOMATED RESET MUST BE BLOCKED! |
| HOMEDIR_REQ | 0x008 | Home directory required                               |
| NORMAL_ACCT | 0x200 | Normal default user account (Value: 512 decimal)      |
| DONT_EXPIRE | 0x1000| Password does not expire                              |
+-------------+-------+-------------------------------------------------------+
```

* **`512` (`0x0200`)**: Standard active domain user. Eligible for automated password resets and account unlocks.
* **`514` (`0x0200 | 0x0202`)**: Disabled account. Automated reset is **strictly prohibited**. The workflow halts execution and immediately flags the ticket for manual security/HR audit.

### 2.3 Pre-Seeded Test Personas

The directory comes pre-loaded with over 50 realistic banking and corporate users covering all operational edge cases:

| Username | Employee ID | Display Name | Department | Initial State | Primary Automation Test Case |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `cub8785` | `EP_8785` | Aakash Agarwal | Branch Banking | **Locked** (`lockoutTime > 0`, `badPwdCount=5`) | Happy Path: Account Unlock + Temp Password Reset |
| `Harsh.Makadiya` | `EP_101` | Harsh Makadiya | IT Automation | **Active** (`UAC=512`, `lockoutTime=0`) | Baseline Normal Account Verification |
| `hritik.sontakke`| `EP_102` | Hritik Sontakke | Engineering | **Active** (`UAC=512`, `lockoutTime=0`) | Core Developer Identity & Custom Profile Sync |
| `apoorva.giri` | `EP_103` | Apoorva Giri | Quality Assurance | **Active** (`UAC=512`, `lockoutTime=0`) | System Verification & Regression Testing |
| `ecggf` | `EP_502` | E. C. G. Gopal | Compliance | **Locked** (`badPwdCount=4`) | GLPI Ticket #53 Live Validation |
| `disabled_emp_99`| `EP_999` | Former Employee | Ex-Staff | **Disabled** (`UAC=514`) | Security Gatekeeper: Escalation to HR/SecOps |
| `john.smith` | `EP_201` | John Smith | Commercial Lending | **Active** | Standard User Provisioning Simulation |
| `priya.patel` | `EP_202` | Priya Patel | Investment Banking | **Active** | Multi-department Routing Simulation |

---

## 3. Active Directory Core Engine Internals (`ad_simulator.py`)

The core domain controller engine is encapsulated in [`ActiveDirectorySimulator`](file:///d:/DEMO/ad_simulator.py).

### 3.1 Concurrency & Reentrant Thread Safety (`threading.RLock`)
In enterprise automation environments, the simulator concurrently serves the Web Portal UI (2-second polling), background GLPI automation workers, and manual REST/cURL commands. To eliminate race conditions and database corruption:
* All read, write, update, and search methods execute within a reentrant mutex:
  ```python
  with self.lock:
      # Atomic read / mutation / save block
  ```
* File modifications across processes are detected via `os.path.getmtime(self.db_path)` in `reload_if_changed()`, allowing dynamic hot-reloading without server restarts.

### 3.2 Flexible Key Resolution (`find_user_key`)
Real-world tickets rarely submit clean, canonical usernames. Requesters often provide:
1. Exact case-sensitive username (`cub8785`)
2. Lowercase / Uppercase variants (`CUB8785`)
3. Corporate Employee IDs (`EP_8785` or `8785`)
4. Full email addresses / UPNs (`aakash.agarwal@bank.corp`)

The simulator implements a high-resilience lookup algorithm:
```python
def find_user_key(self, identifier: str) -> str:
    """
    Resolves an arbitrary identifier to the exact dictionary key.
    Order of Evaluation:
      1. Direct case-sensitive match
      2. Case-insensitive username match
      3. Exact or case-insensitive employeeID match
      4. Stripped numeric employeeID match (e.g. '8785' matches 'EP_8785')
      5. UPN or mail prefix match
    """
```

### 3.3 Dynamic Employee ID Sequencing (`generate_next_employee_id`)
When onboarding new users via the Web Portal or API, the simulator scans existing accounts, extracts numeric patterns matching `^EP[_-]?(\d+)$`, and computes the next available sequential ID (e.g., `EP_108`, `EP_109`), guaranteeing zero primary key collisions.

### 3.4 Self-Healing Seed Architecture
If `ad_directory.json` is missing, truncated, or emptied, the engine automatically triggers `seed_default_users()`. Furthermore, mission-critical admin and developer accounts (`Harsh.Makadiya`, `hritik.sontakke`, `apoorva.giri`, `cub8785`) are protected by self-healing logic: if missing from disk, they are restored during initialization without destroying newer records.

---

## 4. REST API Gateway & Interface Specification (`ad_rest_server.py`)

The REST server runs on Flask and listens on **`0.0.0.0:5000`**.

### 4.1 Global CORS & Cache-Busting Security Headers
To ensure zero browser blocking and immediate UI updates, the server injects the following headers across all routes and handles HTTP `OPTIONS` preflight requests:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS, HEAD
Access-Control-Allow-Headers: Content-Type, Authorization, X-Requested-With, Accept, Origin
Access-Control-Max-Age: 86400
Cache-Control: no-cache, no-store, must-revalidate, max-age=0
Pragma: no-cache
Expires: 0
```

---

### 4.2 Endpoint Specifications

#### 1. Directory Listing
* **URL**: `/api/ad/users`
* **Method**: `GET`
* **Description**: Returns all user accounts in the directory sorted by `updated_at` descending.
* **Response**:
  ```json
  {
    "status": "SUCCESS",
    "total": 51,
    "users": [
      {
        "sAMAccountName": "cub8785",
        "employeeID": "EP_8785",
        "displayName": "Aakash Agarwal",
        "userPrincipalName": "aakash.agarwal@bank.corp",
        "mail": "aakash.agarwal@bank.corp",
        "userAccountControl": 512,
        "is_active": true,
        "is_disabled": false,
        "is_locked": false,
        "lockoutTime": 0,
        "badPwdCount": 0,
        "pwdLastSet": 0,
        "department": "Branch Banking",
        "updated_at": "2026-11-04T16:30:00Z"
      }
    ]
  }
  ```

---

#### 2. Single User Retrieval
* **URL**: `/api/ad/user/<username>`
* **Method**: `GET`
* **Parameters**: `username` (Path parameter: supports username or employeeID)
* **Response `200 OK`**:
  ```json
  {
    "status": "SUCCESS",
    "user": {
      "sAMAccountName": "Harsh.Makadiya",
      "employeeID": "EP_101",
      "displayName": "Harsh Makadiya",
      "userPrincipalName": "Harsh.Makadiya@bank.corp",
      "mail": "Harsh.Makadiya@bank.corp",
      "userAccountControl": 512,
      "is_active": true,
      "is_locked": false,
      "department": "IT Automation"
    }
  }
  ```
* **Response `404 Not Found`**:
  ```json
  {
    "status": "ERROR",
    "message": "User 'unknown' not found in Active Directory"
  }
  ```

---

#### 3. User Existence Verification
* **URL**: `/api/ad/is_user_exists`
* **Method**: `GET` | `POST`
* **Query / Body**: `username=<identifier>`
* **Response (Found)**:
  ```json
  {
    "status": "SUCCESS",
    "exists": true,
    "user_key": "cub8785",
    "sAMAccountName": "cub8785",
    "employeeID": "EP_8785",
    "displayName": "Aakash Agarwal"
  }
  ```
* **Response (Not Found)**:
  ```json
  {
    "status": "SUCCESS",
    "exists": false,
    "user_key": null,
    "message": "User not found in Active Directory"
  }
  ```

---

#### 4. Account Disabled / Status Verification
* **URL**: `/api/ad/is_account_disabled`
* **Method**: `GET` | `POST`
* **Query / Body**: `username=<identifier>`
* **Response (Active Account)**:
  ```json
  {
    "status": "SUCCESS",
    "sAMAccountName": "cub8785",
    "userAccountControl": 512,
    "is_disabled": false,
    "is_active": true
  }
  ```
* **Response (Disabled Account - UAC 514)**:
  ```json
  {
    "status": "SUCCESS",
    "sAMAccountName": "disabled_emp_99",
    "userAccountControl": 514,
    "is_disabled": true,
    "is_active": false,
    "warning": "Account is marked as disabled in Active Directory"
  }
  ```

---

#### 5. Account Lockout Inspection
* **URL**: `/api/ad/is_account_locked`
* **Method**: `GET` | `POST`
* **Query / Body**: `username=<identifier>`
* **Response**:
  ```json
  {
    "status": "SUCCESS",
    "sAMAccountName": "cub8785",
    "is_locked": true,
    "lockoutTime": 1700000000,
    "badPwdCount": 5,
    "reason": "lockoutTime is active and failed password count >= 3"
  }
  ```

---

#### 6. Account Unlock
* **URL**: `/api/ad/unlock_account`
* **Method**: `GET` | `POST`
* **Query / Body**: `username=<identifier>`
* **Action Taken**: Sets `lockoutTime = 0` and `badPwdCount = 0`.
* **Response**:
  ```json
  {
    "status": "SUCCESS",
    "message": "Account 'cub8785' has been unlocked successfully.",
    "sAMAccountName": "cub8785",
    "is_locked": false,
    "lockoutTime": 0,
    "badPwdCount": 0
  }
  ```

---

#### 7. Password Reset & Temp Password Generation
* **URL**: `/api/ad/reset_password`
* **Method**: `GET` | `POST`
* **Query / Body**: `username=<identifier>&temp_password=<optional>`
* **Action Taken**:
  - Generates secure temporary password (e.g. `Bank@Ab39Xk!`) if none supplied.
  - Automatically unlocks the account (`lockoutTime = 0`, `badPwdCount = 0`).
  - Sets `pwdLastSet = 0` (enforcing password change at next Windows logon).
* **Response**:
  ```json
  {
    "status": "SUCCESS",
    "message": "Password reset successfully for 'cub8785'.",
    "sAMAccountName": "cub8785",
    "temp_password": "Bank@8vTq9Lm!",
    "pwdLastSet": 0,
    "must_change_at_next_logon": true,
    "account_unlocked": true
  }
  ```

---

#### 8. User Creation (Provisioning)
* **URL**: `/api/ad/create_user`
* **Method**: `POST`
* **Content-Type**: `application/json`
* **Payload**:
  ```json
  {
    "username": "rohit.verma",
    "displayName": "Rohit Verma",
    "mail": "rohit.verma@bank.corp",
    "employeeID": "EP_108",
    "department": "Credit Analysis",
    "is_locked": false,
    "is_disabled": false
  }
  ```
* **Response `201 Created`**:
  ```json
  {
    "status": "SUCCESS",
    "message": "User 'rohit.verma' created successfully.",
    "user": {
      "sAMAccountName": "rohit.verma",
      "employeeID": "EP_108",
      "displayName": "Rohit Verma",
      "userPrincipalName": "rohit.verma@bank.corp",
      "mail": "rohit.verma@bank.corp",
      "userAccountControl": 512,
      "department": "Credit Analysis"
    }
  }
  ```

---

#### 9. User Deletion (De-provisioning)
* **URL**: `/api/ad/delete_user`
* **Method**: `GET` | `POST` | `DELETE` | `OPTIONS`
* **Universal Parameter Support**:
  - URL Query String: `?username=rohit.verma`
  - JSON Body: `{"username": "rohit.verma"}`
  - Form Data: `username=rohit.verma`
* **Response `200 OK`**:
  ```json
  {
    "status": "SUCCESS",
    "message": "User 'rohit.verma' deleted successfully from Active Directory.",
    "deleted_user": "rohit.verma"
  }
  ```

---

#### 10. Next Sequential Employee ID Generator
* **URL**: `/api/ad/next_emp_id`
* **Method**: `GET`
* **Response**:
  ```json
  {
    "status": "SUCCESS",
    "next_employee_id": "EP_108"
  }
  ```

---

#### 11. Test Data Reset (Factory Re-seed)
* **URL**: `/api/ad/reset_test_data`
* **Method**: `GET` | `POST`
* **Description**: Restores all factory pre-seeded users and states in `ad_directory.json`.

---

## 5. Web Management Portal Architecture & User Interface

The embedded Web Portal is rendered directly from `PORTAL_HTML` in [`ad_rest_server.py`](file:///d:/DEMO/ad_rest_server.py) with zero external npm or node runtime requirements.

```
+----------------------------------------------------------------------------------------------------+
|  [AD ICON]  Active Directory Domain Services Portal              [● SYSTEM OPERATIONAL] [51 USERS]  |
|             Domain: BANK.CORP | Forest Functional Level: Windows Server 2022                        |
+----------------------------------------------------------------------------------------------------+
|  [⚡ QUICK PROVISION EMPLOYEE]                                                                      |
|  Full Name: [ Rohit Verma        ]  Username: [ rohit.verma   ]  Email: [ rohit.verma@bank.corp  ] |
|  Emp ID:    [ EP_108             ]  Dept:     [ Retail Banking]  [+ Create Domain User]             |
|  Presets:   [+ Random Branch Staff] [+ Locked Branch Staff] [+ Inspection Auditor] [+ Disabled]    |
+----------------------------------------------------------------------------------------------------+
|  DIRECTORY USERS                                                                                    |
|  Search: [ Filter by name, employee ID, email... ]    Filters: [ALL (51)] [LOCKED (4)] [ACTIVE (45)]|
+----------------------------------------------------------------------------------------------------+
|  Name & UPN                 | Emp ID  | Department     | Status         | Actions                   |
+----------------------------------------------------------------------------------------------------+
|  Aakash Agarwal             | EP_8785 | Branch Banking | [🔒 LOCKED]    | [🔓 Unlock] [🔑 Reset]    |
|  cub8785@bank.corp          |         |                |                | [✏️ Edit]   [🗑️ Delete]   |
+----------------------------------------------------------------------------------------------------+
|  Harsh Makadiya             | EP_101  | IT Automation  | [● ACTIVE]     | [🔒 Lock]   [🔑 Reset]    |
|  Harsh.Makadiya@bank.corp   |         |                |                | [✏️ Edit]   [🗑️ Delete]   |
+----------------------------------------------------------------------------------------------------+
```

### 5.1 Real-Time Synchronization Engine
* **2-Second Auto-Poll**: The frontend executes `fetchUsers()` every 2000ms.
* **Differential Rendering**: If the directory database is modified by an RPA bot, CLI script, or external ticket runner, badges and action buttons update in real time without refreshing the web page.
* **Smart Focus Preservation**: Active typing inside the search input or modal dialog suppresses DOM re-rendering to prevent cursor disruptions.

### 5.2 User Lifecycle Features
1. **Intelligent Quick Create**:
   - Typing into the **Full Display Name** field (`#qc-name`) automatically parses first and last names, suggesting lowercase username (`first.last`) and corporate email (`first.last@bank.corp`).
   - The **Employee ID** (`#qc-empid`) is fetched via `/api/ad/next_emp_id` and pre-populated.
2. **One-Click Presets**:
   - `Random Staff`: Generates a unique Indian/Corporate identity and fills all fields.
   - `Locked Branch Staff`: Prepares a locked account for immediate RPA unlocking drills.
   - `CSD Specialist`: Creates Level 1 service desk operator identities.
   - `Disabled Ex-Staff`: Generates an account with UAC `514` to test security gates.
3. **Modal User Editor**:
   - Allows fine-grained editing of all AD attributes: Display Name, Username, Email, Department, Employee ID, Active/Disabled status, and Lockout flag.
4. **Resilient Safe Deletion**:
   - Double-confirmation prompt prevents accidental removals.
   - Supports multi-verb REST fallbacks (`DELETE` -> `POST` -> `GET`) ensuring compatibility across all corporate proxy firewalls.

---

## 6. Incident Automation: Password Reset & Account Unlock

Password Reset and Account Unlock execution is orchestrated by the **4-Gate Policy Verification Engine**.

```mermaid
sequenceDiagram
    autonumber
    actor Requester as Staff Member
    participant GLPI as GLPI Service Desk (/apirest.php)
    participant Worker as AutomationEdge / Python Worker
    participant AD as AD Simulator (Port 5000)

    Requester->>GLPI: Submit Ticket (Title: "Password reset and account locked")
    Worker->>GLPI: Poll New Tickets (Status: 1/2, Category: Domain Login)
    GLPI-->>Worker: Ticket #53, Requester: "cub8785", Content: "Account is locked"

    Note over Worker,AD: GATE 1: Verify Account Existence in Directory
    Worker->>AD: GET /api/ad/is_user_exists?username=cub8785
    AD-->>Worker: { exists: true, sAMAccountName: "cub8785", employeeID: "EP_8785" }

    Note over Worker,AD: GATE 2: Security & Status Verification
    Worker->>AD: GET /api/ad/is_account_disabled?username=cub8785
    AD-->>Worker: { is_disabled: false, is_active: true, UAC: 512 }

    Note over Worker,AD: GATE 3: Inspect Lockout & Clear Bad Password Counters
    Worker->>AD: GET /api/ad/is_account_locked?username=cub8785
    AD-->>Worker: { is_locked: true, badPwdCount: 5 }
    Worker->>AD: POST /api/ad/unlock_account { "username": "cub8785" }
    AD-->>Worker: { status: "SUCCESS", message: "Account unlocked", lockoutTime: 0 }

    Note over Worker,AD: GATE 4: Generate Complex Password & Force Change
    Worker->>AD: POST /api/ad/reset_password { "username": "cub8785" }
    AD-->>Worker: { status: "SUCCESS", temp_password: "Bank@9Xk!wP82", pwdLastSet: 0 }

    Note over Worker,GLPI: Resolution & Ticket Closure
    Worker->>GLPI: POST /ITILFollowup (Private Audit Log)
    Worker->>GLPI: POST /ITILSolution (Official Resolution Details)
    Worker->>GLPI: PUT /Ticket/53 { status: 6 (Solved/Closed) }
    GLPI-->>Requester: Notification: "Ticket #53 Solved - Password Reset Successfully"
```

### 6.1 The 4-Gate Decision Matrix

```mermaid
flowchart TD
    Start["Ticket Received"] --> G1{"Gate 1: User Exists in AD?"}
    
    G1 -- "No (404 / exists:false)" --> E1["Post Ticket Follow-up:<br/>'User Not Found in Active Directory'<br/>Route Ticket to CSD Queue<br/>Status: In-Progress"]
    
    G1 -- "Yes (exists:true)" --> G2{"Gate 2: Account Active?<br/>(userAccountControl == 512)"}
    
    G2 -- "Disabled (UAC 514)" --> E2["Post Security Alert:<br/>'Account is DISABLED. Auto-reset blocked.'<br/>Route to Security/HR Group<br/>Status: In-Progress"]
    
    G2 -- "Active (UAC 512)" --> G3{"Gate 3: Account Locked?<br/>(lockoutTime &gt; 0 OR badPwdCount &ge; 3)"}
    
    G3 -- "Yes" --> A1["Execute /api/ad/unlock_account<br/>Clear badPwdCount = 0<br/>Set lockoutTime = 0"]
    G3 -- "No" --> G4{"Gate 4: Reset Password Needed?"}
    
    A1 --> G4
    
    G4 -- "Yes" --> A2["Execute /api/ad/reset_password<br/>Generate Temp Password<br/>Enforce pwdLastSet = 0"]
    G4 -- "Unlock Only" --> A3["Log 'Account Unlocked Only'"]
    
    A2 --> Sol["Post Official ITIL Solution<br/>Assign Group: CSD<br/>Close Ticket (Status 6)"]
    A3 --> Sol
```

---

## 7. ITSM (GLPI) & AutomationEdge Integration Architecture

The suite connects to GLPI via [`wf_route_ticket_glpi.py`](file:///d:/DEMO/wf_route_ticket_glpi.py) and the native AutomationEdge Process Studio workflow [`WF_Route_Ticket_GLPI.psw`](file:///d:/DEMO/WF_Route_Ticket_GLPI.psw).

### 7.1 GLPI REST API Configuration

| Parameter | Configuration Setting | Purpose |
| :--- | :--- | :--- |
| **API Base URL** | `http://localhost/glpi/apirest.php` | Target GLPI REST endpoint |
| **App-Token** | Configured in GLPI Setup $\rightarrow$ General $\rightarrow$ API | Security handshake token |
| **User-Token** | Assigned to the Automation Service Account | Authenticates ticket updates |
| **Target Category** | `Category ID: 5` (`Domain Login`) | Filter for incoming AD incidents |
| **Target Groups** | `Group ID: 3` (`CSD` / Helpdesk), `Group ID: 4` (`Inspection`) | Ticket routing destinations |

### 7.2 Automation Steps in Process Studio (`.psw`)
1. **Initialize Session**: `GET /initSession` retrieves a live session token (`session_token`).
2. **Poll Ticket Queue**: Queries `GET /Ticket?criteria[0][field]=12&criteria[0][searchtype]=equals&criteria[0][value]=1` (New tickets).
3. **Payload Inspection Step**: Regex parses ticket titles and descriptions to extract:
   - Target Username (e.g. `cub8785` or `ecggf`)
   - Intent (`Password Reset`, `Account Locked`, `Unlock Only`)
4. **AD Simulator REST Invocation**: Calls the 4-gate endpoints sequentially over HTTP.
5. **Solution & Closure Posting**:
   - `POST /ITILSolution`: Appends solution markdown detailing:
     - Account Name & Employee ID
     - Action Taken: Account Unlocked & Password Reset
     - Temporary Password Policy: `Change password at next Windows logon`
   - `PUT /Ticket/{id}`: Sets status to `6` (Closed) and updates technician group to `CSD`.
6. **Kill Session**: Calls `GET /killSession` to prevent memory leaks in GLPI.

---

## 8. Exception Handling & Security Escalation Matrix

| Incident / Error Condition | System Behavior | GLPI Action / Ticket Note | Escalation Route |
| :--- | :--- | :--- | :--- |
| **Account Not Found in AD** | `find_user_key()` returns `None` | Adds follow-up: `User '<ID>' does not exist in Active Directory. Manual verification required.` | Ticket left open; assigned to **CSD (Group 3)** |
| **Account is Disabled (UAC 514)** | Gate 2 catches `is_disabled=True` | Adds alert: `SECURITY ALERT: Account is DISABLED. Automated reset is prohibited by compliance policy.` | Ticket left open; escalated to **SecOps / HR** |
| **Missing Email Field** | Validation rejects blank email | Prompts operator: `Please provide a valid corporate email address.` | Web Portal highlights field `#qc-mail` |
| **Concurrent File Contention** | Multiple processes write `ad_directory.json` | `threading.RLock` serializes disk operations; `mtime` check detects disk writes. | Transparent retry within memory lock |
| **Invalid Temporary Password Format** | Password generator does not meet bank complexity | Enforces: Length 13+, uppercase, lowercase, numbers, and special symbol (`!@#$`). | Regenerates compliant string |
| **GLPI Connection Timeout** | GLPI server down or unreachable | Script retries 3 times with exponential backoff (2s, 4s, 8s), then logs failure to disk. | Alerts Automation Administrator |

---

## 9. Deployment, Portability & Standalone Distribution

The entire Active Directory Simulator and Portal is engineered to run on **any Windows, Linux, or macOS workstation** without requiring administrative privileges, IIS, Apache, or Docker.

### 9.1 Distributable ZIP Package Structure
The pre-built distributable packages [`ActiveDirectory_Simulator.zip`](file:///d:/DEMO/ActiveDirectory_Simulator.zip) and [`AD_Simulator.zip`](file:///d:/DEMO/AD_Simulator.zip) contain:

```
ActiveDirectory_Simulator/
├── ad_directory.json         # Active Directory JSON Database (51 pre-seeded accounts)
├── ad_simulator.py           # AD Domain Controller Simulation Engine (Thread-safe)
├── ad_rest_server.py         # Flask REST API Gateway & Embedded Web Portal
├── start_simulator.bat       # 1-Click Launch Script for Windows
├── start_simulator.sh        # 1-Click Launch Script for Linux / macOS
├── start.py                  # Python Cross-Platform Launcher
├── test_simulator.py         # Automated 11-Step Verification Suite
├── requirements.txt          # Minimal Python dependencies (flask, requests)
├── README.md                 # Quick Start and API Guide
├── AD_MASTER_DOCUMENTATION.md# This Master Document
├── .vscode/
│   ├── launch.json           # VS Code / Antigravity Debug Configuration
│   └── tasks.json            # VS Code / Antigravity Build Task
└── .agent/
    └── rules/
        └── ad-simulator.md   # Antigravity AI Agent Context Rule
```

### 9.2 Launching the Simulator

#### Method 1: Windows 1-Click Batch File (Recommended)
Double-click [`start_simulator.bat`](file:///d:/DEMO/start_simulator.bat).
* Automatically checks for Python installation.
* Automatically runs `pip install -r requirements.txt` if packages are missing.
* Starts the server on port `5000`.
* Automatically launches the default web browser to [http://127.0.0.1:5000/](http://127.0.0.1:5000/).

#### Method 2: Cross-Platform Python Launch
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the launcher
python start.py
```

#### Method 3: Antigravity / VS Code Native Launch
* Press **`F5`** or open the **Run & Debug** panel and choose **"Start AD Simulator"**.
* Or ask Antigravity AI: *"Start the AD Simulator"*—Antigravity will launch the server and provide the live portal link.

---

## 10. Operational Runbook, Testing & Verification

### 10.1 Automated 11-Step Test Suite (`test_simulator.py`)
To verify all APIs and portal capabilities in under 3 seconds, execute:
```powershell
python d:\DEMO\test_simulator.py
```

The test runner validates:
1. `GET /`: Web Portal HTML availability
2. `GET /api/ad/users`: Directory retrieval and record count
3. `GET /api/ad/user/cub8785`: Single user query
4. `GET /api/ad/is_user_exists`: Existence check (positive & negative cases)
5. `GET /api/ad/is_account_disabled`: UAC flag verification (`512` vs `514`)
6. `POST /api/ad/lock_account`: Lockout state transition
7. `POST /api/ad/unlock_account`: Unlock verification & counter reset
8. `POST /api/ad/reset_password`: Temp password generation and `pwdLastSet=0`
9. `POST /api/ad/create_user`: Provisioning new user with custom email
10. `DELETE /api/ad/delete_user`: Safe de-provisioning
11. `OPTIONS /api/ad/delete_user`: CORS preflight header validation

---

### 10.2 Command-Line Interface (cURL) Cheat Sheet

#### Check if User Exists:
```bash
curl -X GET "http://127.0.0.1:5000/api/ad/is_user_exists?username=cub8785"
```

#### Inspect Lockout Status:
```bash
curl -X GET "http://127.0.0.1:5000/api/ad/is_account_locked?username=cub8785"
```

#### Unlock an Account:
```bash
curl -X POST "http://127.0.0.1:5000/api/ad/unlock_account" \
     -H "Content-Type: application/json" \
     -d "{\"username\": \"cub8785\"}"
```

#### Reset Password (Generate Temp Password):
```bash
curl -X POST "http://127.0.0.1:5000/api/ad/reset_password" \
     -H "Content-Type: application/json" \
     -d "{\"username\": \"cub8785\"}"
```

#### Provision New User:
```bash
curl -X POST "http://127.0.0.1:5000/api/ad/create_user" \
     -H "Content-Type: application/json" \
     -d '{
       "username": "ananya.sharma",
       "displayName": "Ananya Sharma",
       "mail": "ananya.sharma@bank.corp",
       "employeeID": "EP_109",
       "department": "Risk Management"
     }'
```

#### Delete User:
```bash
curl -X POST "http://127.0.0.1:5000/api/ad/delete_user" \
     -H "Content-Type: application/json" \
     -d "{\"username\": \"ananya.sharma\"}"
```

---

## 11. Production Migration Guide (Simulator to Live Active Directory)

When promoting this automation solution from the test simulator to a live Windows Server Active Directory domain:

1. **Connector Swap**:
   - In [`wf_route_ticket_glpi.py`](file:///d:/DEMO/wf_route_ticket_glpi.py) or [`WF_Route_Ticket_GLPI.psw`](file:///d:/DEMO/WF_Route_Ticket_GLPI.psw), replace HTTP calls with the native Python `ldap3` library or the Microsoft PowerShell ActiveDirectory module (`ActiveDirectory` RSAT).
2. **LDAP Connection String**:
   - Bind to LDAPS (`ldaps://dc01.bank.corp:636`) using a dedicated Domain Service Account.
3. **Attribute Mapping Equivalence**:
   - `sAMAccountName` $\rightarrow$ `sAMAccountName`
   - `employeeID` $\rightarrow$ `employeeID`
   - `mail` $\rightarrow$ `mail`
   - `userAccountControl` $\rightarrow$ `userAccountControl` (bitwise operations identical)
   - Unlock action $\rightarrow$ `Set-ADUser -Identity <user> -UnlockAccount` or LDAP modify `lockoutTime = 0`
   - Password reset action $\rightarrow$ `Set-ADAccountPassword` with `-Reset` followed by `Set-ADUser -ChangePasswordAtLogon $true` (`pwdLastSet = 0`)
4. **Service Account Permissions Delegation**:
   - Delegate **Reset User Passwords** and **Write lockoutTime** permissions on the target Organizational Unit (OU) to the automation service account. Do **not** assign Domain Admin privileges.

---

## 10. SupportFlo Offboarding Additions (summary)

Full details: README.md, section "Additions". All changes are additive.

- **Response metadata**: `/v1` writes return `observed_at` and echo `execution_id` (body or `X-Execution-Id`);
  `GET /v1/ad/accounts/<sam>` returns `observed_at`, `request_id`, `worker_id`.
- **Discovery**: items carry `match_status: CONFIRMED`; `name_collisions` lists same-name accounts of other workers as
  `AMBIGUOUS_NAME_ONLY`, `actionable: false` (never in `items`).
- **remove-groups**: optional `parameters.groups` (CNs/DNs); responses add `removed_groups` / `retained_groups`.
- **Faults**: `TIMEOUT_AFTER_MUTATION` (504 UNKNOWN_OUTCOME, change persisted), `PERMISSION_DENIED` (403, LDAP 50),
  `NOT_FOUND` (404, LDAP 32), `BUSY` (503, LDAP 51, Retry-After), alongside `HTTP_503` and `SUCCESS_NO_MUTATION`.
  New result codes: `UNKNOWN_OUTCOME`, `PERMISSION_DENIED`.
- **Reconciliation test admin**: `POST /api/ad/test/reenable/<sam>`, `POST /api/ad/test/recreate/<sam>` (actor
  `test-admin` in the audit trail).
- **Optional `AD_ADMIN_KEY`**: protects faults, reset and `/api/ad/test/*` with header `X-Admin-Key`; unset by default.

**Not modelled (real AD does not do this):** asynchronous operations (LDAP writes are synchronous), tenants,
employment scope (HR owns it), VPN live-session termination, badge / physical access.

---

### End of Documentation
*For support, troubleshooting, or feature enhancements, refer to the project repository in `D:\DEMO`.*

