"""Generate the Postman v2.1 collection + environment for the payroll clearance simulator.

Usage: python scripts/build_postman.py   (writes postman/*.json)
"""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "postman")


def req(name, method, path, body=None, tests=(), token=None, idem=True, pre=None, headers=None, raw_var=None):
    h = [{"key": "Content-Type", "value": "application/json"}]
    if token:
        h.append({"key": "Authorization", "value": "Bearer {{" + token + "}}"})
    if idem and method in ("POST", "PATCH"):
        h.append({"key": "Idempotency-Key", "value": "{{$guid}}"})
    for k, v in (headers or {}).items():
        h.append({"key": k, "value": v})
    item = {"name": name, "request": {"method": method, "header": h,
                                      "url": {"raw": "{{baseUrl}}" + path, "host": ["{{baseUrl}}"],
                                              "path": [p for p in path.split("?")[0].strip("/").split("/")],
                                              **({"query": [{"key": kv.split("=")[0], "value": kv.split("=")[1]}
                                                            for kv in path.split("?")[1].split("&")]} if "?" in path else {})}}}
    if raw_var:
        item["request"]["body"] = {"mode": "raw", "raw": "{{" + raw_var + "}}"}
    elif body is not None:
        item["request"]["body"] = {"mode": "raw", "raw": json.dumps(body, indent=2)}
    events = []
    if pre:
        events.append({"listen": "prerequest", "script": {"type": "text/javascript", "exec": pre.strip().splitlines()}})
    if tests:
        events.append({"listen": "test", "script": {"type": "text/javascript", "exec": list(tests)}})
    if events:
        item["event"] = events
    return item


def status(code):
    return f'pm.test("HTTP {code}", () => pm.response.to.have.status({code}));'


def eq(path, val):
    return f'pm.test("{path} == {val}", () => pm.expect(pm.response.json().{path}).to.eql({json.dumps(val)}));'


def save(var, expr):
    return f'pm.collectionVariables.set("{var}", {expr});'


def token(var, client, secret_var):
    return {"name": f"Token - {client}", "request": {
        "method": "POST", "header": [{"key": "Content-Type", "value": "application/x-www-form-urlencoded"}],
        "body": {"mode": "urlencoded", "urlencoded": [
            {"key": "grant_type", "value": "client_credentials"}, {"key": "client_id", "value": client},
            {"key": "client_secret", "value": "{{" + secret_var + "}}"}]},
        "url": {"raw": "{{baseUrl}}/v1/oauth/token", "host": ["{{baseUrl}}"], "path": ["v1", "oauth", "token"]}},
        "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": [
            status(200), save(var, "pm.response.json().access_token"),
            'pm.test("bearer", () => pm.expect(pm.response.json().token_type).to.eql("Bearer"));']}}]}


SIGN = """
const cb = JSON.parse(pm.collectionVariables.get("{src}"));
const body = JSON.stringify(cb);
const ts = Math.floor(Date.now() / 1000).toString();
const sig = "sha256=" + CryptoJS.HmacSHA256(ts + "." + body, pm.environment.get("{key}")).toString(CryptoJS.enc.Hex);
pm.variables.set("cb_body", body);
pm.request.headers.upsert({{key: "X-Callback-Timestamp", value: ts}});
pm.request.headers.upsert({{key: "X-Callback-Signature", value: sig}});
"""


def callback(name, src, key, tok, tests):
    return req(name, "POST", "/v1/finance/callbacks/settlement", token=tok, idem=False, raw_var="cb_body",
               pre=SIGN.format(src=src, key=key), tests=tests)


def approvals_capture(prefix):
    return [status(200),
            f'const items = pm.response.json().items;',
            f'["PAYROLL_CLEARANCE","FINANCE_CLEARANCE","HR_CLEARANCE","PAYROLL_INPUT_END","FINAL_PAY_RESULT"].forEach(t => {{'
            f' const a = items.find(x => x.approval_type === t && x.status === "PENDING"); if (a) pm.collectionVariables.set("{prefix}_" + t, a.approval_id); }});']


def decision(name, var, reviewer, decision_="APPROVE", code=200):
    return req(name, "POST", "/v1/finance/approvals/{{" + var + "}}/decision",
               {"decision": decision_, "reviewer_id": reviewer}, token="tok_approver", tests=[status(code)])


ADMIN_H = {"X-Admin-Key": "{{adminKey}}"}

external_flow = [
    req("Admin - reset baseline", "POST", "/_admin/reset", headers=ADMIN_H, idem=False, tests=[status(200)]),
    token("tok_runtime", "ae-finance-runtime", "secretRuntime"),
    token("tok_approver", "finance-approval-channel", "secretApprover"),
    token("tok_partner", "payroll-partner-in", "secretPartner"),
    token("tok_native", "workday-native-payroll", "secretNative"),
    token("tok_hr", "workday-hr-source", "secretHr"),
    req("FIN-ACT-01 Initiate clearance (EMP-1001 IN)", "POST", "/v1/finance/clearances",
        {"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN", "authority_ref": "HRAPP-1001-IN",
         "supportflo_case_id": "OFF-2026-01001", "execution_id": "exec-1001-fin-01",
         "idempotency_key": "OFF-2026-01001:finance:initiate:v1"}, token="tok_runtime", idem=False,
        tests=[status(201), eq("status", "COMPLETED"), eq("clearance.status", "AWAITING_PAYROLL_REVIEW"),
               save("cid", "pm.response.json().clearance.clearance_id")]),
    req("FIN-ACT-01 Replay same idempotency key", "POST", "/v1/finance/clearances",
        {"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN", "authority_ref": "HRAPP-1001-IN",
         "supportflo_case_id": "OFF-2026-01001", "execution_id": "exec-1001-fin-01",
         "idempotency_key": "OFF-2026-01001:finance:initiate:v1"}, token="tok_runtime", idem=False,
        tests=[status(201), 'pm.test("replayed", () => pm.expect(pm.response.headers.get("Idempotent-Replay")).to.eql("true"));',
               'pm.test("same case", () => pm.expect(pm.response.json().clearance.clearance_id).to.eql(pm.collectionVariables.get("cid")));']),
    req("FIN-ACT-01 Duplicate termination, new key -> existing case", "POST", "/v1/finance/clearances",
        {"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN", "authority_ref": "HRAPP-1001-IN"},
        token="tok_runtime", tests=[status(200), eq("status", "ALREADY_IN_DESIRED_STATE")]),
    req("FIN-ACT-02 Get clearance status", "GET", "/v1/finance/clearances/{{cid}}", token="tok_runtime",
        tests=[status(200), eq("finance_state", "PENDING_APPROVAL"), eq("discovery_status", "COMPLETED")]),
    req("FIN-ACT-03 List discovered payroll inputs", "GET", "/v1/finance/clearances/{{cid}}/payroll-inputs",
        token="tok_runtime", tests=[status(200), 'pm.test("external inputs routed to provider", () => pm.expect(pm.response.json().items.filter(i => i.end_request && i.end_request.handling === "EXTERNAL_PROVIDER").length).to.eql(2));']),
    req("FIN-ACT-05 List obligations", "GET", "/v1/finance/clearances/{{cid}}/obligations", token="tok_runtime",
        tests=[status(200), save("obl", "pm.response.json().items[0].obligation_ref")]),
    req("FIN-ACT-06 Resolve statutory reference obligation", "POST", "/v1/finance/obligations/{{obl}}/resolve",
        {"reviewer_id": "REV-FIN-01", "resolution_type": "CONFIRMED_REFERENCE", "resolution_ref": "PF-CLR-REF-1001"},
        token="tok_approver", tests=[status(200), eq("obligation.status", "RESOLVED")]),
    req("FIN-ACT-07 List pending approvals", "GET", "/v1/finance/approvals?clearance_id={{cid}}&status=PENDING",
        token="tok_runtime", tests=approvals_capture("ext")),
    req("NEG runtime client cannot approve (403)", "POST", "/v1/finance/approvals/{{ext_FINANCE_CLEARANCE}}/decision",
        {"decision": "APPROVE", "reviewer_id": "REV-FIN-01"}, token="tok_runtime",
        tests=[status(403), eq("message_code", "INSUFFICIENT_SCOPE")]),
    decision("FIN-ACT-08 Approve payroll clearance", "ext_PAYROLL_CLEARANCE", "REV-PAY-01"),
    decision("FIN-ACT-08 Approve finance clearance", "ext_FINANCE_CLEARANCE", "REV-FIN-01"),
    decision("FIN-ACT-08 Approve HR clearance", "ext_HR_CLEARANCE", "REV-HR-01"),
    req("FIN-ACT-02 Status APPROVED", "GET", "/v1/finance/clearances/{{cid}}", token="tok_runtime",
        tests=[status(200), eq("status", "APPROVED")]),
    req("FIN-ACT-09 Initiate external payroll processing", "POST", "/v1/finance/clearances/{{cid}}/final-pay", {},
        token="tok_runtime", tests=[status(202), eq("status", "ACCEPTED"), eq("processing.mode", "EXTERNAL_PROVIDER"),
                                    save("op", "pm.response.json().operation_id")]),
    req("FIN-ACT-10 Get operation", "GET", "/v1/operations/{{op}}", token="tok_runtime",
        tests=[status(200), eq("status", "ACCEPTED"), eq("verified", False)]),
    req("FIN-ACT-12 Verify before completion -> FAIL", "POST", "/v1/finance/clearances/{{cid}}/verify", None,
        token="tok_runtime", idem=False, tests=[status(200), eq("verification.outcome", "FAIL")]),
    req("Admin - partner completes job (truth only)", "POST", "/_admin/processing/{{op}}/advance",
        {"state": "COMPLETED", "deliver_callback": False}, headers=ADMIN_H, idem=False,
        tests=[status(200), save("cb_ext", "JSON.stringify(pm.response.json().suggested_callback)")]),
    callback("FIN-ACT-11 Settlement completion callback (signed)", "cb_ext", "hmacPartner", "tok_partner",
             [status(202), eq("message_code", "CALLBACK_RECORDED_VERIFICATION_REQUIRED"), eq("verification_required", True)]),
    callback("FIN-ACT-11 Duplicate callback -> no side effect", "cb_ext", "hmacPartner", "tok_partner",
             [status(200), eq("message_code", "DUPLICATE_IGNORED")]),
    req("FIN-ACT-12 Independent verification -> PASS", "POST", "/v1/finance/clearances/{{cid}}/verify", None,
        token="tok_runtime", idem=False, tests=[status(200), eq("verification.outcome", "PASS"), eq("clearance.status", "COMPLETED")]),
    req("FIN-ACT-13 Final clearance report", "GET", "/v1/finance/clearances/{{cid}}/report", token="tok_runtime",
        tests=[status(200), eq("overall_clearance_status", "CLEARED"), eq("final_report", True), eq("unresolved_items", [])]),
]

native_flow = [
    req("Initiate clearance (EMP-1004 US native)", "POST", "/v1/finance/clearances",
        {"worker_id": "EMP-1004", "employment_id": "EMPLOYMENT-1004-US", "authority_ref": "HRAPP-1004-US"},
        token="tok_runtime", tests=[status(201), save("ncid", "pm.response.json().clearance.clearance_id")]),
    req("FIN-ACT-04 Submit End Payroll Inputs for review", "POST",
        "/v1/finance/clearances/{{ncid}}/payroll-input-end-requests/submit", {}, token="tok_runtime",
        tests=[status(202), save("nat_PAYROLL_INPUT_END", "pm.response.json().approval.approval_id")]),
    decision("Approve End Payroll Inputs (Review End Payroll Inputs by Worker)", "nat_PAYROLL_INPUT_END", "REV-PAY-01"),
    req("List pending approvals (native)", "GET", "/v1/finance/approvals?clearance_id={{ncid}}&status=PENDING",
        token="tok_runtime", tests=approvals_capture("nat")),
    decision("Approve payroll clearance", "nat_PAYROLL_CLEARANCE", "REV-PAY-01"),
    decision("Approve finance clearance", "nat_FINANCE_CLEARANCE", "REV-FIN-01"),
    decision("Approve HR clearance", "nat_HR_CLEARANCE", "REV-HR-01"),
    req("Initiate On Demand final pay (USA)", "POST", "/v1/finance/clearances/{{ncid}}/final-pay", {},
        token="tok_runtime", tests=[status(202), eq("message_code", "ON_DEMAND_RESULT_AWAITING_REVIEW"),
                                    save("nop", "pm.response.json().operation_id")]),
    req("List pending approvals (final pay review)", "GET", "/v1/finance/approvals?clearance_id={{ncid}}&status=PENDING",
        token="tok_runtime", tests=approvals_capture("nat")),
    decision("Approve Review On Demand Calculation", "nat_FINAL_PAY_RESULT", "REV-PAY-01"),
    req("Admin - native payroll settlement run (truth)", "POST", "/_admin/processing/{{nop}}/advance",
        {"state": "COMPLETED"}, headers=ADMIN_H, idem=False,
        tests=[status(200), save("cb_nat", "JSON.stringify(pm.response.json().suggested_callback)")]),
    callback("Native settlement completion callback", "cb_nat", "hmacNative", "tok_native", [status(202)]),
    req("Verify native clearance -> PASS", "POST", "/v1/finance/clearances/{{ncid}}/verify", None, token="tok_runtime",
        idem=False, tests=[status(200), eq("verification.outcome", "PASS")]),
]

negative = [
    req("NEG missing token (401)", "GET", "/v1/finance/clearances", tests=[status(401), eq("message_code", "UNAUTHENTICATED")]),
    req("NEG unknown clearance (404)", "GET", "/v1/finance/clearances/FCL-NOPE", token="tok_runtime",
        tests=[status(404), eq("status", "NOT_FOUND")]),
    req("NEG unsupported country BR (422)", "POST", "/v1/finance/clearances",
        {"worker_id": "EMP-1012", "employment_id": "EMPLOYMENT-1012-BR", "authority_ref": "HRAPP-1012-BR"},
        token="tok_runtime", tests=[status(422), eq("message_code", "PAYROLL_PROFILE_NOT_CONFIGURED")]),
    req("NEG employment/worker mismatch (422)", "POST", "/v1/finance/clearances",
        {"worker_id": "EMP-1013", "employment_id": "EMPLOYMENT-1001-IN", "authority_ref": "HRAPP-1001-IN"},
        token="tok_runtime", tests=[status(422), eq("message_code", "EMPLOYMENT_WORKER_MISMATCH")]),
    req("NEG missing idempotency key (400)", "POST", "/v1/finance/clearances",
        {"worker_id": "EMP-1003", "employment_id": "EMPLOYMENT-1003-IN", "authority_ref": "HRAPP-1003-IN"},
        token="tok_runtime", idem=False, tests=[status(400), eq("message_code", "IDEMPOTENCY_KEY_REQUIRED")]),
    req("NEG callback with bad signature (401)", "POST", "/v1/finance/callbacks/settlement",
        {"event_id": "bad-1", "tenant_id": "demo-enterprise", "operation_id": "{{op}}", "clearance_id": "{{cid}}",
         "worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN", "state": "COMPLETED", "event_version": 9,
         "occurred_at": "2026-12-14T00:00:00Z"}, token="tok_partner", idem=False,
        headers={"X-Callback-Timestamp": "{{$timestamp}}", "X-Callback-Signature": "sha256=deadbeef"},
        tests=[status(401), eq("message_code", "INVALID_SIGNATURE")]),
    req("HR event - termination rescinded (EMP-1011)", "POST", "/v1/finance/hr-events",
        {"event_id": "hr-1011-rescind-2", "event_type": "TERMINATION_RESCINDED", "termination_ref": "TERM-1011-IN",
         "worker_id": "EMP-1011", "employment_id": "EMPLOYMENT-1011-IN", "version": 2}, token="tok_hr", idem=False,
        tests=[status(202), eq("termination_status", "RESCINDED")]),
    req("NEG clearance for rescinded termination (409)", "POST", "/v1/finance/clearances",
        {"worker_id": "EMP-1011", "employment_id": "EMPLOYMENT-1011-IN", "authority_ref": "HRAPP-1011-IN"},
        token="tok_runtime", tests=[status(409), eq("message_code", "TERMINATION_NOT_APPROVED")]),
    req("Reports - settlement status", "GET", "/v1/finance/reports/settlement-status", token="tok_runtime",
        tests=[status(200), 'pm.test("two completed", () => pm.expect(pm.response.json().counts_by_status.COMPLETED).to.eql(2));']),
]

collection = {
    "info": {"name": "Workday Payroll & Finance Clearance Simulator - E2E", "_postman_id": "8f0e7c1a-payroll-sim-e2e",
             "description": "SIMULATOR_SPECIFIC canonical API. Not Workday. Runs against a freshly reset simulator.",
             "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
    "item": [{"name": "1 External partner (IN) end-to-end", "item": external_flow},
             {"name": "2 Native Workday (US) end-to-end", "item": native_flow},
             {"name": "3 Negative and HR events", "item": negative}],
    "variable": [{"key": k, "value": ""} for k in ("cid", "op", "ncid", "nop", "obl", "cb_ext", "cb_nat")],
}
env = {"name": "Payroll Simulator - local", "values": [
    {"key": "baseUrl", "value": "http://127.0.0.1:8060", "enabled": True},
    {"key": "adminKey", "value": "dev_payroll_admin_key_change_me_min_32_chars_0001", "enabled": True},
    {"key": "secretRuntime", "value": "dev-secret-ae-finance-runtime-0001", "enabled": True},
    {"key": "secretApprover", "value": "dev-secret-finance-approval-channel-0002", "enabled": True},
    {"key": "secretHr", "value": "dev-secret-workday-hr-source-0003", "enabled": True},
    {"key": "secretPartner", "value": "dev-secret-payroll-partner-in-0004", "enabled": True},
    {"key": "secretNative", "value": "dev-secret-workday-native-payroll-0005", "enabled": True},
    {"key": "hmacPartner", "value": "dev-hmac-partner-in-callback-key-0007", "enabled": True},
    {"key": "hmacNative", "value": "dev-hmac-native-payroll-callback-key-0008", "enabled": True}]}

os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "Payroll_Clearance_E2E.postman_collection.json"), "w", encoding="utf-8") as f:
    json.dump(collection, f, indent=2)
with open(os.path.join(OUT, "Payroll_Simulator_Local.postman_environment.json"), "w", encoding="utf-8") as f:
    json.dump(env, f, indent=2)
print("requests:", sum(len(g["item"]) for g in collection["item"]))
