# Microsoft Intune Graph API v1.0 Simulator & Admin Center

A self-contained Microsoft Intune simulator implementing Microsoft Graph REST API v1.0 endpoints (`/v1.0/deviceManagement/...`, `/v1.0/deviceAppManagement/...`, `/v1.0/users/{id}/managedDevices`), offboarding async device command tracking, BYOD safety policies, fault injection, and a live Web Admin Center on port `5001`.

## Quick Start
Run from this folder (bare `python` may not be on PATH; use the project virtual environment):
```cmd
cd D:\z_OtherProjects\Z_Simulators\Intune_Simulator
.venv\Scripts\python intune_rest_server.py
```
- **Web Portal:** http://127.0.0.1:5001/
- **Microsoft Graph Base URL:** `http://127.0.0.1:5001/v1.0/`
- **Complete Collected API Catalog (770 endpoints):** [INTUNE_API_DOCUMENTATION.md](INTUNE_API_DOCUMENTATION.md)

## Implemented Key API Groups
- **Managed Devices:** `GET/POST /v1.0/deviceManagement/managedDevices`, `GET/PATCH/DELETE .../managedDevices/{id}`, `GET /v1.0/users/{userId}/managedDevices`, `GET /v1.0/deviceManagement/managedDeviceOverview`, OData `$filter`, `$select`, `$top`, `$skip`, `$orderby`, `$count=true`
- **18 Remote Device Actions (`POST /v1.0/deviceManagement/managedDevices/{id}/{action}`):** `retire`, `wipe`, `remoteLock`, `resetPasscode`, `syncDevice`, `rebootNow`, `shutDown`, `locateDevice`, `bypassActivationLock`, `disableLostMode`, `requestRemoteAssistance`, `windowsDefenderScan`, `windowsDefenderUpdateSignatures`, `cleanWindowsDevice`, `deleteUserFromSharedAppleDevice`, `logoutSharedAppleDeviceActiveUser`, `recoverPasscode`, `updateWindowsDeviceAccount`
- **Async Operations & Offline Check-In:** `GET /v1.0/operations/{operation_id}`, `POST /v1/intune/devices/{id}/commands`, `POST /api/intune/devices/{id}/checkin`
- **Compliance & Configuration:** `/v1.0/deviceManagement/deviceCompliancePolicies`, `/v1.0/deviceManagement/deviceConfigurations`, `.../assign`, `.../deviceStatuses`
- **Apps, Autopilot, RBAC & Audit:** `/v1.0/deviceManagement/detectedApps`, `/v1.0/deviceAppManagement/mobileApps`, `/v1.0/deviceManagement/windowsAutopilotDeviceIdentities`, `/v1.0/deviceManagement/roleDefinitions`, `/v1.0/deviceManagement/auditEvents`
- **Fault Injection:** `POST /api/intune/devices/{id}/fault` (see below)

## SupportFlo offboarding role
Flagship worker **Rahul Mehta, EMP-10482** (`rahul.mehta@contoso.sim`), discovered by worker id only via `GET /v1/intune/devices?worker_id=EMP-10482`:

| Device | Serial | Ownership | State |
|---|---|---|---|
| `CORP-LAP-10482` - Dell Latitude 7450 (Autopilot `ap-10482-win`) | `PF4X10482` | company | **offline** - commands queue until check-in |
| `Rahul-iPhone15-BYOD` - iPhone 15 Pro | `DNPM10482IOS` | personal | online - retire only |
| `CORP-MOB-10482` - Samsung Galaxy S24 (corporate), Android Enterprise fully managed | `MOB-10482` | company | online (matches ServiceNow asset `SFD-10482-MOBILE`) |

`EMP-10483` (`Rahul S. Mehta`, `dev-10483-win`) is a same-name decoy: it must never match.

Data changes reach an existing `intune_directory.json` through `apply_data_fixes()` on load (additive, no reset; existing operations, audit and state are kept).

### Runtime command path - `POST /v1/intune/devices/{id}/commands`
Body: `command` (**required** - missing gives `400 COMMAND_REQUIRED`, unknown gives `400 UNSUPPORTED_COMMAND`; `lock` is accepted as an alias of `remoteLock`), optional `parameters`, `expected_worker_id` (`409 IDENTITY_MISMATCH`), `case_id`, `execution_id`, `callbackUrl`.
- **Idempotency-Key header:** a repeat returns the same operation (`idempotent_replay: true`), no duplicate command. The key is bound to the device and command it was first used with; reusing it for another device or command gives `409 IDEMPOTENCY_KEY_REUSED`.
- **BYOD wipe:** refused (`403 PolicyBlocked`) unless the admin policy toggle `allowByodFullWipe` (`POST /api/intune/settings`, portal checkbox) allows it. There is no per-request override (the old `forceByodWipe` parameter is ignored). Wipe on a personally-owned Android device is always refused (`400 WIPE_NOT_SUPPORTED_ON_PERSONAL_ANDROID`); use `retire`.
- **Response metadata:** every `/v1/...` response and every operation read (`/v1/operations/...`, `/v1.0/operations/...`) carries `request_id` and `observed_at` (also the `request-id` header; a `client-request-id` request header is echoed). Graph-shaped `/v1.0/deviceManagement` payloads are unchanged.

### Polling: `deviceActionResults`
Each managed device has a Graph-style `deviceActionResults` array (`actionName`, `actionState` = `pending` / `done` / `failed`, `startDateTime`, `lastUpdatedDateTime`, plus the simulator's `operationId`). It is kept in step with the operation queue: a command to an offline device is `pending` until check-in, then `done`; a command queued for a device that was already retired or wiped ends `failed`. Poll it like Graph:
`GET /v1.0/deviceManagement/managedDevices/{id}?$select=deviceActionResults`. The portal shows it under **Details** on each device.

### Callbacks (simulator convenience)
`callbackUrl` still works, and operations that use it carry `callbackMode: "SIMULATOR_CONVENIENCE"` and a `callbackNote`. **Real Intune does not push callbacks** - poll `deviceActionResults` instead. The callback is unsigned and sent once, with no retries.

### Fault injection - `POST /api/intune/devices/{id}/fault`
Body: `faultMode`, optional `count` (alias `occurrences`; fire N times, then the fault clears to `NONE`; omit to keep it until cleared) and `retryAfterSeconds` (for `HTTP_429`, default 5).

| faultMode | Effect |
|---|---|
| `NONE` | normal |
| `DELAY_UNTIL_DEVICE_ONLINE` | while offline, even `syncDevice` waits for check-in |
| `HTTP_503` | 503, nothing recorded |
| `HTTP_429` | 429 with a `Retry-After` header, nothing recorded |
| `SUCCESS_NO_MUTATION` | reports done, device state unchanged (false success: verify by read-back) |
| `TIMEOUT_AFTER_ACCEPT` | command **is** recorded, caller gets 504; a re-issue with the same Idempotency-Key returns the existing operation (no duplicate) |

The portal lets you set the count and Retry-After above the device table and shows how many firings are left.

## Real-product limits
The simulator follows these Microsoft Intune behaviours:
- **No push callbacks.** Microsoft Graph change notifications do not support Intune resources. Real clients poll the managedDevice `deviceActionResults` property; the callback here is only a demo convenience.
- **Actions apply only at check-in.** `remoteLock`, `retire` and `wipe` are applied the next time the device checks in; until then the action is `pending`. An offline laptop is never reported as locked or wiped early.
- **BYOD.** `retire` removes company data and is the option for personally owned devices. Wipe is not supported on Android Enterprise personally-owned work-profile devices, and a full wipe of other personal devices is blocked here unless the tenant admin policy allows it.

## Automated Tests
Unit tests (no server needed; each test uses a temporary data file):
```cmd
.venv\Scripts\python -m pytest -q
```
Live smoke test against a running server on port 5001 (re-seeds the demo data):
```cmd
.venv\Scripts\python test_simulator.py
```
