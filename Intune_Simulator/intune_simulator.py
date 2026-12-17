import json
import os
import random
import string
import threading
import urllib.request
import uuid
from datetime import datetime, timezone

# INTUNE_DB_FILE env (e.g. /data/intune_directory.json in Docker) overrides the default file next to this script.
INTUNE_DB_FILE = os.environ.get("INTUNE_DB_FILE") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "intune_directory.json"
)

# SupportFlo offboarding scenario: Rahul's Microsoft-tenant identity is the same UPN Entra ID and M365 use
# (contoso.sim); the worker id (EMP-10482) is the cross-system key. EMP-10483 is a same-name decoy.
RAHUL_UPN = "rahul.mehta@contoso.sim"
DECOY_DEVICE_ID = "dev-10483-win"
SUPPORTFLO_ACTOR = "supportflo-runtime"
# Rahul's company-owned corporate phone (matches the ServiceNow asset SFD-10482-MOBILE by serial).
RAHUL_MOBILE_DEVICE_ID = "dev-10482-and"
RAHUL_MOBILE_SERIAL = "MOB-10482"
RAHUL_LAPTOP_SERIAL = "PF4X10482"
RAHUL_LAPTOP_MODEL = "Dell Latitude 7450"  # matches the ServiceNow asset record
RAHUL_LAPTOP_MANUFACTURER = "Dell Inc."

FAULT_MODES = ("NONE", "DELAY_UNTIL_DEVICE_ONLINE", "HTTP_503", "HTTP_429", "SUCCESS_NO_MUTATION", "TIMEOUT_AFTER_ACCEPT")
DEFAULT_RETRY_AFTER_SECONDS = 5
CALLBACK_NOTE = ("Simulator convenience - real Intune does not push callbacks (Microsoft Graph change notifications "
                 "do not support Intune resources). Real clients poll the managedDevice deviceActionResults property.")
COMMAND_ALIASES = {"lock": "remoteLock"}

SUPPORTED_DEVICE_ACTIONS = {
    "retire",
    "wipe",
    "remoteLock",
    "resetPasscode",
    "syncDevice",
    "rebootNow",
    "shutDown",
    "locateDevice",
    "bypassActivationLock",
    "disableLostMode",
    "requestRemoteAssistance",
    "windowsDefenderScan",
    "windowsDefenderUpdateSignatures",
    "cleanWindowsDevice",
    "deleteUserFromSharedAppleDevice",
    "logoutSharedAppleDeviceActiveUser",
    "recoverPasscode",
    "updateWindowsDeviceAccount",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class IntuneSimulator:
    """
    Simulates Microsoft Intune via Microsoft Graph REST API v1.0 endpoints.
    Persists devices, compliance policies, device configurations, mobile apps,
    detected apps, Autopilot identities, role definitions, async operations,
    and audit events in a thread-safe JSON database.
    """

    def __init__(self, db_path: str = INTUNE_DB_FILE):
        self.db_path = os.path.abspath(db_path)
        self.lock = threading.RLock()
        self._last_mtime = 0.0
        self.data: dict = {}
        self.load_or_seed()

    def reload_if_changed(self) -> None:
        with self.lock:
            if not os.path.exists(self.db_path):
                return
            try:
                mtime = os.path.getmtime(self.db_path)
                if mtime != self._last_mtime:
                    with open(self.db_path, "r", encoding="utf-8") as f:
                        loaded = json.load(f)
                        if isinstance(loaded, dict) and "managedDevices" in loaded:
                            self.data = loaded
                    self._last_mtime = mtime
            except Exception:
                pass

    def load_or_seed(self) -> None:
        with self.lock:
            if os.path.exists(self.db_path):
                try:
                    with open(self.db_path, "r", encoding="utf-8") as f:
                        loaded = json.load(f)
                        if isinstance(loaded, dict) and "managedDevices" in loaded:
                            self.data = loaded
                            self._last_mtime = os.path.getmtime(self.db_path)
                            if self.apply_data_fixes():
                                self.save()
                            return
                except Exception as exc:
                    print(f"[Intune Simulator] Warning reading {self.db_path}: {exc}")
            self.seed_default_data()
            self.save()

    def save(self) -> bool:
        with self.lock:
            try:
                with open(self.db_path, "w", encoding="utf-8") as f:
                    json.dump(self.data, f, indent=2)
                self._last_mtime = os.path.getmtime(self.db_path)
                return True
            except Exception as exc:
                print(f"[Intune Simulator] Error saving database: {exc}")
                return False

    def _add_audit_event(
        self,
        activity: str,
        category: str,
        operation_type: str,
        result: str = "success",
        actor_upn: str = "intune.admin@bank.corp",
        target_id: str = "",
        target_name: str = "",
        details: str = "",
    ) -> dict:
        event = {
            "id": f"audit-{uuid.uuid4().hex[:12]}",
            "displayName": activity,
            "componentName": "IntuneSimulator",
            "activity": activity,
            "activityDateTime": utc_now_iso(),
            "activityType": f"{category}.{operation_type}",
            "activityOperationType": operation_type,
            "activityResult": result,
            "correlationId": str(uuid.uuid4()),
            "category": category,
            "actor": {
                "auditActorType": "ItPro",
                "userPrincipalName": actor_upn,
                "applicationDisplayName": "Microsoft Intune Portal / API",
            },
            "resources": [
                {
                    "resourceId": target_id,
                    "displayName": target_name,
                    "auditResourceType": category,
                }
            ],
            "details": details,
        }
        events = self.data.setdefault("auditEvents", [])
        events.insert(0, event)
        if len(events) > 500:
            del events[500:]
        return event

    def seed_default_data(self) -> None:
        now = utc_now_iso()
        devices = [
            self._make_device(
                device_id="dev-10482-win",
                user_id="usr-10482",
                worker_id="EMP-10482",
                upn=RAHUL_UPN,
                display_name="Rahul Mehta",
                email=RAHUL_UPN,
                device_name="CORP-LAP-10482",
                owner_type="company",
                os_name="Windows",
                os_version="10.0.22631.4317",
                model=RAHUL_LAPTOP_MODEL,
                manufacturer=RAHUL_LAPTOP_MANUFACTURER,
                serial=RAHUL_LAPTOP_SERIAL,
                compliance="compliant",
                online_status="offline",
                is_encrypted=True,
                is_supervised=True,
                enrolled="2025-02-14T09:00:00Z",
                last_sync="2026-12-10T11:20:00Z",
            ),
            self._make_device(
                device_id="dev-10482-ios",
                user_id="usr-10482",
                worker_id="EMP-10482",
                upn=RAHUL_UPN,
                display_name="Rahul Mehta",
                email=RAHUL_UPN,
                device_name="Rahul-iPhone15-BYOD",
                owner_type="personal",
                os_name="iOS",
                os_version="18.1.1",
                model="iPhone 15 Pro",
                manufacturer="Apple",
                serial="DNPM10482IOS",
                compliance="compliant",
                online_status="online",
                is_encrypted=True,
                is_supervised=False,
                enrolled="2025-05-01T10:15:00Z",
                last_sync=now,
            ),
            self._make_rahul_mobile(now),
            self._make_decoy_device(now),
            self._make_device(
                device_id="dev-101-win",
                user_id="usr-101",
                worker_id="EP_101",
                upn="hritik.sontakke@bank.corp",
                display_name="Hritik Sontakke",
                email="hritik.sontakke_cw@valuedx.com",
                device_name="VDX-LAP-HRITIK",
                owner_type="company",
                os_name="Windows",
                os_version="10.0.22631.4460",
                model="Latitude 5440",
                manufacturer="Dell Inc.",
                serial="DL5440EP101",
                compliance="compliant",
                online_status="online",
                is_encrypted=True,
                is_supervised=True,
                enrolled="2025-08-10T08:30:00Z",
                last_sync=now,
            ),
            self._make_device(
                device_id="dev-101-and",
                user_id="usr-101",
                worker_id="EP_101",
                upn="hritik.sontakke@bank.corp",
                display_name="Hritik Sontakke",
                email="hritik.sontakke_cw@valuedx.com",
                device_name="Pixel8-BYOD-Hritik",
                owner_type="personal",
                os_name="Android",
                os_version="15.0",
                model="Pixel 8",
                manufacturer="Google",
                serial="GPX8EP101",
                compliance="compliant",
                online_status="online",
                is_encrypted=True,
                is_supervised=False,
                enrolled="2025-09-12T12:00:00Z",
                last_sync=now,
            ),
            self._make_device(
                device_id="dev-102-mac",
                user_id="usr-102",
                worker_id="EP_102",
                upn="apoorva.giri@bank.corp",
                display_name="Apoorva Giri",
                email="apoorvagiri2003@gmail.com",
                device_name="VDX-MBP-APOORVA",
                owner_type="company",
                os_name="macOS",
                os_version="15.1",
                model="MacBook Pro 14 M3",
                manufacturer="Apple",
                serial="C02APOORVA102",
                compliance="compliant",
                online_status="online",
                is_encrypted=True,
                is_supervised=True,
                enrolled="2026-06-03T09:30:00Z",
                last_sync=now,
            ),
            self._make_device(
                device_id="dev-107-win",
                user_id="usr-107",
                worker_id="EP_107",
                upn="harsh.makadiya@bank.corp",
                display_name="Harsh Makadiya",
                email="harsh.makadiya@valuedx.com",
                device_name="VDX-LAP-HARSH",
                owner_type="company",
                os_name="Windows",
                os_version="10.0.22631.4317",
                model="EliteBook 840 G10",
                manufacturer="HP",
                serial="HP840EP107",
                compliance="compliant",
                online_status="online",
                is_encrypted=True,
                is_supervised=True,
                enrolled="2025-04-18T10:00:00Z",
                last_sync=now,
            ),
            self._make_device(
                device_id="dev-8785-win",
                user_id="usr-8785",
                worker_id="EP_8785",
                upn="cub8785@bank.corp",
                display_name="Priyadharshini",
                email="cub8785@bank.corp",
                device_name="BR-DESK-8785",
                owner_type="company",
                os_name="Windows",
                os_version="10.0.19045.4046",
                model="OptiPlex 7010",
                manufacturer="Dell Inc.",
                serial="DL70108785",
                compliance="noncompliant",
                online_status="online",
                is_encrypted=False,
                is_supervised=True,
                enrolled="2024-11-01T07:45:00Z",
                last_sync="2026-12-01T09:00:00Z",
            ),
            self._make_device(
                device_id="dev-105-win",
                user_id="usr-105",
                worker_id="EP_105",
                upn="ecggf@bank.corp",
                display_name="Staff ECGGF",
                email="ecggf@bank.corp",
                device_name="RA-LAP-ECGGF",
                owner_type="company",
                os_name="Windows",
                os_version="10.0.22631.3880",
                model="ThinkPad T14 Gen 4",
                manufacturer="LENOVO",
                serial="PF4TECGGF",
                compliance="inGracePeriod",
                online_status="offline",
                is_encrypted=True,
                is_supervised=True,
                enrolled="2025-07-20T11:00:00Z",
                last_sync="2026-12-11T16:10:00Z",
            ),
            self._make_device(
                device_id="dev-103-ios",
                user_id="usr-103",
                worker_id="EP_103",
                upn="mroq@bank.corp",
                display_name="Naresh Desai",
                email="mroq@bank.corp",
                device_name="BDM-IPAD-MROQ",
                owner_type="company",
                os_name="iOS",
                os_version="18.0",
                model="iPad Air M2",
                manufacturer="Apple",
                serial="DMPMROQ103",
                compliance="compliant",
                online_status="online",
                is_encrypted=True,
                is_supervised=True,
                enrolled="2025-03-10T06:20:00Z",
                last_sync=now,
            ),
            self._make_device(
                device_id="dev-104-win",
                user_id="usr-104",
                worker_id="EP_104",
                upn="lprpq@bank.corp",
                display_name="Lakshmi Priya L",
                email="lprpq@bank.corp",
                device_name="EGM-LAP-LPRPQ",
                owner_type="company",
                os_name="Windows",
                os_version="10.0.22631.4317",
                model="ProBook 450 G10",
                manufacturer="HP",
                serial="HP450LPRPQ",
                compliance="compliant",
                online_status="online",
                is_encrypted=True,
                is_supervised=True,
                enrolled="2025-01-22T09:10:00Z",
                last_sync=now,
            ),
        ]

        compliance_policies = [
            {
                "id": "pol-win11-baseline",
                "@odata.type": "#microsoft.graph.windows10CompliancePolicy",
                "displayName": "Corporate Windows 11 Security Baseline",
                "description": "Requires BitLocker encryption, Secure Boot, TPM, and minimum OS build.",
                "createdDateTime": "2025-01-10T08:00:00Z",
                "lastModifiedDateTime": now,
                "version": 3,
                "bitLockerEnabled": True,
                "secureBootEnabled": True,
                "passwordRequired": True,
                "passwordMinimumLength": 8,
                "osMinimumVersion": "10.0.22621",
                "assignments": [
                    {"id": "assign-pol-win11-all", "target": {"@odata.type": "#microsoft.graph.allDevicesAssignmentTarget"}}
                ],
                "scheduledActionsForRule": [
                    {
                        "ruleName": "PasswordRequired",
                        "scheduledActionConfigurations": [
                            {"actionType": "block", "gracePeriodHours": 24, "notificationTemplateId": ""}
                        ],
                    }
                ],
            },
            {
                "id": "pol-mobile-byod",
                "@odata.type": "#microsoft.graph.iosCompliancePolicy",
                "displayName": "iOS / Android BYOD App Protection & Compliance",
                "description": "Blocks jailbroken/rooted devices and requires 6-digit passcode + encryption.",
                "createdDateTime": "2025-02-01T10:00:00Z",
                "lastModifiedDateTime": now,
                "version": 2,
                "passcodeRequired": True,
                "passcodeMinimumLength": 6,
                "securityBlockJailbrokenDevices": True,
                "managedEmailProfileRequired": True,
                "assignments": [],
                "scheduledActionsForRule": [],
            },
        ]

        device_configurations = [
            {
                "id": "cfg-bitlocker-enc",
                "@odata.type": "#microsoft.graph.windows10EndpointProtectionConfiguration",
                "displayName": "Corporate BitLocker & Defender Endpoint Policy",
                "description": "Enforces AES-256 disk encryption and real-time Defender protection.",
                "createdDateTime": "2025-01-12T09:00:00Z",
                "lastModifiedDateTime": now,
                "version": 2,
                "bitLockerEncryptDevice": True,
                "defenderRequireRealTimeMonitoring": True,
                "assignments": [
                    {"id": "assign-cfg-bitlocker", "target": {"@odata.type": "#microsoft.graph.allDevicesAssignmentTarget"}}
                ],
            },
            {
                "id": "cfg-corp-wifi",
                "@odata.type": "#microsoft.graph.windowsWifiConfiguration",
                "displayName": "Bank-Corp 802.1X Enterprise Wi-Fi",
                "description": "Deploys corporate SCEP certificate Wi-Fi profile.",
                "createdDateTime": "2025-01-15T11:30:00Z",
                "lastModifiedDateTime": now,
                "version": 1,
                "networkName": "BankCorp-Secure",
                "ssid": "BankCorp-Secure",
                "connectAutomatically": True,
                "assignments": [],
            },
        ]

        detected_apps = [
            {"id": "app-det-m365", "displayName": "Microsoft 365 Apps for enterprise", "version": "16.0.17928.20156", "sizeInByte": 3240000000, "deviceCount": 6, "publisher": "Microsoft Corporation", "platform": "windows"},
            {"id": "app-det-edge", "displayName": "Microsoft Edge", "version": "131.0.2903.86", "sizeInByte": 412000000, "deviceCount": 8, "publisher": "Microsoft Corporation", "platform": "windows"},
            {"id": "app-det-teams", "displayName": "Microsoft Teams", "version": "24295.605.3225.8804", "sizeInByte": 285000000, "deviceCount": 9, "publisher": "Microsoft Corporation", "platform": "windows"},
            {"id": "app-det-ae", "displayName": "AutomationEdge Process Studio", "version": "7.5.0", "sizeInByte": 640000000, "deviceCount": 3, "publisher": "AutomationEdge", "platform": "windows"},
            {"id": "app-det-outlook", "displayName": "Microsoft Outlook Mobile", "version": "4.2446.0", "sizeInByte": 195000000, "deviceCount": 3, "publisher": "Microsoft Corporation", "platform": "ios"},
        ]

        mobile_apps = [
            {
                "id": "mapp-company-portal",
                "@odata.type": "#microsoft.graph.windowsUniversalAppX",
                "displayName": "Intune Company Portal",
                "description": "Self-service corporate app catalog and compliance status client.",
                "publisher": "Microsoft Corporation",
                "createdDateTime": "2025-01-05T08:00:00Z",
                "lastModifiedDateTime": now,
                "isFeatured": True,
                "publishingState": "published",
                "assignments": [
                    {"id": "massign-cp-1", "intent": "required", "target": {"@odata.type": "#microsoft.graph.allDevicesAssignmentTarget"}}
                ],
            },
            {
                "id": "mapp-anyconnect",
                "@odata.type": "#microsoft.graph.win32LobApp",
                "displayName": "Cisco Secure Client (AnyConnect VPN)",
                "description": "Corporate VPN client for remote access.",
                "publisher": "Cisco Systems",
                "createdDateTime": "2025-01-08T10:00:00Z",
                "lastModifiedDateTime": now,
                "isFeatured": False,
                "publishingState": "published",
                "assignments": [
                    {"id": "massign-vpn-1", "intent": "required", "target": {"@odata.type": "#microsoft.graph.allLicensedUsersAssignmentTarget"}}
                ],
            },
            {
                "id": "mapp-outlook-ios",
                "@odata.type": "#microsoft.graph.iosStoreApp",
                "displayName": "Microsoft Outlook",
                "description": "Managed corporate email client with MAM protection.",
                "publisher": "Microsoft Corporation",
                "createdDateTime": "2025-01-09T12:00:00Z",
                "lastModifiedDateTime": now,
                "isFeatured": True,
                "publishingState": "published",
                "assignments": [],
            },
        ]

        autopilot_devices = [
            {
                "id": "ap-10482-win",
                "deploymentProfileAssignmentStatus": "assignedInSync",
                "deploymentProfileAssignedDateTime": "2025-02-10T08:00:00Z",
                "groupTag": "Corporate-IT-Ops",
                "serialNumber": RAHUL_LAPTOP_SERIAL,
                "productKey": "",
                "manufacturer": RAHUL_LAPTOP_MANUFACTURER,
                "model": RAHUL_LAPTOP_MODEL,
                "enrollmentState": "enrolled",
                "lastContactedDateTime": "2026-12-10T11:20:00Z",
                "addressableUserName": RAHUL_UPN,
                "userPrincipalName": RAHUL_UPN,
                "managedDeviceId": "dev-10482-win",
            },
            {
                "id": "ap-101-win",
                "deploymentProfileAssignmentStatus": "assignedInSync",
                "deploymentProfileAssignedDateTime": "2025-08-05T08:00:00Z",
                "groupTag": "Engineering-Standard",
                "serialNumber": "DL5440EP101",
                "productKey": "",
                "manufacturer": "Dell Inc.",
                "model": "Latitude 5440",
                "enrollmentState": "enrolled",
                "lastContactedDateTime": now,
                "addressableUserName": "hritik.sontakke@bank.corp",
                "userPrincipalName": "hritik.sontakke@bank.corp",
                "managedDeviceId": "dev-101-win",
            },
        ]

        role_definitions = [
            {
                "id": "role-intune-admin",
                "displayName": "Intune Service Administrator",
                "description": "Full access to Intune device management, remote actions, compliance, and apps.",
                "isBuiltIn": True,
                "rolePermissions": [
                    {"resourceActions": [{"allowedResourceActions": ["Microsoft.Intune_ManagedDevices_Read", "Microsoft.Intune_ManagedDevices_Delete", "Microsoft.Intune_ManagedDevices_RemoteLock", "Microsoft.Intune_ManagedDevices_Retire", "Microsoft.Intune_ManagedDevices_Wipe"]}]}
                ],
            },
            {
                "id": "role-helpdesk",
                "displayName": "Help Desk Operator",
                "description": "Can sync, lock, reset passcode, and retire devices; cannot delete policies.",
                "isBuiltIn": True,
                "rolePermissions": [
                    {"resourceActions": [{"allowedResourceActions": ["Microsoft.Intune_ManagedDevices_Read", "Microsoft.Intune_ManagedDevices_RemoteLock", "Microsoft.Intune_ManagedDevices_SyncDevice", "Microsoft.Intune_ManagedDevices_ResetPasscode"]}]}
                ],
            },
        ]

        self.data = {
            "managedDevices": {d["id"]: d for d in devices},
            "deviceCompliancePolicies": {p["id"]: p for p in compliance_policies},
            "deviceConfigurations": {c["id"]: c for c in device_configurations},
            "detectedApps": {a["id"]: a for a in detected_apps},
            "mobileApps": {m["id"]: m for m in mobile_apps},
            "windowsAutopilotDeviceIdentities": {a["id"]: a for a in autopilot_devices},
            "roleDefinitions": {r["id"]: r for r in role_definitions},
            "operations": {},
            "auditEvents": [],
            "settings": {
                "allowByodFullWipe": False,
            },
        }
        self._add_audit_event(
            activity="Seed Default Intune Directory",
            category="Enrollment",
            operation_type="Create",
            details=f"Initialized {len(devices)} managed devices and policies.",
        )

    def _make_device(
        self,
        device_id: str,
        user_id: str,
        worker_id: str,
        upn: str,
        display_name: str,
        email: str,
        device_name: str,
        owner_type: str,
        os_name: str,
        os_version: str,
        model: str,
        manufacturer: str,
        serial: str,
        compliance: str = "compliant",
        online_status: str = "online",
        is_encrypted: bool = True,
        is_supervised: bool = True,
        enrolled: str | None = None,
        last_sync: str | None = None,
    ) -> dict:
        now = utc_now_iso()
        return {
            "id": device_id,
            "userId": user_id,
            "workerId": worker_id,
            "userPrincipalName": upn,
            "userDisplayName": display_name,
            "emailAddress": email,
            "deviceName": device_name,
            "managedDeviceName": f"{device_name}_{os_name}_{serial}",
            "managedDeviceOwnerType": owner_type,
            "operatingSystem": os_name,
            "osVersion": os_version,
            "model": model,
            "manufacturer": manufacturer,
            "serialNumber": serial,
            "imei": f"35{random.randint(1000000000000, 9999999999999)}" if os_name in ("iOS", "Android") else "",
            "enrolledDateTime": enrolled or now,
            "lastSyncDateTime": last_sync or now,
            "complianceState": compliance,
            "complianceGracePeriodExpirationDateTime": "2026-12-20T00:00:00Z" if compliance == "inGracePeriod" else "9999-12-31T23:59:59Z",
            "managementAgent": "mdm",
            "deviceEnrollmentType": "windowsAzureADJoin" if os_name == "Windows" else ("appleBulkWithUser" if os_name == "macOS" else "userEnrollment"),
            "deviceRegistrationState": "registered",
            "azureADRegistered": True,
            "azureADDeviceId": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{device_id}.intune.sim")),
            "isEncrypted": is_encrypted,
            "isSupervised": is_supervised,
            "jailBroken": "False" if os_name in ("iOS", "Android") else "Unknown",
            "managementState": "managed",
            "onlineStatus": online_status,
            "isLocked": False,
            "lostModeState": "disabled",
            "passcodeResetValue": None,
            "faultMode": "NONE",
            "deviceActionResults": [],
            "detectedAppIds": ["app-det-m365", "app-det-edge", "app-det-teams"] if os_name == "Windows" else (["app-det-outlook"] if os_name == "iOS" else []),
        }

    # -------------------- Lookup Helpers --------------------

    # ------------------------------------------------------------------ SupportFlo offboarding support
    def _make_decoy_device(self, now: str) -> dict:
        return self._make_device(
            device_id=DECOY_DEVICE_ID,
            user_id="usr-10483",
            worker_id="EMP-10483",
            upn="rahul.mehta2@contoso.sim",
            display_name="Rahul S. Mehta",
            email="rahul.mehta2@contoso.sim",
            device_name="CORP-LAP-10483",
            owner_type="company",
            os_name="Windows",
            os_version="10.0.22631.4317",
            model="Latitude 7440",
            manufacturer="Dell Inc.",
            serial="DL7440EMP10483",
            compliance="compliant",
            online_status="online",
            is_encrypted=True,
            is_supervised=True,
            enrolled="2025-03-03T09:00:00Z",
            last_sync=now,
        )

    def _make_rahul_mobile(self, now: str) -> dict:
        dev = self._make_device(
            device_id=RAHUL_MOBILE_DEVICE_ID,
            user_id="usr-10482",
            worker_id="EMP-10482",
            upn=RAHUL_UPN,
            display_name="Rahul Mehta",
            email=RAHUL_UPN,
            device_name="CORP-MOB-10482",
            owner_type="company",
            os_name="Android",
            os_version="15.0",
            model="Samsung Galaxy S24 (corporate)",
            manufacturer="Samsung",
            serial=RAHUL_MOBILE_SERIAL,
            compliance="compliant",
            online_status="online",
            is_encrypted=True,
            is_supervised=True,
            enrolled="2025-02-20T10:00:00Z",
            last_sync=now,
        )
        dev["deviceEnrollmentType"] = "androidEnterpriseFullyManaged"
        return dev

    def apply_data_fixes(self) -> bool:
        """Idempotent, additive fixes for a directory created by an older version (no reset needed):
        Rahul's devices carry his Entra/M365 UPN, the same-name decoy device exists, Rahul's corporate phone
        (MOB-10482) exists, his laptop model and Autopilot UPN match ServiceNow / Entra. Returns True if changed."""
        changed = False
        devices = self.data.setdefault("managedDevices", {})
        if not any((d.get("serialNumber") or "").upper() == RAHUL_MOBILE_SERIAL for d in devices.values()):
            devices[RAHUL_MOBILE_DEVICE_ID] = self._make_rahul_mobile(utc_now_iso())
            changed = True
        for dev in devices.values():
            if dev.get("workerId") == "EMP-10482":
                for key in ("userPrincipalName", "emailAddress"):
                    if dev.get(key) != RAHUL_UPN:
                        dev[key] = RAHUL_UPN
                        changed = True
            if (dev.get("serialNumber") or "").upper() == RAHUL_LAPTOP_SERIAL:
                for key, val in (("model", RAHUL_LAPTOP_MODEL), ("manufacturer", RAHUL_LAPTOP_MANUFACTURER)):
                    if dev.get(key) != val:
                        dev[key] = val
                        changed = True
        for ap in self.data.get("windowsAutopilotDeviceIdentities", {}).values():
            if (ap.get("serialNumber") or "").upper() == RAHUL_LAPTOP_SERIAL:
                for key, val in (("userPrincipalName", RAHUL_UPN), ("addressableUserName", RAHUL_UPN),
                                 ("model", RAHUL_LAPTOP_MODEL), ("manufacturer", RAHUL_LAPTOP_MANUFACTURER)):
                    if ap.get(key) != val:
                        ap[key] = val
                        changed = True
        if DECOY_DEVICE_ID not in devices:
            devices[DECOY_DEVICE_ID] = self._make_decoy_device(utc_now_iso())
            changed = True
        return changed

    def find_devices_by_worker(self, worker_id: str) -> list[dict]:
        """Discovery by the cross-system worker id only - never by name (a same-name colleague must not match)."""
        self.reload_if_changed()
        w = (worker_id or "").strip().upper()
        return [d for d in self.data.get("managedDevices", {}).values() if (d.get("workerId") or "").upper() == w]

    def issue_command_canonical(
        self,
        device_id: str,
        action: str,
        params: dict | None = None,
        callback_url: str | None = None,
        expected_worker_id: str | None = None,
        case_id: str | None = None,
        execution_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> tuple[int, dict]:
        """The runtime (SupportFlo) command path: identity check, idempotent replay, case correlation on the operation."""
        action = COMMAND_ALIASES.get(action, action)
        with self.lock:
            self.reload_if_changed()
            store = self.data.setdefault("idempotency", {})
            dev = self.find_device(device_id)
            target_id = dev["id"] if dev else device_id
            if idempotency_key and idempotency_key in store:
                saved = store[idempotency_key]
                # The key is bound to the device + command it was first used for (entries from older versions are
                # bound via the stored operation body).
                bound_dev = saved.get("device_id") or (saved.get("body") or {}).get("device_id")
                bound_cmd = saved.get("command") or (saved.get("body") or {}).get("action")
                if (bound_dev and bound_dev != target_id) or (bound_cmd and bound_cmd != action):
                    return 409, {"result_code": "CONFLICT", "reason": "IDEMPOTENCY_KEY_REUSED",
                                 "error": {"code": "Conflict",
                                           "message": f"Idempotency-Key was already used for {bound_cmd} on "
                                                      f"{bound_dev}; it cannot be reused for {action} on {target_id}."}}
                op = self.data.get("operations", {}).get(saved["body"].get("operation_id") or "")
                body = dict(op) if op else saved["body"]  # replay returns the current state of the same operation
                return saved["status"], {**body, "idempotent_replay": True}
            if dev and expected_worker_id and (dev.get("workerId") or "").upper() != expected_worker_id.strip().upper():
                self._add_audit_event(
                    activity=f"Remote Action {action}", category="RemoteAction", operation_type=action,
                    result="failure", actor_upn=SUPPORTFLO_ACTOR, target_id=dev["id"], target_name=dev["deviceName"],
                    details=f"Rejected: device belongs to {dev.get('workerId')}, request expected {expected_worker_id}"
                            + (f" (case {case_id})" if case_id else "") + ". No change made.",
                )
                self.save()
                return 409, {"result_code": "CONFLICT", "reason": "IDENTITY_MISMATCH",
                             "error": {"code": "Conflict", "message": "Device does not belong to the expected worker."}}
            # No per-request BYOD-wipe override exists: the admin policy toggle (settings.allowByodFullWipe) decides.
            params = {k: v for k, v in (params or {}).items() if k != "forceByodWipe"}
            status, body, op = self._issue_device_action(device_id, action, params=params, callback_url=callback_url)
            if op is not None:
                op.update({"case_id": case_id, "execution_id": execution_id, "requestedBy": SUPPORTFLO_ACTOR,
                           "expected_worker_id": expected_worker_id, "workerId": dev.get("workerId") if dev else None})
                if status < 300:
                    body = dict(op)
                if case_id:  # tag the audit row this command just wrote with the case id
                    for ev in self.data.get("auditEvents", [])[:3]:
                        if (ev.get("resources") or [{}])[0].get("resourceId") == op["device_id"]:
                            ev["actor"] = {**(ev.get("actor") or {}), "userPrincipalName": SUPPORTFLO_ACTOR}
                            ev["correlationId"] = case_id
                            break
            if idempotency_key and op is not None:
                # Accepted command (incl. TIMEOUT_AFTER_ACCEPT): a re-issue with this key returns the same operation.
                store[idempotency_key] = {"status": 202, "body": dict(op), "device_id": op["device_id"], "command": action}
            elif idempotency_key and status < 500 and status != 429:
                store[idempotency_key] = {"status": status, "body": body, "device_id": target_id, "command": action}
            self.save()
            return status, body

    def find_device(self, identifier: str) -> dict | None:
        self.reload_if_changed()
        if not identifier:
            return None
        ident = str(identifier).strip().lower()
        devices = self.data.get("managedDevices", {})
        if identifier in devices:
            return devices[identifier]
        for dev in devices.values():
            if (
                dev["id"].lower() == ident
                or dev["deviceName"].lower() == ident
                or dev["serialNumber"].lower() == ident
                or dev["azureADDeviceId"].lower() == ident
            ):
                return dev
        return None

    def find_devices_for_user(self, user_identifier: str) -> list[dict]:
        self.reload_if_changed()
        if not user_identifier:
            return []
        ident = str(user_identifier).strip().lower()
        prefix = ident.split("@")[0] if "@" in ident else ident
        matched = []
        for dev in self.data.get("managedDevices", {}).values():
            candidates = [
                str(dev.get("userId", "")).lower(),
                str(dev.get("workerId", "")).lower(),
                str(dev.get("userPrincipalName", "")).lower(),
                str(dev.get("emailAddress", "")).lower(),
                str(dev.get("userDisplayName", "")).lower(),
            ]
            upn_prefix = str(dev.get("userPrincipalName", "")).lower().split("@")[0]
            if ident in candidates or (prefix and prefix == upn_prefix):
                matched.append(dev)
        return matched

    # -------------------- Device CRUD --------------------

    def list_devices(self) -> list[dict]:
        self.reload_if_changed()
        devs = list(self.data.get("managedDevices", {}).values())
        devs.sort(key=lambda d: d.get("lastSyncDateTime", ""), reverse=True)
        return devs

    def create_device(self, payload: dict) -> dict:
        with self.lock:
            self.reload_if_changed()
            dev_id = (payload.get("id") or f"dev-{uuid.uuid4().hex[:8]}").strip()
            upn = (payload.get("userPrincipalName") or "user@bank.corp").strip()
            uname_part = upn.split("@")[0]
            device = self._make_device(
                device_id=dev_id,
                user_id=(payload.get("userId") or f"usr-{uname_part}").strip(),
                worker_id=(payload.get("workerId") or payload.get("employeeID") or f"EMP-{random.randint(1000,9999)}").strip(),
                upn=upn,
                display_name=(payload.get("userDisplayName") or uname_part.replace(".", " ").title()).strip(),
                email=(payload.get("emailAddress") or upn).strip(),
                device_name=(payload.get("deviceName") or f"DEV-{dev_id.upper()}").strip(),
                owner_type=(payload.get("managedDeviceOwnerType") or "company").strip().lower(),
                os_name=(payload.get("operatingSystem") or "Windows").strip(),
                os_version=(payload.get("osVersion") or "10.0.22631.4317").strip(),
                model=(payload.get("model") or "Corporate Workstation").strip(),
                manufacturer=(payload.get("manufacturer") or "Dell Inc.").strip(),
                serial=(payload.get("serialNumber") or f"SN{uuid.uuid4().hex[:8].upper()}").strip(),
                compliance=(payload.get("complianceState") or "compliant").strip(),
                online_status=(payload.get("onlineStatus") or "online").strip().lower(),
                is_encrypted=bool(payload.get("isEncrypted", True)),
                is_supervised=bool(payload.get("isSupervised", True)),
            )
            self.data["managedDevices"][dev_id] = device
            self._add_audit_event(
                activity="Enroll Managed Device",
                category="Enrollment",
                operation_type="Create",
                target_id=dev_id,
                target_name=device["deviceName"],
                details=f"Enrolled {device['operatingSystem']} ({device['managedDeviceOwnerType']}) for {upn}",
            )
            self.save()
            return device

    def update_device(self, device_id: str, payload: dict) -> tuple[bool, dict | str]:
        with self.lock:
            self.reload_if_changed()
            dev = self.find_device(device_id)
            if not dev:
                return False, f"Managed device '{device_id}' not found."
            updatable = [
                "deviceName", "managedDeviceName", "managedDeviceOwnerType",
                "userId", "workerId", "userPrincipalName", "userDisplayName",
                "emailAddress", "operatingSystem", "osVersion", "model",
                "manufacturer", "serialNumber", "complianceState",
                "onlineStatus", "isEncrypted", "isSupervised", "faultMode",
                "managementState", "isLocked",
            ]
            for field in updatable:
                if field in payload and payload[field] is not None:
                    dev[field] = payload[field]
            self._add_audit_event(
                activity="Update Managed Device",
                category="Device",
                operation_type="Patch",
                target_id=dev["id"],
                target_name=dev["deviceName"],
                details=f"Updated fields: {', '.join(k for k in payload.keys() if k in updatable)}",
            )
            self.save()
            return True, dev

    def delete_device(self, device_id: str) -> tuple[bool, str]:
        with self.lock:
            self.reload_if_changed()
            dev = self.find_device(device_id)
            if not dev:
                return False, f"Managed device '{device_id}' not found."
            real_id = dev["id"]
            name = dev["deviceName"]
            del self.data["managedDevices"][real_id]
            self._add_audit_event(
                activity="Delete Managed Device",
                category="Device",
                operation_type="Delete",
                target_id=real_id,
                target_name=name,
                details="Removed device record from Intune directory.",
            )
            self.save()
            return True, f"Device '{name}' ({real_id}) deleted."

    # -------------------- Remote Actions & Async Lifecycle --------------------

    def _apply_action_effect(self, dev: dict, action: str, params: dict) -> str:
        now = utc_now_iso()
        if action == "retire":
            dev["managementState"] = "retired"
            dev["complianceState"] = "unknown"
            return "Corporate data, profiles, and managed apps removed; personal data preserved."
        if action == "wipe":
            dev["managementState"] = "wiped"
            dev["isLocked"] = True
            return "Factory reset wipe executed on device."
        if action == "remoteLock":
            dev["isLocked"] = True
            return "Device remotely locked."
        if action == "resetPasscode":
            new_pin = "".join(random.choices(string.digits, k=6))
            dev["passcodeResetValue"] = new_pin
            return f"Passcode reset completed. Temporary PIN: {new_pin}"
        if action == "recoverPasscode":
            pin = dev.get("passcodeResetValue") or "".join(random.choices(string.digits, k=6))
            dev["passcodeResetValue"] = pin
            return f"Recovered passcode: {pin}"
        if action == "syncDevice":
            dev["lastSyncDateTime"] = now
            return "Device synced with Intune."
        if action == "rebootNow":
            return "Device reboot executed."
        if action == "shutDown":
            dev["onlineStatus"] = "offline"
            return "Device shut down."
        if action == "locateDevice":
            return "Device located at 18.5204 N, 73.8567 E (simulated)."
        if action == "bypassActivationLock":
            return "Activation Lock bypass code issued."
        if action == "disableLostMode":
            dev["lostModeState"] = "disabled"
            return "Lost mode disabled."
        if action == "windowsDefenderScan":
            return f"Windows Defender scan ({'Quick' if params.get('quickScan', True) else 'Full'}) completed: 0 threats."
        if action == "windowsDefenderUpdateSignatures":
            return "Windows Defender signatures updated."
        if action == "cleanWindowsDevice":
            dev["managementState"] = "retired"
            return "Windows device refreshed (Fresh Start)."
        return f"Action '{action}' executed."

    def _send_callback(self, op: dict) -> None:
        cb_url = op.get("callbackUrl")
        if not cb_url:
            return
        payload = json.dumps({
            "event_id": f"cb-intune-{uuid.uuid4().hex[:8]}",
            "operation_id": op["operation_id"],
            "device_id": op["device_id"],
            "action": op["action"],
            "state": op["status"],
            "occurred_at": utc_now_iso(),
        }).encode("utf-8")
        op_id = op["operation_id"]
        op["callbackDelivered"] = None  # delivery in progress

        def deliver() -> None:
            # Sent off the request thread and outside the store lock: the receiver usually reads the operation back
            # straight away (as the design requires), which must not wait for this callback to time out.
            ok, err = True, None
            try:
                req = urllib.request.Request(cb_url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=10):
                    pass
            except Exception as exc:  # noqa: BLE001
                ok, err = False, str(exc)
            with self.lock:
                cur = self.data.get("operations", {}).get(op_id)
                if cur is not None:
                    cur["callbackDelivered"] = ok
                    if err:
                        cur["callbackError"] = err
                    else:
                        cur.pop("callbackError", None)
                    self.save()

        if getattr(self, "sync_callbacks", False):  # tests
            deliver()
        else:
            threading.Thread(target=deliver, name=f"intune-callback-{op_id}", daemon=True).start()

    def _new_operation(self, dev: dict, action: str, params: dict, callback_url: str | None,
                       status: str, action_state: str, message: str, now: str) -> dict:
        op = {
            "operation_id": f"intune-op-{uuid.uuid4().hex[:10]}",
            "device_id": dev["id"],
            "deviceName": dev["deviceName"],
            "action": action,
            "params": params,
            "status": status,
            "actionState": action_state,
            "createdDateTime": now,
            "lastUpdatedDateTime": now,
            "callbackUrl": callback_url,
            "message": message,
        }
        if callback_url:
            op["callbackMode"] = "SIMULATOR_CONVENIENCE"
            op["callbackNote"] = CALLBACK_NOTE
        self.data.setdefault("operations", {})[op["operation_id"]] = op
        # Real Intune exposes action progress on the managedDevice itself (deviceActionResults) - that is what a
        # Graph client polls. Each record is tied to its operation so the two views never disagree.
        dev.setdefault("deviceActionResults", []).append({
            "actionName": action,
            "actionState": action_state,
            "startDateTime": now,
            "lastUpdatedDateTime": now,
            "operationId": op["operation_id"],
        })
        return op

    @staticmethod
    def _sync_action_result(dev: dict, op: dict) -> None:
        for rec in dev.get("deviceActionResults", []):
            if rec.get("operationId") == op["operation_id"]:
                rec["actionState"] = op["actionState"]
                rec["lastUpdatedDateTime"] = op["lastUpdatedDateTime"]

    @staticmethod
    def _consume_fault(dev: dict) -> None:
        """A fault armed with an occurrence count fires that many times, then clears itself."""
        remaining = dev.get("faultRemaining")
        if isinstance(remaining, int):
            remaining -= 1
            if remaining <= 0:
                dev["faultMode"] = "NONE"
                dev["faultRemaining"] = None
            else:
                dev["faultRemaining"] = remaining

    def set_fault(self, device_id: str, fault_mode: str, count: int | None = None,
                  retry_after_seconds: int | None = None) -> tuple[bool, dict | str]:
        with self.lock:
            self.reload_if_changed()
            dev = self.find_device(device_id)
            if not dev:
                return False, f"Managed device '{device_id}' not found."
            dev["faultMode"] = fault_mode
            dev["faultRemaining"] = count if (fault_mode != "NONE" and count) else None
            dev["faultRetryAfterSeconds"] = retry_after_seconds  # None = default Retry-After
            self._add_audit_event(
                activity="Set Simulator Fault", category="Device", operation_type="Patch",
                target_id=dev["id"], target_name=dev["deviceName"],
                details=f"faultMode={fault_mode}" + (f", fires {count} time(s) then clears" if dev["faultRemaining"] else ""),
            )
            self.save()
            return True, dev

    def issue_device_action(
        self,
        device_id: str,
        action: str,
        params: dict | None = None,
        callback_url: str | None = None,
    ) -> tuple[int, dict]:
        status, body, _op = self._issue_device_action(device_id, action, params, callback_url)
        return status, body

    def _issue_device_action(
        self,
        device_id: str,
        action: str,
        params: dict | None = None,
        callback_url: str | None = None,
    ) -> tuple[int, dict, dict | None]:
        """Returns (http status, response body, the recorded operation or None). The operation is returned
        separately because TIMEOUT_AFTER_ACCEPT records a command but answers 504 without it."""
        params = params or {}
        if action not in SUPPORTED_DEVICE_ACTIONS:
            return 400, {
                "error": {
                    "code": "BadRequest",
                    "message": f"Unsupported Intune remote action '{action}'.",
                }
            }, None

        with self.lock:
            self.reload_if_changed()
            dev = self.find_device(device_id)
            if not dev:
                return 404, {
                    "error": {
                        "code": "ResourceNotFound",
                        "message": f"Managed device '{device_id}' not found.",
                    }
                }, None

            fault = dev.get("faultMode", "NONE")
            if fault == "HTTP_503":
                self._consume_fault(dev)
                self._add_audit_event(
                    activity=f"Remote Action {action}",
                    category="RemoteAction",
                    operation_type=action,
                    result="failure",
                    target_id=dev["id"],
                    target_name=dev["deviceName"],
                    details="Simulated fault HTTP_503 Service Unavailable.",
                )
                self.save()
                return 503, {
                    "error": {
                        "code": "ServiceUnavailable",
                        "message": "Simulated transient Intune service unavailability (HTTP_503).",
                    }
                }, None

            if fault == "HTTP_429":
                retry_after = int(dev.get("faultRetryAfterSeconds") or DEFAULT_RETRY_AFTER_SECONDS)
                self._consume_fault(dev)
                self._add_audit_event(
                    activity=f"Remote Action {action}",
                    category="RemoteAction",
                    operation_type=action,
                    result="failure",
                    target_id=dev["id"],
                    target_name=dev["deviceName"],
                    details="Simulated fault HTTP_429 Too Many Requests.",
                )
                self.save()
                return 429, {
                    "error": {
                        "code": "TooManyRequests",
                        "message": f"Simulated Microsoft Graph throttling (HTTP_429). Retry after {retry_after} seconds.",
                        "retryAfterSeconds": retry_after,
                    }
                }, None

            is_personal = dev.get("managedDeviceOwnerType") == "personal"
            # Real product limit: wipe is not supported on Android Enterprise personally-owned work-profile devices.
            if action == "wipe" and is_personal and dev.get("operatingSystem") == "Android":
                self._add_audit_event(
                    activity=f"Remote Action {action}", category="RemoteAction", operation_type=action,
                    result="failure", target_id=dev["id"], target_name=dev["deviceName"],
                    details="Wipe is not supported on personally-owned Android work-profile devices. Use 'retire'.",
                )
                self.save()
                return 400, {
                    "error": {
                        "code": "BadRequest",
                        "reason": "WIPE_NOT_SUPPORTED_ON_PERSONAL_ANDROID",
                        "message": "Wipe is not supported on Android Enterprise personally-owned work-profile devices. Use 'retire' to remove company data.",
                    }
                }, None

            # Policy Guard: prohibit full wipe on personal (BYOD) devices unless the admin policy toggle allows it.
            # No per-request override: a runtime caller cannot bypass the tenant setting.
            allow_byod_wipe = bool(self.data.get("settings", {}).get("allowByodFullWipe", False))
            if action == "wipe" and is_personal and not allow_byod_wipe:
                self._add_audit_event(
                    activity=f"Remote Action {action}",
                    category="RemoteAction",
                    operation_type=action,
                    result="failure",
                    target_id=dev["id"],
                    target_name=dev["deviceName"],
                    details="Blocked full wipe on personal (BYOD) device by policy. Use 'retire' instead.",
                )
                self.save()
                return 403, {
                    "error": {
                        "code": "PolicyBlocked",
                        "message": "Full wipe is prohibited on personal (BYOD) devices by corporate policy. Use 'retire' to remove corporate data only.",
                    }
                }, None

            op = self._accept_action(dev, action, params, callback_url, fault)

            if fault == "TIMEOUT_AFTER_ACCEPT":
                self._consume_fault(dev)
                self._add_audit_event(
                    activity=f"Remote Action {action}", category="RemoteAction", operation_type=action,
                    result="failure", target_id=dev["id"], target_name=dev["deviceName"],
                    details=f"Simulated fault TIMEOUT_AFTER_ACCEPT: command recorded as {op['operation_id']} "
                            f"({op['status']}) but the caller receives 504.",
                )
                self.save()
                return 504, {
                    "error": {
                        "code": "GatewayTimeout",
                        "message": "Simulated timeout after the command was accepted (TIMEOUT_AFTER_ACCEPT). "
                                   "The command may have been recorded: re-issue with the same Idempotency-Key "
                                   "or poll the device's deviceActionResults.",
                    }
                }, op
            return 202, op, op

    def _accept_action(self, dev: dict, action: str, params: dict, callback_url: str | None, fault: str) -> dict:
        """Records an accepted command: queued while the device is offline, applied now if it is online."""
        now = utc_now_iso()
        if fault == "SUCCESS_NO_MUTATION":
            self._consume_fault(dev)
            # Simulates false-success response where read-back shows state did NOT change
            op = self._new_operation(dev, action, params, callback_url, "COMPLETED", "done",
                                     "Command accepted (simulated SUCCESS_NO_MUTATION: state unchanged).", now)
            self.save()
            return op

        offline = dev.get("onlineStatus") == "offline"
        is_delayed = (offline and action != "syncDevice") or (fault == "DELAY_UNTIL_DEVICE_ONLINE" and offline)
        if fault == "DELAY_UNTIL_DEVICE_ONLINE" and offline:
            self._consume_fault(dev)

        if is_delayed:
            if action == "retire":
                dev["managementState"] = "retireIssued"
            elif action == "wipe":
                dev["managementState"] = "wipeIssued"
            op = self._new_operation(
                dev, action, params, callback_url, "PENDING", "pending",
                f"Device '{dev['deviceName']}' is offline. Action '{action}' queued as PENDING until device check-in.",
                now,
            )
            self._add_audit_event(
                activity=f"Queue Remote Action {action}",
                category="RemoteAction",
                operation_type=action,
                result="pending",
                target_id=dev["id"],
                target_name=dev["deviceName"],
                details=op["message"],
            )
            self.save()
            return op

        # Device is online: execute immediately
        detail_msg = self._apply_action_effect(dev, action, params)
        op = self._new_operation(dev, action, params, callback_url, "COMPLETED", "done", detail_msg, now)
        self._add_audit_event(
            activity=f"Execute Remote Action {action}",
            category="RemoteAction",
            operation_type=action,
            result="success",
            target_id=dev["id"],
            target_name=dev["deviceName"],
            details=detail_msg,
        )
        self.save()
        if callback_url:
            self._send_callback(op)
            self.save()
        return op

    def checkin_device(self, device_id: str) -> tuple[bool, dict]:
        """Simulates a device coming online and checking in with Intune, flushing pending commands."""
        with self.lock:
            self.reload_if_changed()
            dev = self.find_device(device_id)
            if not dev:
                return False, {"error": f"Device '{device_id}' not found."}
            now = utc_now_iso()
            # A device that was already retired/wiped before this check-in is no longer managed: queued commands
            # cannot be delivered to it and end as failed.
            unmanaged = dev.get("managementState") in ("retired", "wiped")
            dev["onlineStatus"] = "online"
            dev["lastSyncDateTime"] = now

            completed_ops = []
            for op in self.data.get("operations", {}).values():
                if op.get("device_id") == dev["id"] and op.get("status") == "PENDING":
                    if unmanaged:
                        op["status"] = "FAILED"
                        op["actionState"] = "failed"
                        op["message"] = f"Not applied: device is {dev.get('managementState')} and no longer managed."
                        result = "failure"
                    else:
                        msg = self._apply_action_effect(dev, op["action"], op.get("params") or {})
                        op["status"] = "COMPLETED"
                        op["actionState"] = "done"
                        op["message"] = f"Applied upon device check-in: {msg}"
                        result = "success"
                    op["lastUpdatedDateTime"] = now
                    self._sync_action_result(dev, op)
                    completed_ops.append(op)
                    ev = self._add_audit_event(
                        activity=f"Complete Pending Action {op['action']}",
                        category="RemoteAction",
                        operation_type=op["action"],
                        result=result,
                        target_id=dev["id"],
                        target_name=dev["deviceName"],
                        details=op["message"],
                    )
                    if op.get("case_id"):
                        ev["correlationId"] = op["case_id"]

            # Older records (written before records carried an operationId) are settled as before.
            for rec in dev.get("deviceActionResults", []):
                if rec.get("actionState") == "pending" and not rec.get("operationId"):
                    rec["actionState"] = "done"
                    rec["lastUpdatedDateTime"] = now

            self._add_audit_event(
                activity="Device Check-In",
                category="Device",
                operation_type="Sync",
                result="success",
                target_id=dev["id"],
                target_name=dev["deviceName"],
                details=f"Device came online and completed {len(completed_ops)} pending action(s).",
            )
            self.save()

            for op in completed_ops:
                if op.get("callbackUrl"):
                    self._send_callback(op)
            if completed_ops:
                self.save()

            return True, {
                "device": dev,
                "completed_operations": completed_ops,
                "message": f"Device '{dev['deviceName']}' checked in online; {len(completed_ops)} pending command(s) completed.",
            }

    # -------------------- Overview & Generic Collection Helpers --------------------

    def get_managed_device_overview(self) -> dict:
        self.reload_if_changed()
        devs = list(self.data.get("managedDevices", {}).values())
        os_counts = {
            "androidCount": sum(1 for d in devs if d.get("operatingSystem") == "Android"),
            "iosCount": sum(1 for d in devs if d.get("operatingSystem") == "iOS"),
            "macOSCount": sum(1 for d in devs if d.get("operatingSystem") == "macOS"),
            "windowsCount": sum(1 for d in devs if d.get("operatingSystem") == "Windows"),
            "windowsMobileCount": 0,
        }
        return {
            "id": "managedDeviceOverview",
            "enrolledDeviceCount": len(devs),
            "mdmEnrolledCount": sum(1 for d in devs if d.get("managementAgent") == "mdm"),
            "dualEnrolledDeviceCount": 0,
            "deviceOperatingSystemSummary": os_counts,
            "deviceExchangeAccessStateSummary": {
                "allowedDeviceCount": sum(1 for d in devs if d.get("complianceState") == "compliant"),
                "blockedDeviceCount": sum(1 for d in devs if d.get("complianceState") == "noncompliant"),
                "quarantinedDeviceCount": 0,
                "unknownDeviceCount": sum(1 for d in devs if d.get("complianceState") == "unknown"),
                "unavailableDeviceCount": 0,
            },
        }

    def list_collection(self, key: str) -> list[dict]:
        self.reload_if_changed()
        val = self.data.get(key, {})
        if isinstance(val, dict):
            return list(val.values())
        return list(val)

    def get_item(self, key: str, item_id: str) -> dict | None:
        self.reload_if_changed()
        col = self.data.get(key, {})
        return col.get(item_id)

    def create_item(self, key: str, payload: dict, id_prefix: str = "item") -> dict:
        with self.lock:
            self.reload_if_changed()
            item_id = (payload.get("id") or f"{id_prefix}-{uuid.uuid4().hex[:8]}").strip()
            now = utc_now_iso()
            item = {**payload, "id": item_id}
            item.setdefault("createdDateTime", now)
            item["lastModifiedDateTime"] = now
            self.data.setdefault(key, {})[item_id] = item
            self._add_audit_event(
                activity=f"Create {key}",
                category=key,
                operation_type="Create",
                target_id=item_id,
                target_name=item.get("displayName", item_id),
            )
            self.save()
            return item

    def update_item(self, key: str, item_id: str, payload: dict) -> dict | None:
        with self.lock:
            self.reload_if_changed()
            col = self.data.get(key, {})
            if item_id not in col:
                return None
            col[item_id].update({k: v for k, v in payload.items() if k != "id"})
            col[item_id]["lastModifiedDateTime"] = utc_now_iso()
            self._add_audit_event(
                activity=f"Update {key}",
                category=key,
                operation_type="Patch",
                target_id=item_id,
                target_name=col[item_id].get("displayName", item_id),
            )
            self.save()
            return col[item_id]

    def delete_item(self, key: str, item_id: str) -> bool:
        with self.lock:
            self.reload_if_changed()
            col = self.data.get(key, {})
            if item_id not in col:
                return False
            name = col[item_id].get("displayName", item_id)
            del col[item_id]
            self._add_audit_event(
                activity=f"Delete {key}",
                category=key,
                operation_type="Delete",
                target_id=item_id,
                target_name=name,
            )
            self.save()
            return True
