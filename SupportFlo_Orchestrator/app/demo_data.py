"""Demo-data preparation CLI - OUTSIDE the monitoring UI and outside the offboarding execution (AE-only mode, 16 Dec).

    python -m app.demo_data reset [--notice-running]   reset every simulator, close demo tickets, clear the monitor
    python -m app.demo_data sn-setup                    ServiceNow demo users (incl. HITL approvers), catalogue item, assets
    python -m app.demo_data status                      ServiceNow demo-data status

Test-only stand-ins for people acting in a platform's own UI (used by automated live tests, not in the demo talk track):
    kt approve|reject|reset <case_id>          manager KT approval in ServiceNow
    hitl <n> approve|reject <case_id>          HITL approver in ServiceNow My Approvals
    devices returned|issued                    IT asset desk in ServiceNow
    payroll-approve <EMP> | payroll-complete <EMP>   Payroll reviewers / payroll partner (portal)
    intune online|offline <device_id>          device checks in (Intune portal)
    cyberark-unknown on|off                    T19 unknown consumer (CyberArk admin panel)
"""
from __future__ import annotations

import json
import sys

from app import scenario
from app.config import get_settings
from app.store import Store


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    store = Store(get_settings().db_path)

    def ticket(case_id: str) -> str:
        c = store.case(case_id)
        if c is None or not c.get("ticket_sys_id"):
            raise SystemExit(f"case {case_id} has no ServiceNow ticket yet")
        return c["ticket_sys_id"]

    if cmd == "reset":
        out = scenario.reset_all(store, notice_complete="--notice-running" not in rest)
    elif cmd == "sn-setup":
        out = scenario.sn_setup()
    elif cmd == "status":
        out = scenario.sn_status()
    elif cmd == "kt":
        out = scenario.sn_kt_decision(ticket(rest[1]), rest[0])
    elif cmd == "hitl":
        out = scenario.sn_hitl_decision(ticket(rest[2]), int(rest[0]), rest[1])
    elif cmd == "devices":
        out = scenario.sn_devices(rest[0] == "returned")
    elif cmd == "payroll-approve":
        out = scenario.payroll_approve_clearance(rest[0])
    elif cmd == "payroll-complete":
        out = scenario.payroll_complete_payment(rest[0])
    elif cmd == "intune":
        out = scenario.intune_set_online(rest[1], rest[0] == "online")
    elif cmd == "cyberark-unknown":
        out = scenario.cyberark_unknown_consumer(rest[0] == "on")
    else:
        print(__doc__)
        return 2
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
