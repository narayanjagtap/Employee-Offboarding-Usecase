"""
Flask routes for the SupportFlo offboarding extension of the AD simulator.

  Canonical runtime API (bearer token, see ad_rest_server.before_request):
    GET  /health
    GET  /v1/ad/accounts?worker_id=EMP-10482
    GET  /v1/ad/accounts/<sam>
    POST /v1/ad/accounts/<sam>/disable
    POST /v1/ad/accounts/<sam>/remove-groups
    POST /v1/ad/accounts/<sam>/move
    GET  /v1/ad/audit?case_id=&target=
    GET  /v1/ad/groups
    GET  /v1/ad/ous

  Demo admin / portal helpers (unauthenticated, like the other /api/ad routes; when env
  AD_ADMIN_KEY is set, /api/ad/faults*, /api/ad/reset_test_data and /api/ad/test/* need
  header X-Admin-Key):
    GET|POST|DELETE /api/ad/faults
    POST /api/ad/test/reenable/<sam>      reconciliation test admin (actor "test-admin")
    POST /api/ad/test/recreate/<sam>      reconciliation test admin (actor "test-admin")
    GET  /api/ad/offboarding/discovery?worker_id=   same body as GET /v1/ad/accounts (portal)
    GET  /api/ad/offboarding/accounts[?all=1]
    POST /api/ad/offboarding/accounts/<sam>/<disable|remove-groups|move>   (actor "portal")
    GET  /api/ad/offboarding/audit?case_id=&target=
    GET  /api/ad/offboarding/groups
    GET  /api/ad/offboarding/ous
"""
import hmac
import os
import uuid

from flask import jsonify, request

from ad_offboarding import DISABLED_USERS_OU, _utc_now_iso
from ad_offboarding_portal import OFFBOARDING_STYLE, OFFBOARDING_NAV, OFFBOARDING_VIEWS, OFFBOARDING_SCRIPT

_OP_BY_PATH = {"disable": "disable", "remove-groups": "remove_groups", "move": "move"}


def inject_offboarding_portal(html):
    """Adds the Offboarding / Audit / Faults views to the existing portal page without
    changing the existing Help Desk view (it is wrapped in #view-directory)."""
    if "id=\"view-directory\"" in html:
        return html
    html = html.replace("  </style>", OFFBOARDING_STYLE + "\n  </style>", 1)
    html = html.replace("    </header>\n", "    </header>\n" + OFFBOARDING_NAV + "\n    <div id=\"view-directory\">\n", 1)
    marker = "    </div>\n  </div>\n\n  <!-- Toast Notification -->"
    html = html.replace(marker, "    </div>\n    </div>\n" + OFFBOARDING_VIEWS + "\n  </div>\n\n  <!-- Toast Notification -->", 1)
    html = html.replace("</body>", OFFBOARDING_SCRIPT + "\n</body>", 1)
    return html


def _respond(status, body, headers=None):
    resp = jsonify(body)
    resp.status_code = status
    for k, v in (headers or {}).items():
        resp.headers[k] = v
    return resp


ADMIN_PATH_PREFIXES = ("/api/ad/faults", "/api/ad/reset_test_data", "/api/ad/test/")


def _discovery(offb, worker_id):
    items = offb.search_by_worker(worker_id)
    body = {"worker_id": worker_id, "coverage": "COMPLETE", "items": items}
    if items:
        # Only meaningful when the worker has confirmed accounts to compare names against; the
        # verified-empty response keeps its original shape.
        body["name_collisions"] = offb.name_collisions(worker_id, items)
    return body


def register_offboarding_routes(app, ad, offb):
    if "AD_ADMIN_KEY" not in app.config:
        app.config["AD_ADMIN_KEY"] = (os.environ.get("AD_ADMIN_KEY") or "").strip()

    @app.before_request
    def _admin_key_guard():
        """Opt-in protection of the demo-admin endpoints. Unset key = unchanged open behaviour."""
        key = app.config.get("AD_ADMIN_KEY") or ""
        if not key or request.method == "OPTIONS":
            return None
        if not request.path.startswith(ADMIN_PATH_PREFIXES):
            return None
        supplied = (request.headers.get("X-Admin-Key") or "").strip()
        if not hmac.compare_digest(supplied.encode(), key.encode()):
            return _respond(401, {"status": "FAILED", "error": {
                "code": "AdminKeyRequired", "message": "Missing or invalid X-Admin-Key header"}})
        return None

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "UP", "service": "Active Directory Simulator", "port": 5000})

    # ---------------------------------------------------------- canonical /v1
    @app.route("/v1/ad/accounts", methods=["GET"])
    def v1_search_accounts():
        offb.refresh()
        worker_id = (request.args.get("worker_id") or "").strip()
        if not worker_id:
            return _respond(400, {"result_code": "BAD_REQUEST", "reason": "MISSING_WORKER_ID",
                                  "message": "worker_id query parameter is required"})
        return jsonify(_discovery(offb, worker_id))

    @app.route("/v1/ad/accounts/<sam>", methods=["GET"])
    def v1_get_account(sam):
        offb.refresh()
        acct = offb.get_account(sam)
        observed = _utc_now_iso()
        request_id = "req-ad-r-" + uuid.uuid4().hex[:12]
        if not acct:
            return _respond(404, {"result_code": "NOT_FOUND", "sAMAccountName": sam,
                                  "observed_at": observed, "request_id": request_id})
        acct["observed_at"] = observed
        acct["request_id"] = request_id
        acct["worker_id"] = acct["employeeID"] or acct["owner_worker_id"] or None
        return jsonify(acct)

    def _run(sam, path_op, actor, apply_faults):
        op = _OP_BY_PATH[path_op]
        body = request.get_json(silent=True)
        body = dict(body) if isinstance(body, dict) else {}
        hdr_exec = (request.headers.get("X-Execution-Id") or "").strip()
        if not body.get("execution_id") and hdr_exec:
            body["execution_id"] = hdr_exec
        status, resp_body, headers = offb.execute(
            op, sam, body, idempotency_key=request.headers.get("Idempotency-Key"),
            actor=actor, apply_faults=apply_faults)
        if isinstance(resp_body, dict):
            resp_body.setdefault("observed_at", _utc_now_iso())
            if body.get("execution_id"):
                resp_body.setdefault("execution_id", body["execution_id"])
        return _respond(status, resp_body, headers)

    @app.route("/v1/ad/accounts/<sam>/disable", methods=["POST"])
    def v1_disable(sam):
        return _run(sam, "disable", "runtime", True)

    @app.route("/v1/ad/accounts/<sam>/remove-groups", methods=["POST"])
    def v1_remove_groups(sam):
        return _run(sam, "remove-groups", "runtime", True)

    @app.route("/v1/ad/accounts/<sam>/move", methods=["POST"])
    def v1_move(sam):
        return _run(sam, "move", "runtime", True)

    @app.route("/v1/ad/audit", methods=["GET"])
    def v1_audit():
        offb.refresh()
        return jsonify({"items": offb.get_audit(request.args.get("case_id"), request.args.get("target"))})

    @app.route("/v1/ad/groups", methods=["GET"])
    def v1_groups():
        offb.refresh()
        return jsonify({"items": offb.list_groups()})

    @app.route("/v1/ad/ous", methods=["GET"])
    def v1_ous():
        offb.refresh()
        return jsonify({"items": offb.known_ous(), "disabled_users_ou": DISABLED_USERS_OU})

    # ------------------------------------------------------ faults (demo admin)
    @app.route("/api/ad/faults", methods=["GET", "POST", "DELETE"])
    def faults():
        offb.refresh()
        if request.method == "GET":
            return jsonify({"items": offb.list_faults()})
        if request.method == "DELETE":
            n = offb.clear_faults()
            return jsonify({"status": "SUCCESS", "cleared": n, "items": []})
        data = request.get_json(silent=True) or {}
        try:
            rule = offb.add_fault(data.get("operation"), data.get("mode"), data.get("occurrence", 1),
                                  data.get("target"))
        except ValueError as e:
            return _respond(400, {"status": "FAILED", "error": str(e)})
        return _respond(201, {"status": "SUCCESS", "fault": rule, "items": offb.list_faults()})

    # ------------------------------------- reconciliation test admin (not /v1)
    @app.route("/api/ad/test/reenable/<sam>", methods=["POST"])
    def test_reenable(sam):
        status, resp = offb.test_reenable(sam, request.get_json(silent=True) or {})
        return _respond(status, resp)

    @app.route("/api/ad/test/recreate/<sam>", methods=["POST"])
    def test_recreate(sam):
        status, resp = offb.test_recreate(sam, request.get_json(silent=True) or {})
        return _respond(status, resp)

    # ------------------------------------------------------- portal helpers
    @app.route("/api/ad/offboarding/discovery", methods=["GET"])
    def portal_discovery():
        offb.refresh()
        worker_id = (request.args.get("worker_id") or "").strip()
        if not worker_id:
            return _respond(400, {"result_code": "BAD_REQUEST", "reason": "MISSING_WORKER_ID"})
        return jsonify(_discovery(offb, worker_id))

    @app.route("/api/ad/offboarding/accounts", methods=["GET"])
    def portal_accounts():
        offb.refresh()
        contoso_only = request.args.get("all") not in ("1", "true", "yes")
        return jsonify({"items": offb.list_accounts(contoso_only=contoso_only)})

    @app.route("/api/ad/offboarding/accounts/<sam>/<action>", methods=["POST"])
    def portal_action(sam, action):
        if action not in _OP_BY_PATH:
            return _respond(404, {"result_code": "NOT_FOUND", "message": f"Unknown action '{action}'"})
        return _run(sam, action, "portal", False)

    @app.route("/api/ad/offboarding/audit", methods=["GET"])
    def portal_audit():
        offb.refresh()
        return jsonify({"items": offb.get_audit(request.args.get("case_id"), request.args.get("target"))})

    @app.route("/api/ad/offboarding/groups", methods=["GET"])
    def portal_groups():
        offb.refresh()
        return jsonify({"items": offb.list_groups()})

    @app.route("/api/ad/offboarding/ous", methods=["GET"])
    def portal_ous():
        offb.refresh()
        return jsonify({"items": offb.known_ous(), "disabled_users_ou": DISABLED_USERS_OU})
