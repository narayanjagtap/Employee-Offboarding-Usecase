import json
import os
import re
import uuid
from flask import Flask, jsonify, render_template_string, request
from intune_simulator import (
    CALLBACK_NOTE,
    COMMAND_ALIASES,
    DEFAULT_RETRY_AFTER_SECONDS,
    FAULT_MODES,
    IntuneSimulator,
    SUPPORTED_DEVICE_ACTIONS,
    utc_now_iso,
)

app = Flask("Intune_Graph_Simulator")
intune = IntuneSimulator()

CATALOG_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "intune_api_catalog.json"
)


class GraphPathMiddleware:
    """Normalizes accidental duplicate /v1.0/v1.0 or /api/intune/api/intune prefixes."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "")
        if path.startswith("/v1.0/v1.0/"):
            environ["PATH_INFO"] = path.replace("/v1.0/v1.0/", "/v1.0/", 1)
        elif path.startswith("/api/intune/api/intune/"):
            environ["PATH_INFO"] = path.replace("/api/intune/api/intune/", "/api/intune/", 1)
        return self.wsgi_app(environ, start_response)


app.wsgi_app = GraphPathMiddleware(app.wsgi_app)


# SupportFlo Demo V1: optional shared demo bearer token (P_Sim_API_Auth_Token). Empty or < 24 chars = disabled.
# Non-destructive: requests WITHOUT an Authorization header (the built-in portal, existing scripts) are unchanged;
# a request that DOES send Authorization must carry exactly this token, otherwise 401.
SHARED_DEMO_TOKEN = os.getenv("SIM_SHARED_DEMO_TOKEN", "")


def _shared_token_rejects(auth_header):
    import hmac
    if not auth_header or not SHARED_DEMO_TOKEN or len(SHARED_DEMO_TOKEN) < 24:
        return False
    if not auth_header.lower().startswith("bearer "):
        return True
    return not hmac.compare_digest(auth_header.split(" ", 1)[1].strip(), SHARED_DEMO_TOKEN)


@app.before_request
def handle_before_request():
    intune.reload_if_changed()
    if request.method != "OPTIONS" and _shared_token_rejects(request.headers.get("Authorization")):
        return jsonify({"error": {"code": "InvalidAuthenticationToken",
                                  "message": "Access token is invalid for this simulator."}}), 401
    if request.method == "OPTIONS":
        resp = app.make_default_options_response()
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, PUT, DELETE, OPTIONS, HEAD"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, Accept, Origin"
        resp.headers["Access-Control-Max-Age"] = "86400"
        return resp


def _is_metadata_path(path: str) -> bool:
    return path.startswith("/v1/") or path.startswith("/v1.0/operations")


@app.after_request
def add_cors_and_cache_headers(resp):
    # SupportFlo: every /v1 response (and every operation read) carries request_id + observed_at, so an evidence
    # record can cite exactly which read it was based on. Graph-shaped /v1.0 device payloads are left untouched.
    if _is_metadata_path(request.path) and resp.is_json and resp.status_code != 204:
        body = resp.get_json(silent=True)
        if isinstance(body, dict):
            request_id = request.headers.get("client-request-id") or str(uuid.uuid4())
            body.setdefault("request_id", request_id)
            body.setdefault("observed_at", utc_now_iso())
            resp.set_data(json.dumps(body))
            resp.headers["request-id"] = body["request_id"]
    if resp.status_code == 429 and "Retry-After" not in resp.headers:
        resp.headers["Retry-After"] = str(DEFAULT_RETRY_AFTER_SECONDS)
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, PUT, DELETE, OPTIONS, HEAD"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, Accept, Origin"
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp


# -------------------- OData Helper --------------------

def _matches_clause(item: dict, clause: str) -> bool:
    clause = clause.strip()
    m_contains = re.match(r"^contains\(\s*([A-Za-z0-9_]+)\s*,\s*'([^']*)'\s*\)$", clause, re.I)
    if m_contains:
        field, needle = m_contains.group(1), m_contains.group(2).lower()
        return needle in str(item.get(field, "")).lower()

    m_sw = re.match(r"^startswith\(\s*([A-Za-z0-9_]+)\s*,\s*'([^']*)'\s*\)$", clause, re.I)
    if m_sw:
        field, needle = m_sw.group(1), m_sw.group(2).lower()
        return str(item.get(field, "")).lower().startswith(needle)

    m_cmp = re.match(r"^([A-Za-z0-9_]+)\s+(eq|ne)\s+(.+)$", clause, re.I)
    if m_cmp:
        field, op, raw_val = m_cmp.group(1), m_cmp.group(2).lower(), m_cmp.group(3).strip()
        if raw_val.startswith("'") and raw_val.endswith("'"):
            expected = raw_val[1:-1].lower()
            actual = str(item.get(field, "")).lower()
        elif raw_val.lower() in ("true", "false"):
            expected = raw_val.lower() == "true"
            actual = bool(item.get(field))
        else:
            expected = raw_val.lower()
            actual = str(item.get(field, "")).lower()
        return (actual == expected) if op == "eq" else (actual != expected)

    return True


def apply_odata(items: list[dict], entity_name: str) -> dict:
    # $filter (supports simple AND clauses)
    flt = request.args.get("$filter", "").strip()
    if flt:
        clauses = re.split(r"\s+and\s+", flt, flags=re.I)
        items = [it for it in items if all(_matches_clause(it, c) for c in clauses)]

    # $search
    srch = request.args.get("$search", "").strip().strip('"').lower()
    if srch:
        items = [it for it in items if srch in json.dumps(it).lower()]

    # $orderby
    orderby = request.args.get("$orderby", "").strip()
    if orderby:
        parts = orderby.split()
        field = parts[0]
        desc = len(parts) > 1 and parts[1].lower() == "desc"
        items = sorted(items, key=lambda x: str(x.get(field, "")), reverse=desc)

    total_count = len(items)

    # $skip / $top
    try:
        skip = int(request.args.get("$skip", 0))
    except ValueError:
        skip = 0
    if skip > 0:
        items = items[skip:]

    top_raw = request.args.get("$top")
    if top_raw is not None:
        try:
            top = int(top_raw)
            if top >= 0:
                items = items[:top]
        except ValueError:
            pass

    # $select
    select_raw = request.args.get("$select", "").strip()
    if select_raw:
        cols = [c.strip() for c in select_raw.split(",") if c.strip()]
        if "id" not in cols:
            cols.insert(0, "id")
        items = [{c: it.get(c) for c in cols if c in it} for it in items]

    resp = {
        "@odata.context": f"http://127.0.0.1:5001/v1.0/$metadata#{entity_name}",
        "value": items,
    }
    if request.args.get("$count", "").lower() == "true":
        resp["@odata.count"] = total_count
    return resp


# -------------------- Portal UI --------------------

PORTAL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Microsoft Intune Simulator — Graph API v1.0 Admin Center</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #070d19;
      --panel: rgba(17, 26, 46, 0.85);
      --border: rgba(148, 163, 184, 0.14);
      --primary: #0ea5e9;
      --primary-dark: #0284c7;
      --accent: #6366f1;
      --success: #10b981;
      --warning: #f59e0b;
      --danger: #ef4444;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --mono: 'JetBrains Mono', monospace;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', sans-serif;
      background: radial-gradient(circle at 12% 15%, #112447, #070d19 72%);
      color: var(--text);
      min-height: 100vh;
      padding: 22px;
    }
    .wrap { max-width: 1400px; margin: 0 auto; }
    header {
      display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px;
      padding-bottom: 18px; margin-bottom: 20px; border-bottom: 1px solid var(--border);
    }
    .brand { display: flex; align-items: center; gap: 14px; }
    .logo {
      width: 48px; height: 48px; border-radius: 12px;
      background: linear-gradient(135deg, #0ea5e9, #2563eb);
      display: flex; align-items: center; justify-content: center; font-size: 22px; font-weight: 800;
      box-shadow: 0 0 22px rgba(14, 165, 233, 0.35);
    }
    h1 { font-size: 20px; font-weight: 700; }
    .sub { font-size: 12.5px; color: var(--muted); margin-top: 2px; }
    .actions { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
    .btn {
      border: 1px solid var(--border); background: rgba(30, 41, 59, 0.8); color: var(--text);
      padding: 8px 14px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer;
      transition: 0.15s;
    }
    .btn:hover { border-color: var(--primary); background: rgba(14, 165, 233, 0.16); }
    .btn-primary { background: var(--primary); border-color: var(--primary); color: #fff; }
    .btn-primary:hover { background: var(--primary-dark); }
    .btn-danger { background: rgba(239, 68, 68, 0.16); border-color: rgba(239, 68, 68, 0.45); color: #fca5a5; }
    .btn-sm { padding: 4px 9px; font-size: 11.5px; border-radius: 6px; }
    .grid-kpi {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(185px, 1fr)); gap: 14px; margin-bottom: 20px;
    }
    .kpi {
      background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px;
    }
    .kpi .lbl { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
    .kpi .val { font-size: 26px; font-weight: 800; margin-top: 4px; }
    .tabs { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
    .tab {
      padding: 9px 15px; border-radius: 9px; background: rgba(15, 23, 42, 0.7); border: 1px solid var(--border);
      color: var(--muted); font-size: 13px; font-weight: 600; cursor: pointer;
    }
    .tab.active { background: rgba(14, 165, 233, 0.18); color: #38bdf8; border-color: rgba(56, 189, 248, 0.5); }
    .card {
      background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 18px;
      overflow-x: auto;
    }
    .toolbar { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 14px; flex-wrap: wrap; }
    input[type="text"], input[type="email"], select {
      background: rgba(15, 23, 42, 0.9); border: 1px solid var(--border); color: var(--text);
      padding: 8px 12px; border-radius: 8px; font-size: 13px;
    }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 10px 10px; border-bottom: 1px solid var(--border); vertical-align: middle; }
    th { color: var(--muted); font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.04em; }
    .mono { font-family: var(--mono); font-size: 12px; }
    .badge {
      display: inline-block; padding: 3px 8px; border-radius: 999px; font-size: 11px; font-weight: 600;
    }
    .b-ok { background: rgba(16, 185, 129, 0.18); color: #34d399; }
    .b-warn { background: rgba(245, 158, 11, 0.18); color: #fbbf24; }
    .b-bad { background: rgba(239, 68, 68, 0.18); color: #f87171; }
    .b-info { background: rgba(14, 165, 233, 0.18); color: #38bdf8; }
    .b-muted { background: rgba(148, 163, 184, 0.16); color: #cbd5e1; }
    .toast {
      position: fixed; bottom: 20px; right: 20px; background: #0f172a; border: 1px solid var(--primary);
      padding: 12px 18px; border-radius: 10px; font-size: 13px; display: none; z-index: 999; max-width: 460px;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.5);
    }
    .modal-bg {
      position: fixed; inset: 0; background: rgba(2, 6, 23, 0.78); display: none;
      align-items: center; justify-content: center; z-index: 1000;
    }
    .modal {
      background: #0f172a; border: 1px solid var(--border); border-radius: 14px; padding: 22px;
      width: 480px; max-width: 94vw;
    }
    .form-grid { display: grid; gap: 10px; margin-top: 12px; }
    .form-grid label { font-size: 12px; color: var(--muted); display: grid; gap: 4px; }
    .hidden { display: none; }
  </style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">
      <div class="logo">In</div>
      <div>
        <h1>Microsoft Intune Simulator <span class="badge b-info">Graph API v1.0</span></h1>
        <div class="sub">Graph Endpoint: <span class="mono">http://127.0.0.1:5001/v1.0/deviceManagement/</span> &bull; Live Sync: <span id="syncState">Active</span></div>
      </div>
    </div>
    <div class="actions">
      <label style="font-size:12px;color:var(--muted);display:flex;align-items:center;gap:6px;">
        <input type="checkbox" id="byodToggle" onchange="toggleByodPolicy()"> Allow BYOD Wipe
      </label>
      <button class="btn btn-primary" onclick="openEnrollModal()">+ Enroll Device</button>
      <button class="btn btn-danger" onclick="resetDemo()">Re-seed Demo Fleet</button>
    </div>
  </header>

  <div class="grid-kpi">
    <div class="kpi"><div class="lbl">Managed Devices</div><div class="val" id="kTotal">0</div></div>
    <div class="kpi"><div class="lbl">Online / Offline</div><div class="val" id="kOnline">0 / 0</div></div>
    <div class="kpi"><div class="lbl">Compliant</div><div class="val" id="kComp" style="color:var(--success)">0</div></div>
    <div class="kpi"><div class="lbl">Pending Commands</div><div class="val" id="kPend" style="color:var(--warning)">0</div></div>
    <div class="kpi"><div class="lbl">Retired / Wiped</div><div class="val" id="kRet" style="color:var(--danger)">0</div></div>
  </div>

  <div class="tabs">
    <div class="tab active" onclick="switchTab('devices', this)">Managed Devices</div>
    <div class="tab" onclick="switchTab('ops', this)">Async Operations Queue</div>
    <div class="tab" onclick="switchTab('policies', this)">Compliance &amp; Configs</div>
    <div class="tab" onclick="switchTab('apps', this)">Apps &amp; Autopilot</div>
    <div class="tab" onclick="switchTab('audit', this)">Audit Events</div>
    <div class="tab" onclick="switchTab('catalog', this)">API Catalog (770)</div>
  </div>

  <div id="tab-devices" class="card">
    <div class="toolbar">
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <input type="text" id="devSearch" placeholder="Search device, user, workerId, serial..." oninput="renderAll()" style="width:280px;">
        <select id="devFilter" onchange="renderAll()">
          <option value="all">All Devices</option>
          <option value="company">Corporate (company)</option>
          <option value="personal">BYOD (personal)</option>
          <option value="offline">Offline</option>
          <option value="compliant">Compliant</option>
          <option value="noncompliant">Non-Compliant</option>
          <option value="retired">Retired / Wiped</option>
        </select>
      </div>
      <div style="display:flex;gap:8px;align-items:center;font-size:12px;color:var(--muted);" title="Applies to the next fault you pick in a row">
        Next fault: fire
        <input type="text" id="faultCount" placeholder="until cleared" style="width:105px;">
        time(s) &bull; 429 Retry-After
        <input type="text" id="faultRetry" placeholder="5" style="width:48px;"> s
      </div>
    </div>
    <table>
      <thead>
        <tr>
          <th>Device &amp; OS</th>
          <th>User / Worker</th>
          <th>Ownership</th>
          <th>Online</th>
          <th>Compliance &amp; State</th>
          <th>Fault Mode</th>
          <th>Remote Actions</th>
        </tr>
      </thead>
      <tbody id="devBody"></tbody>
    </table>
  </div>

  <div id="tab-ops" class="card hidden">
    <div class="toolbar"><strong>Asynchronous Remote Command Queue (Offline devices queue as PENDING until check-in)</strong></div>
    <div class="sub" style="margin-bottom:12px;"><span class="badge b-warn">Callbacks: simulator convenience</span>
      Real Intune does not push callbacks (Microsoft Graph change notifications do not support Intune resources).
      Real clients poll the device's <span class="mono">deviceActionResults</span> (see Details on the Managed Devices tab).</div>
    <table>
      <thead><tr><th>Operation ID</th><th>Device</th><th>Action</th><th>Status</th><th>Case / requested by</th><th>Updated</th><th>Message</th></tr></thead>
      <tbody id="opsBody"></tbody>
    </table>
  </div>

  <div id="tab-policies" class="card hidden">
    <h3 style="margin-bottom:10px;">Device Compliance Policies</h3>
    <table style="margin-bottom:20px;">
      <thead><tr><th>ID</th><th>Display Name</th><th>Type</th><th>Description</th></tr></thead>
      <tbody id="polBody"></tbody>
    </table>
    <h3 style="margin-bottom:10px;">Device Configurations</h3>
    <table>
      <thead><tr><th>ID</th><th>Display Name</th><th>Type</th><th>Description</th></tr></thead>
      <tbody id="cfgBody"></tbody>
    </table>
  </div>

  <div id="tab-apps" class="card hidden">
    <h3 style="margin-bottom:10px;">Mobile Apps</h3>
    <table style="margin-bottom:20px;">
      <thead><tr><th>ID</th><th>App Name</th><th>Publisher</th><th>State</th></tr></thead>
      <tbody id="mappBody"></tbody>
    </table>
    <h3 style="margin-bottom:10px;">Detected Apps &amp; Autopilot Identities</h3>
    <table>
      <thead><tr><th>ID</th><th>Name / Serial</th><th>Platform / Model</th><th>Count / State</th></tr></thead>
      <tbody id="detBody"></tbody>
    </table>
  </div>

  <div id="tab-audit" class="card hidden">
    <table>
      <thead><tr><th>Time (UTC)</th><th>Activity</th><th>Category</th><th>Result</th><th>Target</th><th>Details</th></tr></thead>
      <tbody id="auditBody"></tbody>
    </table>
  </div>

  <div id="tab-catalog" class="card hidden">
    <div class="toolbar">
      <input type="text" id="catSearch" placeholder="Filter 770 Microsoft Graph Intune APIs (e.g. wipe, compliance, audit)..." oninput="renderCatalog()" style="width:420px;">
      <span id="catCount" class="sub"></span>
    </div>
    <table>
      <thead><tr><th>Category</th><th>Operation</th><th>HTTP Request</th><th>Permissions</th></tr></thead>
      <tbody id="catBody"></tbody>
    </table>
  </div>
</div>

<div class="modal-bg" id="enrollModal">
  <div class="modal">
    <h3>Enroll Managed Device</h3>
    <div class="form-grid">
      <label>Device Name<input type="text" id="mDevName" placeholder="e.g. CORP-LAP-9901"></label>
      <label>User Principal Name<input type="text" id="mUpn" placeholder="e.g. john.doe@bank.corp"></label>
      <label>User Display Name<input type="text" id="mDisp" placeholder="e.g. John Doe"></label>
      <label>Worker / Employee ID<input type="text" id="mWorker" placeholder="e.g. EMP-9901"></label>
      <label>OS
        <select id="mOs"><option>Windows</option><option>macOS</option><option>iOS</option><option>Android</option></select>
      </label>
      <label>Ownership
        <select id="mOwner"><option value="company">company (Corporate)</option><option value="personal">personal (BYOD)</option></select>
      </label>
      <label>Initial Online Status
        <select id="mOnline"><option value="online">online</option><option value="offline">offline</option></select>
      </label>
    </div>
    <div style="display:flex;justify-content:flex-end;gap:10px;margin-top:16px;">
      <button class="btn" onclick="closeEnrollModal()">Cancel</button>
      <button class="btn btn-primary" onclick="submitEnroll()">Enroll</button>
    </div>
  </div>
</div>

<div class="modal-bg" id="deviceModal" onclick="if (event.target === this) closeDeviceModal()">
  <div class="modal" style="width:760px;">
    <h3 id="dmTitle">Device</h3>
    <div class="sub mono" id="dmSub" style="margin:4px 0 12px;"></div>
    <div id="dmProps" style="display:grid;grid-template-columns:repeat(2,1fr);gap:4px 18px;font-size:12.5px;margin-bottom:14px;"></div>
    <h4 style="margin-bottom:4px;">deviceActionResults</h4>
    <div class="sub" style="margin-bottom:8px;">What a real Graph client polls (<span class="mono">GET /v1.0/deviceManagement/managedDevices/{id}?$select=deviceActionResults</span>). Actions apply only when the device checks in.</div>
    <table>
      <thead><tr><th>actionName</th><th>actionState</th><th>startDateTime</th><th>lastUpdatedDateTime</th></tr></thead>
      <tbody id="dmActions"></tbody>
    </table>
    <div style="display:flex;justify-content:flex-end;margin-top:16px;"><button class="btn" onclick="closeDeviceModal()">Close</button></div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
let state = { devices: [], operations: [], compliancePolicies: [], deviceConfigurations: [], mobileApps: [], detectedApps: [], autopilot: [], auditEvents: [], settings: {} };
let catalog = [];
let catalogLoaded = false;

function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.display = 'block';
  setTimeout(() => el.style.display = 'none', 4500);
}

function switchTab(name, btn) {
  document.querySelectorAll('[id^="tab-"]').forEach(el => el.classList.add('hidden'));
  document.getElementById('tab-' + name).classList.remove('hidden');
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  btn.classList.add('active');
  if (name === 'catalog' && !catalogLoaded) loadCatalog();
  if (!applyingHash && location.hash.split('/')[0] !== '#' + name) history.replaceState(null, '', '#' + name);
}

// SupportFlo Demo V1: deep links from the Control Centre, e.g. /#ops, /#audit, /#devices/EMP-10482 (pre-fills the search).
let applyingHash = false;
function applyHash() {
  const [name, arg] = decodeURIComponent(location.hash.slice(1)).split('/');
  const tab = Array.from(document.querySelectorAll('.tab')).find(t => (t.getAttribute('onclick') || '').includes("'" + name + "'"));
  if (!tab) return;
  applyingHash = true;
  switchTab(name, tab);
  applyingHash = false;
  if (name === 'devices' && arg !== undefined) { document.getElementById('devSearch').value = arg; if (state) renderAll(); }
}
window.addEventListener('hashchange', applyHash);

async function fetchDashboard() {
  try {
    const r = await fetch('/api/intune/dashboard?_t=' + Date.now());
    state = await r.json();
    renderAll();
  } catch (e) {
    document.getElementById('syncState').textContent = 'Reconnecting...';
  }
}

async function loadCatalog() {
  const r = await fetch('/api/intune/catalog');
  const d = await r.json();
  catalog = d.endpoints || [];
  catalogLoaded = true;
  renderCatalog();
}

function renderCatalog() {
  const q = (document.getElementById('catSearch').value || '').toLowerCase();
  const filtered = q ? catalog.filter(c => (c.category + ' ' + c.title + ' ' + c.http).toLowerCase().includes(q)) : catalog;
  document.getElementById('catCount').textContent = `Showing ${Math.min(filtered.length, 150)} of ${filtered.length} matching endpoints (Total: ${catalog.length})`;
  document.getElementById('catBody').innerHTML = filtered.slice(0, 150).map(c =>
    `<tr><td>${c.category}</td><td><a href="${c.doc_url}" target="_blank" style="color:#38bdf8">${c.title}</a></td><td class="mono">${c.http}</td><td class="mono">${(c.permissions||[]).slice(0,2).join(', ')}</td></tr>`
  ).join('');
}

function renderAll() {
  const devs = state.devices || [];
  const ops = state.operations || [];
  const onlineCnt = devs.filter(d => d.onlineStatus === 'online').length;
  const offlineCnt = devs.length - onlineCnt;
  const compCnt = devs.filter(d => d.complianceState === 'compliant').length;
  const pendCnt = ops.filter(o => o.status === 'PENDING').length;
  const retCnt = devs.filter(d => ['retired','wiped','retireIssued','wipeIssued'].includes(d.managementState)).length;

  document.getElementById('kTotal').textContent = devs.length;
  document.getElementById('kOnline').textContent = `${onlineCnt} / ${offlineCnt}`;
  document.getElementById('kComp').textContent = compCnt;
  document.getElementById('kPend').textContent = pendCnt;
  document.getElementById('kRet').textContent = retCnt;
  document.getElementById('byodToggle').checked = !!(state.settings && state.settings.allowByodFullWipe);

  const q = (document.getElementById('devSearch').value || '').toLowerCase();
  const f = document.getElementById('devFilter').value;
  const list = devs.filter(d => {
    if (f === 'company' && d.managedDeviceOwnerType !== 'company') return false;
    if (f === 'personal' && d.managedDeviceOwnerType !== 'personal') return false;
    if (f === 'offline' && d.onlineStatus !== 'offline') return false;
    if (f === 'compliant' && d.complianceState !== 'compliant') return false;
    if (f === 'noncompliant' && d.complianceState !== 'noncompliant') return false;
    if (f === 'retired' && !['retired','wiped','retireIssued','wipeIssued'].includes(d.managementState)) return false;
    if (q) {
      const hay = `${d.id} ${d.deviceName} ${d.userPrincipalName} ${d.userDisplayName} ${d.workerId} ${d.serialNumber}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  document.getElementById('devBody').innerHTML = list.map(d => {
    const compCls = d.complianceState === 'compliant' ? 'b-ok' : (d.complianceState === 'noncompliant' ? 'b-bad' : 'b-warn');
    const stCls = d.managementState === 'managed' ? 'b-info' : (d.managementState.includes('Issued') ? 'b-warn' : 'b-bad');
    const onBtn = d.onlineStatus === 'offline'
      ? `<button class="btn btn-sm btn-primary" onclick="checkin('${d.id}')">Check-In (Online)</button>`
      : `<button class="btn btn-sm" onclick="toggleOnline('${d.id}', 'offline')">Go Offline</button>`;
    return `<tr>
      <td><strong>${d.deviceName}</strong><div class="sub mono">${d.id} &bull; ${d.operatingSystem} ${d.osVersion} &bull; ${d.serialNumber}</div></td>
      <td>${d.userDisplayName}<div class="sub mono">${d.userPrincipalName} (${d.workerId})</div></td>
      <td><span class="badge ${d.managedDeviceOwnerType==='company'?'b-info':'b-warn'}">${d.managedDeviceOwnerType}</span></td>
      <td><span class="badge ${d.onlineStatus==='online'?'b-ok':'b-bad'}">${d.onlineStatus}</span>${d.isLocked?' <span class="badge b-warn">locked</span>':''}</td>
      <td><span class="badge ${compCls}">${d.complianceState}</span> <span class="badge ${stCls}">${d.managementState}</span></td>
      <td>
        <select onchange="setFault('${d.id}', this.value)" style="padding:4px 6px;font-size:11px;">
          ${(state.faultModes || ['NONE','DELAY_UNTIL_DEVICE_ONLINE','HTTP_503','HTTP_429','SUCCESS_NO_MUTATION','TIMEOUT_AFTER_ACCEPT']).map(fm => `<option value="${fm}" ${d.faultMode===fm?'selected':''}>${fm}</option>`).join('')}
        </select>
        ${(d.faultMode && d.faultMode !== 'NONE') ? `<div class="sub">${d.faultRemaining ? d.faultRemaining + ' left, then clears' : 'until cleared'}</div>` : ''}
      </td>
      <td style="white-space:nowrap;">
        <button class="btn btn-sm" onclick="showDevice('${d.id}')">Details</button>
        ${onBtn}
        <button class="btn btn-sm" onclick="act('${d.id}','syncDevice')">Sync</button>
        <button class="btn btn-sm" onclick="act('${d.id}','remoteLock')">Lock</button>
        <button class="btn btn-sm" onclick="act('${d.id}','retire')">Retire</button>
        <button class="btn btn-sm btn-danger" onclick="act('${d.id}','wipe')">Wipe</button>
      </td>
    </tr>`;
  }).join('');

  document.getElementById('opsBody').innerHTML = ops.map(o =>
    `<tr><td class="mono">${o.operation_id}</td><td>${o.deviceName} (${o.device_id})</td><td class="mono">${o.action}</td><td><span class="badge ${o.status==='COMPLETED'?'b-ok':(o.status==='PENDING'?'b-warn':'b-bad')}">${o.status}</span></td><td class="mono">${o.case_id ? o.case_id + '<br><span style="color:#888">' + (o.requestedBy||'') + '</span>' : '<span style="color:#888">portal / manual</span>'}${o.callbackDelivered===true ? '<br><span class="badge b-ok" title="Simulator convenience - real Intune is polled via deviceActionResults">callback sent (sim only)</span>' : (o.callbackDelivered===false ? '<br><span class="badge b-bad" title="Simulator convenience - real Intune is polled via deviceActionResults">callback failed (sim only)</span>' : '')}</td><td class="mono">${o.lastUpdatedDateTime}</td><td>${o.message}</td></tr>`
  ).join('') || '<tr><td colspan="7" class="sub">No remote operations issued yet.</td></tr>';

  document.getElementById('polBody').innerHTML = (state.compliancePolicies || []).map(p =>
    `<tr><td class="mono">${p.id}</td><td>${p.displayName}</td><td class="mono">${p['@odata.type']||''}</td><td>${p.description||''}</td></tr>`
  ).join('');
  document.getElementById('cfgBody').innerHTML = (state.deviceConfigurations || []).map(c =>
    `<tr><td class="mono">${c.id}</td><td>${c.displayName}</td><td class="mono">${c['@odata.type']||''}</td><td>${c.description||''}</td></tr>`
  ).join('');
  document.getElementById('mappBody').innerHTML = (state.mobileApps || []).map(m =>
    `<tr><td class="mono">${m.id}</td><td>${m.displayName}</td><td>${m.publisher}</td><td><span class="badge b-ok">${m.publishingState}</span></td></tr>`
  ).join('');
  const detRows = (state.detectedApps || []).map(a => `<tr><td class="mono">${a.id}</td><td>${a.displayName} (${a.version})</td><td>${a.platform}</td><td>Devices: ${a.deviceCount}</td></tr>`).join('');
  const apRows = (state.autopilot || []).map(a => `<tr><td class="mono">${a.id}</td><td>Autopilot: ${a.serialNumber} (${a.userPrincipalName})</td><td>${a.manufacturer} ${a.model}</td><td><span class="badge b-info">${a.enrollmentState}</span></td></tr>`).join('');
  document.getElementById('detBody').innerHTML = detRows + apRows;
  document.getElementById('auditBody').innerHTML = (state.auditEvents || []).slice(0, 80).map(e =>
    `<tr><td class="mono">${e.activityDateTime}</td><td>${e.activity}</td><td>${e.category}</td><td><span class="badge ${e.activityResult==='success'?'b-ok':(e.activityResult==='pending'?'b-warn':'b-bad')}">${e.activityResult}</span></td><td>${(e.resources&&e.resources[0]&&e.resources[0].displayName)||''}</td><td>${e.details||''}</td></tr>`
  ).join('');
  renderDeviceModal();
}

async function act(id, action) {
  const r = await fetch(`/v1.0/deviceManagement/managedDevices/${id}/${action}`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: '{}' });
  const d = await r.json();
  toast(r.ok ? `${action}: ${d.message || d.status}` : `Error (${r.status}): ${d.error ? d.error.message : JSON.stringify(d)}`);
  fetchDashboard();
}
async function checkin(id) {
  const r = await fetch(`/api/intune/devices/${id}/checkin`, { method: 'POST' });
  const d = await r.json();
  toast(d.message || 'Checked in');
  fetchDashboard();
}
async function toggleOnline(id, status) {
  await fetch(`/api/intune/devices/${id}/toggle_online`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({onlineStatus: status}) });
  toast(`Device set to ${status}`);
  fetchDashboard();
}
async function setFault(id, faultMode) {
  const body = {faultMode};
  const cnt = (document.getElementById('faultCount').value || '').trim();
  const retry = (document.getElementById('faultRetry').value || '').trim();
  if (cnt && faultMode !== 'NONE') body.count = cnt;
  if (retry) body.retryAfterSeconds = retry;
  const r = await fetch(`/api/intune/devices/${id}/fault`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) });
  const d = await r.json();
  toast(r.ok ? `Fault mode set to ${faultMode}${body.count ? ' (fires ' + body.count + 'x, then clears)' : ''}` : `Error: ${d.error}`);
  fetchDashboard();
}
let openDeviceId = null;
function showDevice(id) { openDeviceId = id; renderDeviceModal(); document.getElementById('deviceModal').style.display = 'flex'; }
function closeDeviceModal() { openDeviceId = null; document.getElementById('deviceModal').style.display = 'none'; }
function renderDeviceModal() {
  if (!openDeviceId) return;
  const d = (state.devices || []).find(x => x.id === openDeviceId);
  if (!d) return;
  document.getElementById('dmTitle').textContent = d.deviceName;
  document.getElementById('dmSub').textContent = `${d.id} • ${d.serialNumber} • ${d.workerId}`;
  const props = ['userPrincipalName','managedDeviceOwnerType','operatingSystem','osVersion','manufacturer','model','deviceEnrollmentType','onlineStatus','managementState','complianceState','isLocked','lastSyncDateTime','faultMode'];
  document.getElementById('dmProps').innerHTML = props.map(p => `<div><span class="sub">${p}</span> <span class="mono">${d[p]}</span></div>`).join('');
  const recs = (d.deviceActionResults || []).slice().reverse();
  document.getElementById('dmActions').innerHTML = recs.map(a => {
    const cls = a.actionState === 'done' ? 'b-ok' : (a.actionState === 'pending' ? 'b-warn' : 'b-bad');
    return `<tr><td class="mono">${a.actionName}</td><td><span class="badge ${cls}">${a.actionState}</span></td><td class="mono">${a.startDateTime}</td><td class="mono">${a.lastUpdatedDateTime}</td></tr>`;
  }).join('') || '<tr><td colspan="4" class="sub">No remote actions issued to this device.</td></tr>';
}
async function toggleByodPolicy() {
  const val = document.getElementById('byodToggle').checked;
  await fetch('/api/intune/settings', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({allowByodFullWipe: val}) });
  toast(`allowByodFullWipe = ${val}`);
}
async function resetDemo() {
  const r = await fetch('/api/intune/reset_test_data', { method: 'POST' });
  const d = await r.json();
  toast(d.message);
  fetchDashboard();
}
function openEnrollModal() { document.getElementById('enrollModal').style.display = 'flex'; }
function closeEnrollModal() { document.getElementById('enrollModal').style.display = 'none'; }
async function submitEnroll() {
  const payload = {
    deviceName: document.getElementById('mDevName').value,
    userPrincipalName: document.getElementById('mUpn').value,
    userDisplayName: document.getElementById('mDisp').value,
    workerId: document.getElementById('mWorker').value,
    operatingSystem: document.getElementById('mOs').value,
    managedDeviceOwnerType: document.getElementById('mOwner').value,
    onlineStatus: document.getElementById('mOnline').value
  };
  const r = await fetch('/v1.0/deviceManagement/managedDevices', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload) });
  const d = await r.json();
  closeEnrollModal();
  toast(`Enrolled ${d.deviceName} (${d.id})`);
  fetchDashboard();
}

applyHash();
fetchDashboard();
setInterval(fetchDashboard, 2500);
</script>
</body>
</html>"""


@app.route("/", methods=["GET"])
@app.route("/portal", methods=["GET"])
def portal():
    return render_template_string(PORTAL_HTML)


# -------------------- Microsoft Graph v1.0 Managed Devices --------------------

@app.route("/v1.0/deviceManagement/managedDevices", methods=["GET", "POST"])
def graph_managed_devices():
    if request.method == "GET":
        return jsonify(apply_odata(intune.list_devices(), "deviceManagement/managedDevices"))
    payload = request.get_json(silent=True) or {}
    created = intune.create_device(payload)
    return jsonify(created), 201


@app.route("/v1.0/deviceManagement/managedDevices/<device_id>", methods=["GET", "PATCH", "DELETE"])
def graph_managed_device_item(device_id):
    if request.method == "GET":
        dev = intune.find_device(device_id)
        if not dev:
            return jsonify({"error": {"code": "ResourceNotFound", "message": f"Device '{device_id}' not found."}}), 404
        select_raw = request.args.get("$select", "").strip()
        if select_raw:
            cols = [c.strip() for c in select_raw.split(",") if c.strip()]
            return jsonify({c: dev.get(c) for c in cols if c in dev})
        return jsonify(dev)

    if request.method == "PATCH":
        payload = request.get_json(silent=True) or {}
        ok, res = intune.update_device(device_id, payload)
        if not ok:
            return jsonify({"error": {"code": "ResourceNotFound", "message": res}}), 404
        return jsonify(res), 200

    ok, msg = intune.delete_device(device_id)
    if not ok:
        return jsonify({"error": {"code": "ResourceNotFound", "message": msg}}), 404
    return "", 204


@app.route("/v1.0/users/<path:user_id>/managedDevices", methods=["GET"])
def graph_user_managed_devices(user_id):
    devs = intune.find_devices_for_user(user_id)
    return jsonify(apply_odata(devs, f"users('{user_id}')/managedDevices"))


@app.route("/v1.0/deviceManagement/managedDeviceOverview", methods=["GET", "PATCH"])
def graph_managed_device_overview():
    return jsonify(intune.get_managed_device_overview())


@app.route("/v1.0/deviceManagement/managedDevices/<device_id>/detectedApps", methods=["GET"])
def graph_device_detected_apps(device_id):
    dev = intune.find_device(device_id)
    if not dev:
        return jsonify({"error": {"code": "ResourceNotFound", "message": f"Device '{device_id}' not found."}}), 404
    all_apps = intune.data.get("detectedApps", {})
    dev_apps = [all_apps[aid] for aid in dev.get("detectedAppIds", []) if aid in all_apps]
    return jsonify(apply_odata(dev_apps, f"deviceManagement/managedDevices('{dev['id']}')/detectedApps"))


@app.route("/v1.0/deviceManagement/managedDevices/<device_id>/<action>", methods=["POST"])
def graph_managed_device_action(device_id, action):
    if action not in SUPPORTED_DEVICE_ACTIONS:
        return jsonify({"error": {"code": "BadRequest", "message": f"Unknown action '{action}'."}}), 400
    payload = request.get_json(silent=True) or {}
    cb_url = payload.pop("callbackUrl", None) or request.args.get("callbackUrl")
    status_code, body = intune.issue_device_action(device_id, action, params=payload, callback_url=cb_url)
    if status_code in (200, 202) and request.args.get("graph_204", "").lower() == "true":
        resp = app.make_response(("", 204))
        resp.headers["Operation-Location"] = f"/v1.0/operations/{body['operation_id']}"
        return resp
    return _action_response(status_code, body, "/v1.0/operations")


def _action_response(status_code, body, ops_base):
    resp = jsonify(body)
    resp.status_code = status_code
    if isinstance(body, dict) and body.get("operation_id"):
        resp.headers["Operation-Location"] = f"{ops_base}/{body['operation_id']}"
    if status_code == 429:
        retry = ((body or {}).get("error") or {}).get("retryAfterSeconds") or DEFAULT_RETRY_AFTER_SECONDS
        resp.headers["Retry-After"] = str(retry)
    return resp


# -------------------- Compliance Policies & Configurations --------------------

@app.route("/v1.0/deviceManagement/deviceCompliancePolicies", methods=["GET", "POST"])
def graph_compliance_policies():
    if request.method == "GET":
        return jsonify(apply_odata(intune.list_collection("deviceCompliancePolicies"), "deviceManagement/deviceCompliancePolicies"))
    payload = request.get_json(silent=True) or {}
    return jsonify(intune.create_item("deviceCompliancePolicies", payload, "pol")), 201


@app.route("/v1.0/deviceManagement/deviceCompliancePolicies/<policy_id>", methods=["GET", "PATCH", "DELETE"])
def graph_compliance_policy_item(policy_id):
    if request.method == "GET":
        item = intune.get_item("deviceCompliancePolicies", policy_id)
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "Policy not found"}}), 404)
    if request.method == "PATCH":
        item = intune.update_item("deviceCompliancePolicies", policy_id, request.get_json(silent=True) or {})
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "Policy not found"}}), 404)
    return ("", 204) if intune.delete_item("deviceCompliancePolicies", policy_id) else (jsonify({"error": {"code": "ResourceNotFound", "message": "Policy not found"}}), 404)


@app.route("/v1.0/deviceManagement/deviceCompliancePolicies/<policy_id>/assign", methods=["POST"])
def graph_compliance_policy_assign(policy_id):
    payload = request.get_json(silent=True) or {}
    item = intune.update_item("deviceCompliancePolicies", policy_id, {"assignments": payload.get("assignments", [])})
    if not item:
        return jsonify({"error": {"code": "ResourceNotFound", "message": "Policy not found"}}), 404
    return jsonify(apply_odata(item.get("assignments", []), "deviceCompliancePolicyAssignments"))


@app.route("/v1.0/deviceManagement/deviceCompliancePolicies/<policy_id>/scheduleActionsForRules", methods=["POST"])
def graph_compliance_schedule_actions(policy_id):
    payload = request.get_json(silent=True) or {}
    item = intune.update_item("deviceCompliancePolicies", policy_id, {"scheduledActionsForRule": payload.get("deviceComplianceScheduledActionForRules", [])})
    return ("", 204) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "Policy not found"}}), 404)


@app.route("/v1.0/deviceManagement/deviceCompliancePolicies/<policy_id>/deviceStatuses", methods=["GET"])
def graph_compliance_device_statuses(policy_id):
    if not intune.get_item("deviceCompliancePolicies", policy_id):
        return jsonify({"error": {"code": "ResourceNotFound", "message": "Policy not found"}}), 404
    statuses = [
        {
            "id": f"status-{policy_id}-{d['id']}",
            "deviceDisplayName": d["deviceName"],
            "userName": d["userDisplayName"],
            "userPrincipalName": d["userPrincipalName"],
            "status": d["complianceState"],
            "lastReportedDateTime": d["lastSyncDateTime"],
            "deviceModel": d["model"],
        }
        for d in intune.list_devices()
    ]
    return jsonify(apply_odata(statuses, "deviceComplianceDeviceStatuses"))


@app.route("/v1.0/deviceManagement/deviceCompliancePolicySettingStateSummaries", methods=["GET"])
def graph_compliance_summaries():
    devs = intune.list_devices()
    summaries = [
        {
            "id": "sum-bitlocker",
            "setting": "EncryptionRequired",
            "settingName": "Require BitLocker / Device Encryption",
            "compliantDeviceCount": sum(1 for d in devs if d.get("isEncrypted")),
            "nonCompliantDeviceCount": sum(1 for d in devs if not d.get("isEncrypted")),
            "errorDeviceCount": 0,
            "conflictDeviceCount": 0,
        }
    ]
    return jsonify(apply_odata(summaries, "deviceCompliancePolicySettingStateSummaries"))


@app.route("/v1.0/deviceManagement/deviceConfigurations", methods=["GET", "POST"])
def graph_device_configurations():
    if request.method == "GET":
        return jsonify(apply_odata(intune.list_collection("deviceConfigurations"), "deviceManagement/deviceConfigurations"))
    return jsonify(intune.create_item("deviceConfigurations", request.get_json(silent=True) or {}, "cfg")), 201


@app.route("/v1.0/deviceManagement/deviceConfigurations/<cfg_id>", methods=["GET", "PATCH", "DELETE"])
def graph_device_configuration_item(cfg_id):
    if request.method == "GET":
        item = intune.get_item("deviceConfigurations", cfg_id)
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "Configuration not found"}}), 404)
    if request.method == "PATCH":
        item = intune.update_item("deviceConfigurations", cfg_id, request.get_json(silent=True) or {})
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "Configuration not found"}}), 404)
    return ("", 204) if intune.delete_item("deviceConfigurations", cfg_id) else (jsonify({"error": {"code": "ResourceNotFound", "message": "Configuration not found"}}), 404)


@app.route("/v1.0/deviceManagement/deviceConfigurations/<cfg_id>/assign", methods=["POST"])
def graph_device_configuration_assign(cfg_id):
    payload = request.get_json(silent=True) or {}
    item = intune.update_item("deviceConfigurations", cfg_id, {"assignments": payload.get("assignments", [])})
    if not item:
        return jsonify({"error": {"code": "ResourceNotFound", "message": "Configuration not found"}}), 404
    return jsonify(apply_odata(item.get("assignments", []), "deviceConfigurationAssignments"))


# -------------------- Apps, Autopilot, RBAC, Audit Events --------------------

@app.route("/v1.0/deviceManagement/detectedApps", methods=["GET", "POST"])
def graph_detected_apps():
    if request.method == "GET":
        return jsonify(apply_odata(intune.list_collection("detectedApps"), "deviceManagement/detectedApps"))
    return jsonify(intune.create_item("detectedApps", request.get_json(silent=True) or {}, "app-det")), 201


@app.route("/v1.0/deviceManagement/detectedApps/<app_id>", methods=["GET", "PATCH", "DELETE"])
def graph_detected_app_item(app_id):
    if request.method == "GET":
        item = intune.get_item("detectedApps", app_id)
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "DetectedApp not found"}}), 404)
    if request.method == "PATCH":
        item = intune.update_item("detectedApps", app_id, request.get_json(silent=True) or {})
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "DetectedApp not found"}}), 404)
    return ("", 204) if intune.delete_item("detectedApps", app_id) else (jsonify({"error": {"code": "ResourceNotFound", "message": "DetectedApp not found"}}), 404)


@app.route("/v1.0/deviceAppManagement/mobileApps", methods=["GET", "POST"])
def graph_mobile_apps():
    if request.method == "GET":
        return jsonify(apply_odata(intune.list_collection("mobileApps"), "deviceAppManagement/mobileApps"))
    return jsonify(intune.create_item("mobileApps", request.get_json(silent=True) or {}, "mapp")), 201


@app.route("/v1.0/deviceAppManagement/mobileApps/<app_id>", methods=["GET", "PATCH", "DELETE"])
def graph_mobile_app_item(app_id):
    if request.method == "GET":
        item = intune.get_item("mobileApps", app_id)
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "MobileApp not found"}}), 404)
    if request.method == "PATCH":
        item = intune.update_item("mobileApps", app_id, request.get_json(silent=True) or {})
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "MobileApp not found"}}), 404)
    return ("", 204) if intune.delete_item("mobileApps", app_id) else (jsonify({"error": {"code": "ResourceNotFound", "message": "MobileApp not found"}}), 404)


@app.route("/v1.0/deviceAppManagement/mobileApps/<app_id>/assignments", methods=["GET", "POST"])
def graph_mobile_app_assignments(app_id):
    app_obj = intune.get_item("mobileApps", app_id)
    if not app_obj:
        return jsonify({"error": {"code": "ResourceNotFound", "message": "MobileApp not found"}}), 404
    if request.method == "GET":
        return jsonify(apply_odata(app_obj.get("assignments", []), "mobileAppAssignments"))
    payload = request.get_json(silent=True) or {}
    assignment = {**payload, "id": payload.get("id") or f"massign-{uuid.uuid4().hex[:8]}"}
    assignments = app_obj.setdefault("assignments", [])
    assignments.append(assignment)
    intune.save()
    return jsonify(assignment), 201


@app.route("/v1.0/deviceAppManagement/mobileApps/<app_id>/assign", methods=["POST"])
def graph_mobile_app_assign(app_id):
    payload = request.get_json(silent=True) or {}
    item = intune.update_item("mobileApps", app_id, {"assignments": payload.get("mobileAppAssignments", [])})
    if not item:
        return jsonify({"error": {"code": "ResourceNotFound", "message": "MobileApp not found"}}), 404
    return "", 204


@app.route("/v1.0/deviceManagement/windowsAutopilotDeviceIdentities", methods=["GET", "POST"])
def graph_autopilot():
    if request.method == "GET":
        return jsonify(apply_odata(intune.list_collection("windowsAutopilotDeviceIdentities"), "windowsAutopilotDeviceIdentities"))
    return jsonify(intune.create_item("windowsAutopilotDeviceIdentities", request.get_json(silent=True) or {}, "ap")), 201


@app.route("/v1.0/deviceManagement/windowsAutopilotDeviceIdentities/<ap_id>", methods=["GET", "DELETE"])
def graph_autopilot_item(ap_id):
    if request.method == "GET":
        item = intune.get_item("windowsAutopilotDeviceIdentities", ap_id)
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "Autopilot device not found"}}), 404)
    return ("", 204) if intune.delete_item("windowsAutopilotDeviceIdentities", ap_id) else (jsonify({"error": {"code": "ResourceNotFound", "message": "Autopilot device not found"}}), 404)


@app.route("/v1.0/deviceManagement/roleDefinitions", methods=["GET", "POST"])
def graph_roles():
    if request.method == "GET":
        return jsonify(apply_odata(intune.list_collection("roleDefinitions"), "deviceManagement/roleDefinitions"))
    return jsonify(intune.create_item("roleDefinitions", request.get_json(silent=True) or {}, "role")), 201


@app.route("/v1.0/deviceManagement/roleDefinitions/<role_id>", methods=["GET", "PATCH", "DELETE"])
def graph_role_item(role_id):
    if request.method == "GET":
        item = intune.get_item("roleDefinitions", role_id)
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "Role not found"}}), 404)
    if request.method == "PATCH":
        item = intune.update_item("roleDefinitions", role_id, request.get_json(silent=True) or {})
        return (jsonify(item), 200) if item else (jsonify({"error": {"code": "ResourceNotFound", "message": "Role not found"}}), 404)
    return ("", 204) if intune.delete_item("roleDefinitions", role_id) else (jsonify({"error": {"code": "ResourceNotFound", "message": "Role not found"}}), 404)


@app.route("/v1.0/deviceManagement/auditEvents", methods=["GET", "POST"])
def graph_audit_events():
    if request.method == "GET":
        return jsonify(apply_odata(list(intune.data.get("auditEvents", [])), "deviceManagement/auditEvents"))
    payload = request.get_json(silent=True) or {}
    ev = intune._add_audit_event(
        activity=payload.get("activity", "Custom Audit Event"),
        category=payload.get("category", "Custom"),
        operation_type=payload.get("activityOperationType", "Create"),
        result=payload.get("activityResult", "success"),
        details=payload.get("details", ""),
    )
    intune.save()
    return jsonify(ev), 201


# -------------------- Operations, Offboarding & Simulator Controls --------------------

@app.route("/v1.0/operations", methods=["GET"])
@app.route("/v1/operations", methods=["GET"])
def list_operations():
    ops = list(intune.data.get("operations", {}).values())
    ops.sort(key=lambda o: o.get("lastUpdatedDateTime", ""), reverse=True)
    return jsonify({"count": len(ops), "value": ops})


@app.route("/v1.0/operations/<operation_id>", methods=["GET"])
@app.route("/v1/operations/<operation_id>", methods=["GET"])
def get_operation(operation_id):
    op = intune.data.get("operations", {}).get(operation_id)
    if not op:
        return jsonify({"error": {"code": "ResourceNotFound", "message": f"Operation '{operation_id}' not found."}}), 404
    return jsonify(op)


@app.route("/v1/intune/devices", methods=["GET"])
def canonical_list_devices():
    """SupportFlo discovery: every managed device (corporate + BYOD) of one worker, matched by worker id only."""
    worker_id = (request.args.get("worker_id") or "").strip()
    if not worker_id:
        return jsonify({"error": {"code": "BadRequest", "message": "worker_id is required."}}), 400
    items = [{**d, "match_method": "WORKER_ID"} for d in intune.find_devices_by_worker(worker_id)]
    return jsonify({"worker_id": worker_id, "coverage": "COMPLETE", "count": len(items), "items": items})


@app.route("/v1/intune/devices/<device_id>/commands", methods=["POST"])
def canonical_issue_command(device_id):
    """Runtime command path. Optional: expected_worker_id (identity check, 409 IDENTITY_MISMATCH), case_id /
    execution_id (stored on the operation and its audit row), Idempotency-Key header (replay, no duplicate command)."""
    payload = request.get_json(silent=True) or {}
    action = payload.get("command") or payload.get("action")
    if not action or not isinstance(action, str):
        return jsonify({"result_code": "BAD_REQUEST", "reason": "COMMAND_REQUIRED",
                        "error": {"code": "BadRequest",
                                  "message": "'command' is required (e.g. remoteLock, retire, wipe, syncDevice)."}}), 400
    action = COMMAND_ALIASES.get(action, action)
    if action not in SUPPORTED_DEVICE_ACTIONS:
        return jsonify({"result_code": "BAD_REQUEST", "reason": "UNSUPPORTED_COMMAND",
                        "error": {"code": "BadRequest", "message": f"Unsupported Intune remote action '{action}'.",
                                  "supported": sorted(SUPPORTED_DEVICE_ACTIONS) + sorted(COMMAND_ALIASES)}}), 400
    status_code, body = intune.issue_command_canonical(
        device_id, action,
        params=payload.get("parameters") or {},
        callback_url=payload.get("callbackUrl"),
        expected_worker_id=payload.get("expected_worker_id"),
        case_id=payload.get("case_id"),
        execution_id=payload.get("execution_id"),
        idempotency_key=request.headers.get("Idempotency-Key"),
    )
    return _action_response(status_code, body, "/v1/operations")


@app.route("/api/intune/devices/<device_id>/checkin", methods=["POST", "GET"])
def api_device_checkin(device_id):
    ok, res = intune.checkin_device(device_id)
    return jsonify(res), (200 if ok else 404)


@app.route("/api/intune/devices/<device_id>/toggle_online", methods=["POST"])
def api_device_toggle_online(device_id):
    payload = request.get_json(silent=True) or {}
    status = payload.get("onlineStatus", "offline")
    if status not in ("online", "offline"):
        return jsonify({"error": "onlineStatus must be 'online' or 'offline'"}), 400
    ok, res = intune.update_device(device_id, {"onlineStatus": status})
    return jsonify(res), (200 if ok else 404)


@app.route("/api/intune/devices/<device_id>/fault", methods=["POST"])
def api_device_fault(device_id):
    """faultMode (one of FAULT_MODES); optional count / occurrences (fire N times, then clear to NONE - omit for a
    fault that stays until cleared); optional retryAfterSeconds (Retry-After for HTTP_429)."""
    payload = request.get_json(silent=True) or {}
    fault_mode = payload.get("faultMode", "NONE")
    if fault_mode not in FAULT_MODES:
        return jsonify({"error": f"faultMode must be one of {list(FAULT_MODES)}"}), 400
    count = payload.get("count", payload.get("occurrences"))
    retry_after = payload.get("retryAfterSeconds")
    try:
        count = int(count) if count not in (None, "") else None
        retry_after = int(retry_after) if retry_after not in (None, "") else None
    except (TypeError, ValueError):
        return jsonify({"error": "count and retryAfterSeconds must be integers"}), 400
    if (count is not None and count < 1) or (retry_after is not None and retry_after < 0):
        return jsonify({"error": "count must be >= 1 and retryAfterSeconds >= 0"}), 400
    ok, res = intune.set_fault(device_id, fault_mode, count=count, retry_after_seconds=retry_after)
    if not ok:
        return jsonify({"error": res}), 404
    return jsonify(res), 200


@app.route("/api/intune/settings", methods=["GET", "POST"])
def api_settings():
    if request.method == "POST":
        payload = request.get_json(silent=True) or {}
        with intune.lock:
            settings = intune.data.setdefault("settings", {})
            if "allowByodFullWipe" in payload:
                settings["allowByodFullWipe"] = bool(payload["allowByodFullWipe"])
            intune.save()
    return jsonify(intune.data.get("settings", {}))


@app.route("/api/intune/reset_test_data", methods=["GET", "POST"])
def api_reset_test_data():
    with intune.lock:
        intune.seed_default_data()
        intune.save()
    return jsonify({"status": "SUCCESS", "message": "Default Intune fleet, policies, and apps re-seeded successfully."})


@app.route("/api/intune/dashboard", methods=["GET"])
def api_dashboard():
    intune.reload_if_changed()
    ops = list(intune.data.get("operations", {}).values())
    ops.sort(key=lambda o: o.get("lastUpdatedDateTime", ""), reverse=True)
    return jsonify({
        "devices": intune.list_devices(),
        "operations": ops,
        "compliancePolicies": intune.list_collection("deviceCompliancePolicies"),
        "deviceConfigurations": intune.list_collection("deviceConfigurations"),
        "mobileApps": intune.list_collection("mobileApps"),
        "detectedApps": intune.list_collection("detectedApps"),
        "autopilot": intune.list_collection("windowsAutopilotDeviceIdentities"),
        "auditEvents": intune.data.get("auditEvents", []),
        "settings": intune.data.get("settings", {}),
        "faultModes": list(FAULT_MODES),
        "callbackNote": CALLBACK_NOTE,
    })


@app.route("/api/intune/catalog", methods=["GET"])
def api_catalog():
    if not os.path.exists(CATALOG_FILE):
        return jsonify({"count": 0, "endpoints": []})
    with open(CATALOG_FILE, "r", encoding="utf-8") as f:
        endpoints = json.load(f)
    return jsonify({"count": len(endpoints), "endpoints": endpoints})


@app.route("/api/intune/health", methods=["GET"])
def api_health():
    return jsonify({
        "status": "UP",
        "service": "Microsoft Intune Graph API v1.0 Simulator",
        "port": 5001,
        "devices_count": len(intune.data.get("managedDevices", {})),
        "supported_remote_actions": sorted(SUPPORTED_DEVICE_ACTIONS),
        "fault_modes": list(FAULT_MODES),
        "callbacks": CALLBACK_NOTE,
    })


if __name__ == "__main__":
    print("=" * 66)
    print("  Microsoft Intune Graph API v1.0 Simulator & Admin Portal")
    print("  Web Portal: http://127.0.0.1:5001/ or http://localhost:5001/")
    print("  Graph Base: http://127.0.0.1:5001/v1.0/deviceManagement/")
    print("=" * 66)
    app.run(host="0.0.0.0", port=5001, debug=False, threaded=True)
