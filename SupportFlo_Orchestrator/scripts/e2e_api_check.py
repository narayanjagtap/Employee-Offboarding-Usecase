"""End-to-end API check of the Demo V1 stack (7 simulators + real ServiceNow) through the orchestrator.

Drives Rahul Mehta's (EMP-10482) case with the python executor: reset -> start -> approve HITL -> demo shortcuts for the
human/physical steps -> closed. Then reads every simulator back independently (shared demo token) and prints a
PASS/FAIL line per assertion. Run:  .venv\\Scripts\\python scripts\\e2e_api_check.py
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import httpx

ORCH = "http://127.0.0.1:8000"
EMP = "EMP-10482"
SIM = {"workday": "http://127.0.0.1:8040", "entra": "http://127.0.0.1:8030", "m365": "http://127.0.0.1:8020",
       "intune": "http://127.0.0.1:5001", "payroll": "http://127.0.0.1:8060", "ad": "http://127.0.0.1:5000",
       "cyberark": "http://127.0.0.1:8070"}


def env_token() -> str:
    for line in (Path(__file__).resolve().parents[1] / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("SIM_SHARED_DEMO_TOKEN="):
            return line.split("=", 1)[1].strip()
    return os.environ.get("SIM_SHARED_DEMO_TOKEN", "")


TOK = env_token()
H = {"Authorization": f"Bearer {TOK}"}
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def get(sys_: str, path: str, **kw):
    r = httpx.get(SIM[sys_] + path, headers=H, timeout=30, **kw)
    r.raise_for_status()
    return r.json()


def orch(method: str, path: str, **kw):
    r = httpx.request(method, ORCH + path, timeout=180, **kw)
    if r.status_code >= 400:
        raise RuntimeError(f"{method} {path} -> {r.status_code} {r.text[:300]}")
    return r.json()


def drive() -> str:
    print("== reset all simulators + ServiceNow demo data")
    orch("POST", "/api/scenario/reset", json={"notice_complete": True})
    case = orch("POST", "/api/cases", json={"employee_id": EMP, "executor": "python"})
    cid = case.get("case_id") or case.get("case", {}).get("case_id")
    print("case", cid)
    shortcuts_done: set[str] = set()
    deadline = time.time() + 600
    while time.time() < deadline:
        c = orch("GET", f"/api/cases/{cid}")
        status, phase = c["status"], c.get("phase")
        for t in [t for t in c.get("hitl", []) if t["status"] == "PENDING"]:
            print(f"   approve HITL {t['checkpoint']}")
            orch("POST", f"/api/hitl/{t['task_id']}/decision", json={"decision": "APPROVED", "by": "e2e-check"})
        if status == "CLOSED":
            return cid
        if status in ("HALTED", "WAITING", "ATTENTION", "RUNNING") or True:
            if phase and "KT" in phase and "kt" not in shortcuts_done and c.get("ticket_sys_id"):
                print("   shortcut: manager approves KT in ServiceNow"); orch("POST", f"/api/scenario/cases/{cid}/kt/approve")
                shortcuts_done.add("kt")
            if phase and "Device" in phase and "dev" not in shortcuts_done:
                print("   shortcut: devices returned + laptop checks in")
                orch("POST", "/api/scenario/devices/returned", json={})
                for d in get("intune", "/v1/intune/devices", params={"worker_id": EMP}).get("items", []):
                    if d.get("onlineStatus") != "online":
                        orch("POST", f"/api/scenario/intune/{d['id']}/online")
                shortcuts_done.add("dev")
            if phase and "Settlement" in phase and "pay" not in shortcuts_done:
                print("   shortcut: finance approvals + partner payment confirmation")
                try:
                    orch("POST", f"/api/scenario/payroll/{EMP}/approve-clearance")
                    time.sleep(3)
                    orch("POST", f"/api/scenario/payroll/{EMP}/complete-payment")
                    shortcuts_done.add("pay")
                except RuntimeError as e:
                    print("   (payroll not ready yet)", str(e)[:120])
            if status in ("HALTED", "ATTENTION"):
                orch("POST", f"/api/cases/{cid}/recheck")
        print(f"   status={status} phase={phase}")
        time.sleep(4)
    raise SystemExit(f"case {cid} did not close in time")


def verify(cid: str) -> None:
    print("\n== independent read-back per simulator")
    c = orch("GET", f"/api/cases/{cid}")
    check("Orchestrator: case CLOSED", c["status"] == "CLOSED", c["status"])
    fails = [e for e in c["events"] if e["status"] == "FAILED"]
    check("Orchestrator: no FAILED timeline events", not fails, "; ".join(e["step"] for e in fails)[:200])

    # Workday
    reqs = get("workday", "/v1/workday/offboarding-requests", params={"status": "all"})
    items = reqs.get("data", reqs.get("items", reqs if isinstance(reqs, list) else []))
    r = next((i for i in items if i.get("employee_id") == EMP), {})
    check("Workday: offboarding status COMPLETED", str(r.get("offboarding_status", "")).upper() == "COMPLETED",
          str(r.get("offboarding_status")))
    check("Workday: exit documents checklist present", len(r.get("exit_documents") or []) >= 5,
          f"{len(r.get('exit_documents') or [])} docs, personal email verified={r.get('personal_email_verified')}")

    # Entra
    acct = get("entra", "/v1/apps/entra/accounts", params={"worker_id": EMP})["items"][0]
    aid = acct["account_id"]
    a = get("entra", f"/v1/apps/entra/accounts/{aid}")
    enabled = a.get("account_enabled", a.get("sign_in_allowed", a.get("enabled")))
    check("Entra: sign-in blocked", enabled is False, f"account_enabled={enabled}")
    groups = get("entra", f"/v1/apps/entra/accounts/{aid}/groups")["items"]
    check("Entra: only dynamic group memberships remain", all(g["membership_type"] == "Dynamic" for g in groups),
          ", ".join(f"{g['display_name']}({g['membership_type']})" for g in groups) or "none")
    apps = get("entra", f"/v1/apps/entra/accounts/{aid}/app-assignments")["items"]
    check("Entra: SSO app assignments removed", not apps, ", ".join(x["resource_display_name"] for x in apps) or "none")
    ents = [e for e in get("entra", f"/v1/apps/entra/accounts/{aid}/entitlements")["items"] if e.get("status") in ("Active", "Eligible")]
    check("Entra: no active/eligible directory roles except group-inherited", all(e.get("assignment_kind", "").lower().startswith("group") or
          e.get("member_type") == "Group" for e in ents), ", ".join(e.get("role_display_name", "") for e in ents) or "none")
    guests = get("entra", f"/v1/apps/entra/accounts/{aid}/sponsored-guests")["items"]
    check("Entra: no guests still sponsored by the leaver", not guests, ", ".join(g.get("user_principal_name", "") for g in guests) or "none")

    # AD
    for sam in ("rmehta", "rmehta-admin"):
        x = get("ad", f"/v1/ad/accounts/{sam}")
        check(f"AD: {sam} disabled and in Disabled Users OU", x.get("enabled") is False and "Disabled" in str(x.get("distinguishedName", x.get("dn", ""))),
              f"enabled={x.get('enabled')} groups={x.get('memberOf')}")
    d = get("ad", "/v1/ad/accounts/rmehta2")
    check("AD: same-name decoy rmehta2 (EMP-10483) untouched", d.get("enabled") is True, f"enabled={d.get('enabled')}")

    # M365 + Purview
    holds = get("m365", f"/v1/purview/workers/{EMP}/holds")
    check("Purview: active legal hold read", holds.get("has_active_hold") is True, ",".join(h["hold_id"] for h in holds["holds"]))
    pres = get("m365", f"/v1/purview/workers/{EMP}/preservation")
    check("Purview: preservation verified", pres.get("all_verified") is True)
    lic = get("m365", f"/v1/m365/workers/{EMP}/licenses")
    litems = lic.get("items", lic.get("licenses", []))
    check("M365: licences retained under hold (not reclaimed)", litems and all(l.get("state", l.get("status")) != "RECLAIMED" for l in litems),
          ", ".join(f"{l.get('sku')}={l.get('state', l.get('status'))}" for l in litems))
    mt = get("m365", f"/v1/m365/workers/{EMP}/calendar/organized-meetings")["meetings"]
    check("M365: organised recurring meetings cancelled", mt and all(m["state"] == "CANCELLED" for m in mt), f"{len(mt)} meetings")
    fp = get("m365", f"/v1/m365/workers/{EMP}/footprint")
    grp = [r for r in fp["resources"] if r["kind"] == "M365_GROUP"]
    check("M365: group ownership transferred", grp and all(EMP not in str(r.get("owners", r.get("attributes", {}).get("owners", ""))) for r in grp),
          str([r.get("owners", r.get("attributes", {}).get("owners")) for r in grp])[:160])

    # Intune
    devs = get("intune", "/v1/intune/devices", params={"worker_id": EMP})["items"]
    check("Intune: 3 devices discovered by worker id (laptop, mobile, BYOD)", len(devs) == 3, ", ".join(x["deviceName"] for x in devs))
    for dv in devs:
        dar = dv.get("deviceActionResults") or []
        states = ", ".join(f"{z['actionName']}={z['actionState']}" for z in dar)
        want = "retire" if dv.get("managedDeviceOwnerType") == "personal" else "remoteLock"
        check(f"Intune: {dv['deviceName']} {want} done (deviceActionResults)",
              any(z["actionName"] == want and z["actionState"] == "done" for z in dar), states or "none")

    # Payroll
    s = get("payroll", f"/v1/finance/workers/{EMP}/final-pay-summary")
    check("Payroll: final payment PAID (verified)", s.get("final_payment_status") == "PAID", f"{s.get('final_payment_status')} txn={s.get('payment_transaction_id')}")
    obl = get("payroll", f"/v1/finance/clearances/{s['clearance_id']}/obligations")["items"]
    adv = [o for o in obl if o.get("obligation_type") in ("ADVANCE", "LOAN")]
    check("Payroll: salary advance reconciled in the clearance (activity 74)", adv and all(o.get("status") == "RESOLVED" for o in adv),
          ", ".join(f"{o['obligation_ref']}={o.get('status')}" for o in adv) or "no advance/loan obligation")
    aud = get("payroll", "/v1/finance/audit-events", params={"supportflo_case_id": cid})
    n = len(aud.get("items", aud.get("events", [])))
    check("Payroll: audit rows carry the SupportFlo case id", n > 0, f"{n} rows")

    # CyberArk (PVWA API read-back with the shared token)
    API = "/PasswordVault/API"
    us = {u["username"]: u for u in get("cyberark", f"{API}/Users", params={"search": "Mehta"})["Users"]}
    check("CyberArk: vault users rmehta + rmehta-admin disabled", all(us[n]["enableUser"] is False for n in ("rmehta", "rmehta-admin")),
          ", ".join(f"{n}={us[n]['enableUser']}" for n in ("rmehta", "rmehta-admin")))
    check("CyberArk: same-name decoy rmehta2 still enabled", us["rmehta2"]["enableUser"] is True)
    ls = get("cyberark", f"{API}/LiveSessions")["LiveSessions"]
    check("CyberArk: Rahul's PSM session terminated, decoy session live",
          not any(z["User"] == "rmehta" and z["IsLive"] for z in ls) and any(z["User"] == "rmehta2" and z["IsLive"] for z in ls))
    direct = [f"{sf['safeName']}" for sf in get("cyberark", f"{API}/Safes")["value"]
              for m in get("cyberark", f"{API}/Safes/{sf['safeUrlId']}/Members")["value"] if m["memberName"] in ("rmehta", "rmehta-admin")]
    check("CyberArk: no direct safe membership left for the leaver", not direct, ", ".join(direct) or "none")
    acct = get("cyberark", f"{API}/Accounts/21_5")["secretManagement"]
    deps = get("cyberark", f"{API}/Accounts/21_5/dependentAccounts")["dependentAccounts"]
    check("CyberArk: svc-monitoring rotated by CPM, dependents updated",
          acct["status"] == "succeeded" and all(d["secretManagement"]["status"] == "succeeded" for d in deps),
          f"status={acct['status']}; " + ", ".join(f"{d['name']}={d['secretManagement']['status']}" for d in deps))
    ev = get("cyberark", "/_sim/audit", params={"case_id": cid})["events"]
    check("CyberArk: case-tagged audit rows, decoy credential never touched",
          len(ev) > 0 and not any("24_1" in str(e.get("target")) or "rmehta2" == e.get("target") for e in ev), f"{len(ev)} rows")
    check("Orchestrator: PAM track ROTATED_VERIFIED", c["tracks"].get("pam") == "ROTATED_VERIFIED", c["tracks"].get("pam", ""))

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n== {passed}/{len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    verify(sys.argv[1] if len(sys.argv) > 1 else drive())
