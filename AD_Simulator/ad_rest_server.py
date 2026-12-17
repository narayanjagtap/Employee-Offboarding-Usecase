import os
import json
import time
import hmac
from datetime import datetime
from flask import Flask, request, jsonify, render_template_string
from ad_simulator import ActiveDirectorySimulator
from ad_offboarding import OffboardingEngine, DISABLED_USERS_OU

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_shared_token():
    """SIM_SHARED_DEMO_TOKEN from AD_Simulator/.env, else from the process environment.
    The value is never printed or logged."""
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8-sig") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    if k.strip().replace("export ", "") == "SIM_SHARED_DEMO_TOKEN":
                        return v.strip().strip('"').strip("'")
        except Exception:
            pass
    return (os.environ.get("SIM_SHARED_DEMO_TOKEN") or "").strip()


app = Flask("AD_REST_Simulator")
app.config["SIM_SHARED_DEMO_TOKEN"] = _load_shared_token()
ad = ActiveDirectorySimulator()
offb = OffboardingEngine(ad)
offb.ensure_seed()

class DuplicatePathMiddleware:
    """Fixes accidental duplicate /api/ad prefixes from AutomationEdge or HTTP clients."""
    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        path = environ.get('PATH_INFO', '')
        if path.startswith('/api/ad/api/ad/'):
            environ['PATH_INFO'] = path.replace('/api/ad/api/ad/', '/api/ad/', 1)
        elif path.startswith('/api/ad/api/ad'):
            environ['PATH_INFO'] = '/api/ad' + path[len('/api/ad/api/ad'):]
        return self.wsgi_app(environ, start_response)

app.wsgi_app = DuplicatePathMiddleware(app.wsgi_app)

@app.before_request
def handle_before_request():
    """Ensure every request has the freshest data and handle CORS preflight."""
    ad.reload_if_changed()
    if request.method == "OPTIONS":
        response = app.make_default_options_response()
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS, HEAD"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, Accept, Origin, Idempotency-Key, X-Execution-Id, X-Admin-Key"
        response.headers["Access-Control-Max-Age"] = "86400"
        return response
    # Canonical SupportFlo API: bearer token (shared demo token). Empty token = dev mode, accept all.
    if request.path.startswith("/v1/"):
        expected = app.config.get("SIM_SHARED_DEMO_TOKEN") or ""
        if expected:
            auth = request.headers.get("Authorization", "")
            supplied = auth[7:].strip() if auth[:7].lower() == "bearer " else ""
            if not hmac.compare_digest(supplied.encode(), expected.encode()):
                return jsonify({"error": {"code": "InvalidAuthenticationToken",
                                          "message": "Missing or invalid bearer token"}}), 401

@app.after_request
def add_cors_and_cache_headers(response):
    """Add CORS headers and prevent any caching so directory changes are immediate."""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS, HEAD"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, Accept, Origin, Idempotency-Key, X-Execution-Id, X-Admin-Key"
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

PORTAL_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Active Directory Domain Services Portal</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600;700&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #0b0f19;
      --card-bg: rgba(23, 32, 54, 0.75);
      --card-border: rgba(255, 255, 255, 0.08);
      --primary: #3b82f6;
      --primary-hover: #2563eb;
      --primary-glow: rgba(59, 130, 246, 0.35);
      --accent: #8b5cf6;
      --success: #10b981;
      --success-glow: rgba(16, 185, 129, 0.35);
      --warning: #f59e0b;
      --danger: #ef4444;
      --danger-glow: rgba(239, 68, 68, 0.35);
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --font-mono: 'JetBrains Mono', monospace;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      background: radial-gradient(circle at 10% 20%, #171c38, #0b0f19 75%);
      color: var(--text);
      min-height: 100vh;
      padding: 24px;
    }
    .container { max-width: 1340px; margin: 0 auto; }
    
    /* Header */
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 24px;
      padding-bottom: 20px;
      border-bottom: 1px solid var(--card-border);
      flex-wrap: wrap;
      gap: 16px;
    }
    .brand { display: flex; align-items: center; gap: 16px; }
    .brand-icon {
      width: 50px;
      height: 50px;
      background: linear-gradient(135deg, #3b82f6, #8b5cf6);
      border-radius: 14px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 800;
      font-size: 22px;
      color: white;
      box-shadow: 0 10px 25px rgba(59, 130, 246, 0.4);
    }
    .brand h1 { font-size: 22px; font-weight: 700; letter-spacing: -0.5px; }
    .brand p { font-size: 13px; color: var(--text-muted); margin-top: 2px; }
    .brand p strong { color: #cbd5e1; }
    
    .header-actions { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
    
    .status-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: rgba(16, 185, 129, 0.12);
      color: #34d399;
      padding: 6px 14px;
      border-radius: 20px;
      font-size: 13px;
      font-weight: 600;
      border: 1px solid rgba(16, 185, 129, 0.3);
      cursor: pointer;
      user-select: none;
      transition: all 0.2s;
    }
    .status-badge:hover { background: rgba(16, 185, 129, 0.2); }
    .status-badge.paused {
      background: rgba(245, 158, 11, 0.12);
      color: #fbbf24;
      border-color: rgba(245, 158, 11, 0.3);
    }
    .status-badge .dot {
      width: 8px;
      height: 8px;
      background: #34d399;
      border-radius: 50%;
      box-shadow: 0 0 10px #34d399;
      animation: pulse 2s infinite;
    }
    .status-badge.paused .dot {
      background: #fbbf24;
      box-shadow: none;
      animation: none;
    }
    @keyframes pulse {
      0%, 100% { opacity: 1; transform: scale(1); }
      50% { opacity: 0.4; transform: scale(0.85); }
    }

    /* Stats Grid */
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }
    .stat-card {
      background: var(--card-bg);
      backdrop-filter: blur(12px);
      border: 1px solid var(--card-border);
      border-radius: 14px;
      padding: 18px 20px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      transition: transform 0.2s, border-color 0.2s;
    }
    .stat-card:hover { transform: translateY(-2px); border-color: rgba(255, 255, 255, 0.18); }
    .stat-label { font-size: 12px; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.6px; font-weight: 600; }
    .stat-val { font-size: 28px; font-weight: 800; font-family: var(--font-mono); }
    .val-total { color: #f8fafc; }
    .val-locked { color: #f87171; text-shadow: 0 0 15px rgba(248, 113, 113, 0.3); }
    .val-active { color: #34d399; text-shadow: 0 0 15px rgba(52, 211, 153, 0.3); }
    .val-disabled { color: #94a3b8; }

    /* Easy User Creation Banner */
    .quick-create-card {
      background: linear-gradient(135deg, rgba(30, 41, 59, 0.9), rgba(15, 23, 42, 0.95));
      border: 1px solid rgba(59, 130, 246, 0.25);
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.3);
      border-radius: 16px;
      padding: 20px 24px;
      margin-bottom: 24px;
      position: relative;
      overflow: hidden;
    }
    .quick-create-card::before {
      content: '';
      position: absolute;
      top: 0; left: 0; width: 4px; height: 100%;
      background: linear-gradient(to bottom, #3b82f6, #8b5cf6);
    }
    .qc-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
      flex-wrap: wrap;
      gap: 10px;
    }
    .qc-title {
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 16px;
      font-weight: 700;
      color: #fff;
    }
    .qc-presets {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .preset-label {
      font-size: 12px;
      color: var(--text-muted);
      font-weight: 500;
      margin-right: 4px;
    }
    .btn-preset {
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid rgba(255, 255, 255, 0.12);
      color: #e2e8f0;
      padding: 5px 12px;
      border-radius: 20px;
      font-size: 12px;
      cursor: pointer;
      font-weight: 500;
      transition: all 0.2s;
    }
    .btn-preset:hover {
      background: rgba(59, 130, 246, 0.25);
      border-color: #3b82f6;
      color: #fff;
      transform: translateY(-1px);
    }
    .btn-preset.magic {
      background: linear-gradient(135deg, rgba(139, 92, 246, 0.25), rgba(59, 130, 246, 0.25));
      border: 1px solid rgba(139, 92, 246, 0.45);
      color: #c4b5fd;
      font-weight: 600;
    }
    .btn-preset.magic:hover {
      background: linear-gradient(135deg, rgba(139, 92, 246, 0.4), rgba(59, 130, 246, 0.4));
      color: #fff;
      box-shadow: 0 0 15px rgba(139, 92, 246, 0.4);
    }

    .qc-form {
      display: grid;
      grid-template-columns: 1.1fr 1fr 1.2fr 0.9fr 1.1fr 1.1fr auto;
      gap: 12px;
      align-items: center;
    }
    @media (max-width: 1250px) {
      .qc-form { grid-template-columns: 1fr 1fr 1fr; }
    }
    @media (max-width: 700px) {
      .qc-form { grid-template-columns: 1fr; }
    }

    .qc-input-group {
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .qc-input-group label {
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--text-muted);
      font-weight: 600;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .qc-input-group label .hint {
      font-size: 10px;
      color: #38bdf8;
      text-transform: none;
      font-weight: normal;
    }
    .qc-input, .qc-select {
      background: rgba(15, 23, 42, 0.9);
      border: 1px solid var(--card-border);
      color: #fff;
      padding: 10px 14px;
      border-radius: 8px;
      font-size: 13px;
      outline: none;
      transition: all 0.2s;
    }
    .qc-input.highlight-auto {
      border-color: rgba(56, 189, 248, 0.4);
      background: rgba(14, 165, 233, 0.08);
      font-family: var(--font-mono);
      font-weight: 600;
      color: #38bdf8;
    }
    .qc-input:focus, .qc-select:focus {
      border-color: var(--primary);
      box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.2);
    }
    .qc-select option { background: #1e293b; color: #fff; }

    /* Controls Bar */
    .controls {
      display: flex;
      justify-content: space-between;
      gap: 14px;
      margin-bottom: 20px;
      flex-wrap: wrap;
      align-items: center;
    }
    .search-box {
      flex: 1;
      min-width: 280px;
      position: relative;
    }
    .search-input {
      width: 100%;
      background: rgba(15, 23, 42, 0.85);
      border: 1px solid var(--card-border);
      color: var(--text);
      padding: 12px 18px 12px 42px;
      border-radius: 12px;
      font-size: 14px;
      outline: none;
      transition: all 0.2s;
    }
    .search-input:focus {
      border-color: var(--primary);
      box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.2);
    }
    .search-icon {
      position: absolute;
      left: 14px;
      top: 50%;
      transform: translateY(-50%);
      color: var(--text-muted);
      font-size: 16px;
    }

    .filter-chips {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
    }
    .filter-chip {
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid var(--card-border);
      color: var(--text-muted);
      padding: 7px 14px;
      border-radius: 10px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s;
    }
    .filter-chip:hover { color: #fff; background: rgba(255, 255, 255, 0.1); }
    .filter-chip.active {
      background: rgba(59, 130, 246, 0.2);
      border-color: var(--primary);
      color: #60a5fa;
    }

    .btn {
      padding: 10px 18px;
      border-radius: 10px;
      border: none;
      cursor: pointer;
      font-weight: 600;
      font-size: 13px;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      transition: all 0.2s;
      user-select: none;
    }
    .btn:active { transform: scale(0.97); }
    .btn-primary {
      background: linear-gradient(135deg, #3b82f6, #2563eb);
      color: white;
      box-shadow: 0 4px 15px rgba(59, 130, 246, 0.3);
    }
    .btn-primary:hover {
      background: linear-gradient(135deg, #2563eb, #1d4ed8);
      box-shadow: 0 6px 20px rgba(59, 130, 246, 0.45);
    }
    .btn-secondary {
      background: rgba(255, 255, 255, 0.08);
      color: var(--text);
      border: 1px solid var(--card-border);
    }
    .btn-secondary:hover { background: rgba(255, 255, 255, 0.14); }
    .btn-refresh {
      background: rgba(59, 130, 246, 0.15);
      color: #60a5fa;
      border: 1px solid rgba(59, 130, 246, 0.3);
    }
    .btn-refresh:hover { background: rgba(59, 130, 246, 0.25); color: #fff; }
    .btn-sm { padding: 6px 12px; font-size: 12px; border-radius: 7px; }
    
    .btn-unlock { background: rgba(16, 185, 129, 0.2); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35); }
    .btn-unlock:hover { background: rgba(16, 185, 129, 0.35); }
    .btn-lock { background: rgba(239, 68, 68, 0.2); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.35); }
    .btn-lock:hover { background: rgba(239, 68, 68, 0.35); }
    .btn-reset { background: rgba(59, 130, 246, 0.2); color: #60a5fa; border: 1px solid rgba(59, 130, 246, 0.35); }
    .btn-reset:hover { background: rgba(59, 130, 246, 0.35); }
    .btn-edit { background: rgba(139, 92, 246, 0.2); color: #c4b5fd; border: 1px solid rgba(139, 92, 246, 0.35); }
    .btn-edit:hover { background: rgba(139, 92, 246, 0.35); }
    .btn-delete { background: rgba(239, 68, 68, 0.15); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.25); }
    .btn-delete:hover { background: rgba(239, 68, 68, 0.3); color: #fff; }

    /* Table */
    .table-card {
      background: var(--card-bg);
      backdrop-filter: blur(12px);
      border: 1px solid var(--card-border);
      border-radius: 16px;
      overflow: hidden;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
    }
    table { width: 100%; border-collapse: collapse; text-align: left; }
    th {
      background: rgba(15, 23, 42, 0.7);
      padding: 14px 16px;
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.6px;
      color: var(--text-muted);
      border-bottom: 1px solid var(--card-border);
      font-weight: 600;
    }
    td {
      padding: 14px 16px;
      font-size: 13px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.04);
      vertical-align: middle;
      transition: background 0.3s;
    }
    tr:hover td { background: rgba(255, 255, 255, 0.025); }

    /* Highlight Newly Created / Modified Rows */
    @keyframes rowGlow {
      0% { background: rgba(59, 130, 246, 0.35); box-shadow: inset 0 0 15px rgba(59, 130, 246, 0.4); }
      70% { background: rgba(59, 130, 246, 0.15); }
      100% { background: transparent; box-shadow: none; }
    }
    .row-highlight td {
      animation: rowGlow 4s ease-out forwards;
    }

    .user-col { display: flex; flex-direction: column; gap: 2px; }
    .user-name { font-weight: 600; color: #fff; font-size: 14px; }
    .user-id { font-size: 12px; color: var(--text-muted); font-family: var(--font-mono); }
    
    .emp-id-badge {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      background: rgba(14, 165, 233, 0.15);
      color: #38bdf8;
      border: 1px solid rgba(14, 165, 233, 0.35);
      padding: 4px 10px;
      border-radius: 8px;
      font-family: var(--font-mono);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.5px;
      box-shadow: 0 2px 8px rgba(14, 165, 233, 0.15);
    }
    
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 10px;
      border-radius: 12px;
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.3px;
    }
    .badge-locked { background: rgba(239, 68, 68, 0.2); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.4); }
    .badge-active { background: rgba(16, 185, 129, 0.2); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.4); }
    .badge-disabled { background: rgba(148, 163, 184, 0.2); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.4); }
    
    .dept-tag {
      display: inline-block;
      padding: 3px 8px;
      border-radius: 6px;
      background: rgba(255, 255, 255, 0.06);
      font-size: 11px;
      color: #cbd5e1;
    }
    
    .last-action-col {
      display: flex;
      flex-direction: column;
      gap: 2px;
      max-width: 220px;
    }
    .action-text { font-size: 12px; color: #cbd5e1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .action-time { font-size: 11px; color: var(--text-muted); font-family: var(--font-mono); }

    .actions { display: flex; gap: 6px; flex-wrap: wrap; }

    /* Toast */
    #toast {
      position: fixed;
      bottom: 24px;
      right: 24px;
      background: #1e293b;
      color: #fff;
      padding: 14px 22px;
      border-radius: 12px;
      border: 1px solid var(--primary);
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.6);
      display: none;
      align-items: center;
      gap: 12px;
      z-index: 1000;
      animation: slideIn 0.3s ease;
      font-size: 13px;
    }
    @keyframes slideIn { from { transform: translateY(20px); opacity: 0; } to { transform: translateY(0); opacity: 1; } }

    /* Modals */
    .modal {
      position: fixed;
      top: 0; left: 0; right: 0; bottom: 0;
      background: rgba(0,0,0,0.75);
      backdrop-filter: blur(5px);
      display: none;
      align-items: center;
      justify-content: center;
      z-index: 999;
    }
    .modal-box {
      background: #1e293b;
      border: 1px solid var(--card-border);
      border-radius: 16px;
      padding: 24px;
      max-width: 500px;
      width: 90%;
      box-shadow: 0 20px 40px rgba(0,0,0,0.7);
    }
    .modal-box h3 { margin-bottom: 16px; font-size: 18px; color: #fff; }
    .form-group { margin-bottom: 14px; }
    .form-group label { display: block; font-size: 12px; color: var(--text-muted); margin-bottom: 6px; font-weight: 500; }
    .form-control {
      width: 100%;
      background: rgba(15, 23, 42, 0.85);
      border: 1px solid var(--card-border);
      color: var(--text);
      padding: 10px 14px;
      border-radius: 8px;
      font-size: 14px;
      outline: none;
    }
    .form-control:focus {
      border-color: var(--primary);
      box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.2);
    }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">
        <div class="brand-icon">AD</div>
        <div>
          <h1>Active Directory Domain Services Portal</h1>
          <p>Domain: <strong>bank.corp</strong> &bull; Host: <strong>127.0.0.1:5000</strong> &bull; Unified Accounts (Username &amp; Emp ID) &bull; Process Studio Ready</p>
        </div>
      </div>
      <div class="header-actions">
        <div class="status-badge" id="liveSyncBadge" onclick="toggleAutoSync()" title="Click to toggle real-time polling">
          <span class="dot" id="liveSyncDot"></span>
          <span id="liveSyncText">Live Sync: ON (2s)</span>
        </div>
        <button class="btn btn-refresh" onclick="manualRefresh()" id="btnRefresh" title="Force instant sync from ad_directory.json">
          <span id="refreshIcon">&#x21bb;</span> Refresh Now
        </button>
      </div>
    </header>

    <!-- Stats Grid -->
    <div class="stats-grid">
      <div class="stat-card">
        <span class="stat-label">Total Domain Accounts</span>
        <span class="stat-val val-total" id="stat-total">0</span>
      </div>
      <div class="stat-card">
        <span class="stat-label">Locked Accounts (Lockout &gt; 0)</span>
        <span class="stat-val val-locked" id="stat-locked">0</span>
      </div>
      <div class="stat-card">
        <span class="stat-label">Active / Normal (UAC 512)</span>
        <span class="stat-val val-active" id="stat-active">0</span>
      </div>
      <div class="stat-card">
        <span class="stat-label">Disabled (UAC 514)</span>
        <span class="stat-val val-disabled" id="stat-disabled">0</span>
      </div>
    </div>

    <!-- Easy Quick Create User Card -->
    <div class="quick-create-card">
      <div class="qc-header">
        <div class="qc-title">
          <span>⚡ Easy Create New User</span>
          <span style="font-size: 12px; color: var(--text-muted); font-weight: normal;">(Auto-generates unique Employee ID &amp; binds it to a single user account)</span>
        </div>
        <div class="qc-presets">
          <span class="preset-label">1-Click Presets:</span>
          <button class="btn-preset magic" onclick="quickFillRandomTestUser()" title="Generates a realistic test employee with auto-generated Employee ID">&#127922; Random Test User</button>
          <button class="btn-preset" onclick="quickFillPreset('branch_locked')">&#128274; Locked Branch Staff</button>
          <button class="btn-preset" onclick="quickFillPreset('csd_active')">&#128736; CSD Support</button>
          <button class="btn-preset" onclick="quickFillPreset('audit_active')">&#128269; Inspection Auditor</button>
          <button class="btn-preset" onclick="quickFillPreset('ex_disabled')">&#128683; Disabled Account</button>
        </div>
      </div>

      <div class="qc-form">
        <div class="qc-input-group">
          <label>Full Display Name</label>
          <input type="text" id="qc-display" class="qc-input" placeholder="e.g. Rahul Sharma" oninput="autoSuggestUsername()">
        </div>
        <div class="qc-input-group">
          <label>Username (sAMAccountName)</label>
          <input type="text" id="qc-username" class="qc-input" placeholder="e.g. rahul.sharma" oninput="autoSuggestEmail()">
        </div>
        <div class="qc-input-group">
          <label>Email Address</label>
          <input type="email" id="qc-mail" class="qc-input" placeholder="e.g. rahul.sharma@bank.corp" oninput="this.dataset.manualEdited='true'">
        </div>
        <div class="qc-input-group">
          <label>Employee ID <span class="hint">⚡ Auto-Created</span></label>
          <input type="text" id="qc-empid" class="qc-input highlight-auto" placeholder="Auto-generated...">
        </div>
        <div class="qc-input-group">
          <label>Department</label>
          <select id="qc-dept" class="qc-select">
            <option value="Branch Banking">Branch Banking</option>
            <option value="CSD">CSD - Helpdesk</option>
            <option value="Inspection">Inspection &amp; Audit</option>
            <option value="Retail Assets">Retail Assets</option>
            <option value="Corporate Banking">Corporate Banking</option>
            <option value="Engineering">Engineering</option>
          </select>
        </div>
        <div class="qc-input-group">
          <label>Initial Status</label>
          <select id="qc-status" class="qc-select">
            <option value="locked">&#128274; Locked (badPwdCount=5, Test Unlock)</option>
            <option value="active">&#9989; Active / Unlocked (badPwdCount=0)</option>
            <option value="disabled">&#128683; Disabled (UAC=514, Test Escalation)</option>
          </select>
        </div>
        <div class="qc-input-group" style="justify-content: flex-end;">
          <label>&nbsp;</label>
          <button class="btn btn-primary" onclick="quickSubmitUser()" id="btnQuickCreate">
            + Create Account
          </button>
        </div>
      </div>
    </div>

    <!-- Controls Bar -->
    <div class="controls">
      <div class="search-box">
        <span class="search-icon">&#128269;</span>
        <input type="text" id="searchInput" class="search-input" placeholder="Search by username, employee ID (e.g. EP_101), full name, email, department..." oninput="filterTable()">
      </div>
      <div class="filter-chips">
        <button class="filter-chip active" id="chip-all" onclick="setFilter('all')">All (<span id="count-all">0</span>)</button>
        <button class="filter-chip" id="chip-locked" onclick="setFilter('locked')">&#128274; Locked (<span id="count-locked">0</span>)</button>
        <button class="filter-chip" id="chip-active" onclick="setFilter('active')">&#9989; Active (<span id="count-active">0</span>)</button>
        <button class="filter-chip" id="chip-disabled" onclick="setFilter('disabled')">&#128683; Disabled (<span id="count-disabled">0</span>)</button>
      </div>
      <div style="display: flex; gap: 10px;">
        <button class="btn btn-secondary" onclick="resetTestData()">Re-seed Default Accounts</button>
      </div>
    </div>

    <!-- Users Table -->
    <div class="table-card">
      <table>
        <thead>
          <tr>
            <th>User Account</th>
            <th>Employee ID</th>
            <th>Email Address</th>
            <th>Department</th>
            <th>Account Status</th>
            <th>Bad Pwd</th>
            <th>Last AD Action</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody id="userTableBody">
          <tr><td colspan="8" style="text-align: center; padding: 28px; color: var(--text-muted);">Loading user directory...</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- Toast Notification -->
  <div id="toast">
    <span id="toast-msg">Action completed</span>
  </div>

  <!-- Edit User Modal -->
  <div class="modal" id="editModal">
    <div class="modal-box">
      <h3>Edit Active Directory User</h3>
      <input type="hidden" id="edit-original-id">
      <div class="form-group">
        <label>Username (sAMAccountName)</label>
        <input type="text" id="edit-username" class="form-control" readonly style="opacity: 0.7; background: rgba(0,0,0,0.3);">
      </div>
      <div class="form-group">
        <label>Employee ID</label>
        <input type="text" id="edit-empid" class="form-control" style="font-family: var(--font-mono); color: #38bdf8; font-weight: 600;">
      </div>
      <div class="form-group">
        <label>Display Name</label>
        <input type="text" id="edit-display" class="form-control">
      </div>
      <div class="form-group">
        <label>Email Address</label>
        <input type="email" id="edit-mail" class="form-control">
      </div>
      <div class="form-group">
        <label>Department</label>
        <input type="text" id="edit-dept" class="form-control">
      </div>
      <div class="form-group">
        <label>Bad Password Count</label>
        <input type="number" id="edit-badpwd" class="form-control" min="0" max="99">
      </div>
      <div class="form-group" style="display: flex; align-items: center; gap: 10px;">
        <input type="checkbox" id="edit-active">
        <label for="edit-active" style="margin: 0; cursor: pointer;">Account Active (Uncheck to Disable)</label>
      </div>
      <div class="form-group" style="display: flex; align-items: center; gap: 10px;">
        <input type="checkbox" id="edit-locked">
        <label for="edit-locked" style="margin: 0; cursor: pointer;">Account Locked Out</label>
      </div>
      <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 20px;">
        <button type="button" class="btn btn-delete" style="padding: 9px 16px; border-radius: 8px; font-weight: 600;" onclick="deleteUserFromModal()">&#128465; Delete Account</button>
        <div style="display: flex; gap: 10px;">
          <button type="button" class="btn btn-secondary" onclick="closeEditModal()">Cancel</button>
          <button type="button" class="btn btn-primary" onclick="submitEditUser()">Save Changes</button>
        </div>
      </div>
    </div>
  </div>

  <script>
    let allUsers = [];
    let activeFilter = 'all';
    let autoSyncActive = true;
    let autoSyncTimer = null;
    let lastModifiedUsername = null;
    let lastModifiedTime = 0;

    // Fetch next auto-generated Employee ID
    async function fetchNextEmpId() {
      try {
        const res = await fetch('/api/ad/next_emp_id?_t=' + Date.now());
        const data = await res.json();
        if (data.next_employee_id) {
          const empInput = document.getElementById('qc-empid');
          if (!empInput.value || empInput.value.startsWith('EP_')) {
            empInput.value = data.next_employee_id;
          }
        }
      } catch (e) {
        console.error('Error fetching next emp id:', e);
      }
    }

    // Load users from REST API
    async function loadUsers(highlightUser = null) {
      try {
        const res = await fetch('/api/ad/users?_t=' + Date.now());
        const data = await res.json();
        
        let users = [];
        if (data.user_list && Array.isArray(data.user_list)) {
          users = data.user_list;
        } else if (data.users) {
          users = Object.values(data.users);
          users.sort((a, b) => (b.updated_at || 0) - (a.updated_at || 0));
        }

        allUsers = users;
        if (highlightUser) {
          lastModifiedUsername = highlightUser.toLowerCase();
          lastModifiedTime = Date.now();
        }

        updateStats();
        filterTable();
        fetchNextEmpId();
      } catch (err) {
        console.error('Error fetching users:', err);
      }
    }

    function updateStats() {
      const total = allUsers.length;
      const locked = allUsers.filter(u => u.is_locked).length;
      const active = allUsers.filter(u => u.is_active && !u.is_locked).length;
      const disabled = allUsers.filter(u => !u.is_active).length;

      document.getElementById('stat-total').innerText = total;
      document.getElementById('stat-locked').innerText = locked;
      document.getElementById('stat-active').innerText = active;
      document.getElementById('stat-disabled').innerText = disabled;

      document.getElementById('count-all').innerText = total;
      document.getElementById('count-locked').innerText = locked;
      document.getElementById('count-active').innerText = active;
      document.getElementById('count-disabled').innerText = disabled;
    }

    function setFilter(filterType) {
      activeFilter = filterType;
      ['all', 'locked', 'active', 'disabled'].forEach(f => {
        const chip = document.getElementById('chip-' + f);
        if (chip) chip.classList.toggle('active', f === filterType);
      });
      filterTable();
    }

    function filterTable() {
      const q = document.getElementById('searchInput').value.toLowerCase().trim();
      let filtered = allUsers;

      if (activeFilter === 'locked') {
        filtered = filtered.filter(u => u.is_locked);
      } else if (activeFilter === 'active') {
        filtered = filtered.filter(u => u.is_active && !u.is_locked);
      } else if (activeFilter === 'disabled') {
        filtered = filtered.filter(u => !u.is_active);
      }

      if (q) {
        filtered = filtered.filter(u => 
          (u.sAMAccountName && u.sAMAccountName.toLowerCase().includes(q)) ||
          (u.employeeID && u.employeeID.toLowerCase().includes(q)) ||
          (u.displayName && u.displayName.toLowerCase().includes(q)) ||
          (u.mail && u.mail.toLowerCase().includes(q)) ||
          (u.department && u.department.toLowerCase().includes(q))
        );
      }

      renderTable(filtered);
    }

    function escapeJs(str) {
      if (!str) return '';
      return String(str).split(String.fromCharCode(92)).join(String.fromCharCode(92, 92)).split(String.fromCharCode(39)).join(String.fromCharCode(92, 39)).split(String.fromCharCode(34)).join('&quot;');
    }

    function renderTable(users) {
      const tbody = document.getElementById('userTableBody');
      if (users.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" style="text-align:center; padding: 28px; color: var(--text-muted);">No user accounts match current filter.</td></tr>';
        return;
      }

      const isRecent = (Date.now() - lastModifiedTime < 5000);

      tbody.innerHTML = users.map(u => {
        let statusBadge = '<span class="badge badge-active">&#9989; Active</span>';
        if (!u.is_active) {
          statusBadge = '<span class="badge badge-disabled">&#128683; Disabled</span>';
        } else if (u.is_locked) {
          statusBadge = '<span class="badge badge-locked">&#128274; Locked</span>';
        }

        const uname = u.sAMAccountName || '';
        const empId = u.employeeID || '-';
        const isHighlight = isRecent && lastModifiedUsername && (
          uname.toLowerCase() === lastModifiedUsername || 
          empId.toLowerCase() === lastModifiedUsername
        );
        const rowClass = isHighlight ? 'class="row-highlight"' : '';
        const safeUname = escapeJs(uname);

        const lockBtn = u.is_locked 
          ? `<button type="button" class="btn btn-sm btn-unlock" onclick="unlockUser('${safeUname}')" title="Clear lockout counters">&#128275; Unlock</button>`
          : `<button type="button" class="btn btn-sm btn-lock" onclick="lockUser('${safeUname}')" title="Simulate failed logins and lockout">&#128274; Lock</button>`;

        const safeUserJson = JSON.stringify(u).replace(/"/g, '&quot;');

        return `
          <tr ${rowClass} id="user-row-${safeUname.toLowerCase()}">
            <td>
              <div class="user-col">
                <span class="user-name">${u.displayName || uname}</span>
                <span class="user-id">${uname}</span>
              </div>
            </td>
            <td>
              <span class="emp-id-badge" title="Active Directory employeeID attribute">&#129309; ${empId}</span>
            </td>
            <td>${u.mail || '-'}</td>
            <td><span class="dept-tag">${u.department || 'General'}</span></td>
            <td>${statusBadge}</td>
            <td><strong style="color: ${u.badPwdCount > 0 ? '#f87171' : '#94a3b8'};">${u.badPwdCount || 0}</strong></td>
            <td>
              <div class="last-action-col">
                <span class="action-text">${u.last_action || 'Initial Provisioning'}</span>
                <span class="action-time">${u.last_action_time || '-'}</span>
              </div>
            </td>
            <td>
              <div class="actions">
                ${lockBtn}
                <button type="button" class="btn btn-sm btn-reset" onclick="resetPassword('${safeUname}')" title="Reset temporary domain password">&#128273; Reset Pwd</button>
                <button type="button" class="btn btn-sm btn-edit" onclick="openEditModal(${safeUserJson})" title="Edit user properties">&#9998; Edit</button>
                <button type="button" class="btn btn-sm btn-delete" onclick="deleteUser('${safeUname}')" title="Delete account">&#128465;</button>
              </div>
            </td>
          </tr>
        `;
      }).join('');
    }

    // Auto-suggest username and email as user types full name
    function autoSuggestUsername() {
      const display = document.getElementById('qc-display').value.trim();
      const usernameInput = document.getElementById('qc-username');
      const mailInput = document.getElementById('qc-mail');
      if (!display) return;

      const clean = display.toLowerCase().replace(/[^a-z0-9 ]/g, '').trim();
      const parts = clean.split(/\\s+/);
      let suggestedUname = '';
      if (parts.length >= 2) {
        suggestedUname = parts[0] + '.' + parts[1];
      } else if (parts.length === 1 && parts[0]) {
        suggestedUname = parts[0];
      }
      if (suggestedUname) {
        usernameInput.value = suggestedUname;
        if (!mailInput.dataset.manualEdited) {
          mailInput.value = suggestedUname + '@bank.corp';
        }
      }
    }

    function autoSuggestEmail() {
      const uname = document.getElementById('qc-username').value.trim().toLowerCase();
      const mailInput = document.getElementById('qc-mail');
      if (!mailInput.dataset.manualEdited && uname) {
        mailInput.value = uname + '@bank.corp';
      }
    }

    // 1-Click Random Test User Generator
    async function quickFillRandomTestUser() {
      const firstNames = ['Aarav', 'Priya', 'Kavita', 'Sanjay', 'Deepak', 'Ananya', 'Rohan', 'Sneha', 'Vikram', 'Meera', 'Ramesh', 'Pooja'];
      const lastNames = ['Sharma', 'Verma', 'Patel', 'Reddy', 'Desai', 'Iyer', 'Gupta', 'Singh', 'Nair', 'Kulkarni', 'Joshi', 'Chavan'];
      const depts = ['Branch Banking', 'CSD', 'Inspection', 'Retail Assets', 'Corporate Banking', 'Engineering'];
      
      const fname = firstNames[Math.floor(Math.random() * firstNames.length)];
      const lname = lastNames[Math.floor(Math.random() * lastNames.length)];
      
      const uname = `${fname.toLowerCase()}.${lname.toLowerCase()}`;
      const fullName = `${fname} ${lname}`;
      const dept = depts[Math.floor(Math.random() * depts.length)];

      document.getElementById('qc-display').value = fullName;
      document.getElementById('qc-username').value = uname;
      const mailInput = document.getElementById('qc-mail');
      mailInput.value = `${uname}@bank.corp`;
      mailInput.dataset.manualEdited = '';
      document.getElementById('qc-dept').value = dept;
      document.getElementById('qc-status').value = 'locked';

      await fetchNextEmpId();
      const empId = document.getElementById('qc-empid').value;
      showToast(`Generated: ${fullName} (${uname}) with Emp ID: <b>${empId}</b>`);
    }

    // Quick fill presets
    async function quickFillPreset(type) {
      await fetchNextEmpId();
      const empId = document.getElementById('qc-empid').value;
      const num = empId.replace(/[^0-9]/g, '') || Math.floor(100 + Math.random() * 900);
      const mailInput = document.getElementById('qc-mail');

      if (type === 'branch_locked') {
        const uname = 'staff_' + num;
        document.getElementById('qc-display').value = 'Branch Staff ' + num;
        document.getElementById('qc-username').value = uname;
        mailInput.value = uname + '@bank.corp';
        mailInput.dataset.manualEdited = '';
        document.getElementById('qc-dept').value = 'Branch Banking';
        document.getElementById('qc-status').value = 'locked';
        showToast(`Preset loaded: Locked Branch Staff (Emp ID: <b>${empId}</b>)`);
      } else if (type === 'csd_active') {
        const uname = 'csd_' + num;
        document.getElementById('qc-display').value = 'CSD Specialist ' + num;
        document.getElementById('qc-username').value = uname;
        mailInput.value = uname + '@bank.corp';
        mailInput.dataset.manualEdited = '';
        document.getElementById('qc-dept').value = 'CSD';
        document.getElementById('qc-status').value = 'active';
        showToast(`Preset loaded: Active CSD Specialist (Emp ID: <b>${empId}</b>)`);
      } else if (type === 'audit_active') {
        const uname = 'auditor_' + num;
        document.getElementById('qc-display').value = 'Auditor ' + num;
        document.getElementById('qc-username').value = uname;
        mailInput.value = uname + '@bank.corp';
        mailInput.dataset.manualEdited = '';
        document.getElementById('qc-dept').value = 'Inspection';
        document.getElementById('qc-status').value = 'active';
        showToast(`Preset loaded: Inspection Auditor (Emp ID: <b>${empId}</b>)`);
      } else if (type === 'ex_disabled') {
        const uname = 'former_' + num;
        document.getElementById('qc-display').value = 'Former Staff ' + num;
        document.getElementById('qc-username').value = uname;
        mailInput.value = uname + '@bank.corp';
        mailInput.dataset.manualEdited = '';
        document.getElementById('qc-dept').value = 'Branch Banking';
        document.getElementById('qc-status').value = 'disabled';
        showToast(`Preset loaded: Disabled Account (Emp ID: <b>${empId}</b>)`);
      }
    }

    // Easy submit new user
    async function quickSubmitUser() {
      const username = document.getElementById('qc-username').value.trim();
      const displayName = document.getElementById('qc-display').value.trim() || username.toUpperCase();
      const mail = document.getElementById('qc-mail').value.trim() || `${username.toLowerCase()}@bank.corp`;
      const employeeId = document.getElementById('qc-empid').value.trim();
      const dept = document.getElementById('qc-dept').value;
      const status = document.getElementById('qc-status').value;

      if (!username) {
        alert('Please enter a username or click "Random Test User"');
        document.getElementById('qc-username').focus();
        return;
      }

      const isActive = status !== 'disabled';
      const isLocked = status === 'locked';
      const badPwdCount = isLocked ? 5 : 0;

      try {
        const res = await fetch('/api/ad/create_user', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            username: username,
            displayName: displayName,
            mail: mail,
            email: mail,
            employeeID: employeeId,
            department: dept,
            is_active: isActive,
            is_locked: isLocked,
            badPwdCount: badPwdCount
          })
        });
        const data = await res.json();
        if (data.status === 'SUCCESS' || res.status === 201) {
          const createdEmpId = data.user ? data.user.employeeID : employeeId;
          const createdMail = data.user && data.user.mail ? data.user.mail : mail;
          showToast(`&#9989; Account created! Username: <b>${username}</b> | Email: <b>${createdMail}</b> | Emp ID: <b>${createdEmpId}</b>`);
          
          // Clear inputs & fetch fresh next ID
          document.getElementById('qc-username').value = '';
          document.getElementById('qc-display').value = '';
          document.getElementById('qc-mail').value = '';
          document.getElementById('qc-mail').dataset.manualEdited = '';
          document.getElementById('qc-empid').value = '';
          document.getElementById('searchInput').value = '';
          
          await loadUsers(username);
          
          const targetRow = document.getElementById('user-row-' + username.toLowerCase());
          if (targetRow) {
            targetRow.scrollIntoView({ behavior: 'smooth', block: 'center' });
          }
        } else {
          showToast('Failed to create user: ' + (data.message || data.error));
        }
      } catch (err) {
        showToast('Error creating user: ' + err);
      }
    }

    // Action handlers
    async function unlockUser(username) {
      try {
        const res = await fetch('/api/ad/unlock_account', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username: username })
        });
        const data = await res.json();
        showToast(data.message || `User '${username}' unlocked!`);
        await loadUsers(username);
      } catch (err) {
        showToast('Error unlocking user: ' + err);
      }
    }

    async function lockUser(username) {
      try {
        const res = await fetch('/api/ad/lock_account', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username: username })
        });
        const data = await res.json();
        showToast(data.message || `User '${username}' locked!`);
        await loadUsers(username);
      } catch (err) {
        showToast('Error locking user: ' + err);
      }
    }

    async function resetPassword(username) {
      try {
        const res = await fetch('/api/ad/reset_password', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username: username })
        });
        const data = await res.json();
        if (data.status === 'SUCCESS') {
          showToast(`Temp Password: <b>${data.temp_password}</b>`);
        } else {
          showToast(data.message || 'Password reset failed');
        }
        await loadUsers(username);
      } catch (err) {
        showToast('Error resetting password: ' + err);
      }
    }

    async function deleteUser(username) {
      if (!username) {
        showToast('Error: Username is required for deletion.');
        return;
      }
      if (!confirm(`Are you sure you want to delete user account '${username}' from simulated Active Directory?`)) return;
      
      const encodedUname = encodeURIComponent(username);
      const deleteUrl = '/api/ad/delete_user?username=' + encodedUname;
      
      try {
        let res;
        try {
          res = await fetch(deleteUrl, {
            method: 'POST',
            headers: { 
              'Content-Type': 'application/json',
              'Accept': 'application/json'
            },
            body: JSON.stringify({ username: username })
          });
        } catch (fetchErr) {
          console.warn('POST failed, attempting DELETE method fallback:', fetchErr);
          res = await fetch(deleteUrl, { 
            method: 'DELETE',
            headers: { 'Accept': 'application/json' }
          });
        }

        let data = {};
        try {
          data = await res.json();
        } catch (jsonErr) {
          data = { message: res.statusText || ('HTTP ' + res.status) };
        }

        if (res.ok && data.status !== 'FAILED') {
          showToast(`&#9989; ${data.message || `User '${username}' deleted successfully.`}`);
          await loadUsers();
        } else {
          showToast(`&#10060; ${data.message || data.error || 'Failed to delete user.'}`);
        }
      } catch (err) {
        console.error('Delete user error:', err);
        // Fallback GET attempt in case strict firewall or proxy blocked POST/DELETE
        try {
          const getRes = await fetch(deleteUrl, { method: 'GET', headers: { 'Accept': 'application/json' } });
          const getData = await getRes.json();
          if (getRes.ok && getData.status !== 'FAILED') {
            showToast(`&#9989; ${getData.message || `User '${username}' deleted successfully.`}`);
            await loadUsers();
            return;
          }
        } catch (e2) {}
        
        showToast('&#10060; Error deleting user: ' + (err.message || err));
      }
    }

    function deleteUserFromModal() {
      const username = document.getElementById('edit-original-id').value;
      if (!username) {
        showToast('No user selected');
        return;
      }
      closeEditModal();
      deleteUser(username);
    }

    // Edit User Modal
    function openEditModal(user) {
      document.getElementById('edit-original-id').value = user.sAMAccountName;
      document.getElementById('edit-username').value = user.sAMAccountName;
      document.getElementById('edit-empid').value = user.employeeID || '';
      document.getElementById('edit-display').value = user.displayName || '';
      document.getElementById('edit-mail').value = user.mail || '';
      document.getElementById('edit-dept').value = user.department || '';
      document.getElementById('edit-badpwd').value = user.badPwdCount || 0;
      document.getElementById('edit-active').checked = user.is_active !== false;
      document.getElementById('edit-locked').checked = !!user.is_locked;
      document.getElementById('editModal').style.display = 'flex';
    }

    function closeEditModal() {
      document.getElementById('editModal').style.display = 'none';
    }

    async function submitEditUser() {
      const originalId = document.getElementById('edit-original-id').value;
      const employeeId = document.getElementById('edit-empid').value.trim();
      const displayName = document.getElementById('edit-display').value.trim();
      const mail = document.getElementById('edit-mail').value.trim();
      const dept = document.getElementById('edit-dept').value.trim();
      const badPwd = parseInt(document.getElementById('edit-badpwd').value) || 0;
      const isActive = document.getElementById('edit-active').checked;
      const isLocked = document.getElementById('edit-locked').checked;

      try {
        const res = await fetch('/api/ad/update_user', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            username: originalId,
            employeeID: employeeId,
            displayName: displayName,
            mail: mail,
            department: dept,
            badPwdCount: badPwd,
            is_active: isActive,
            is_locked: isLocked
          })
        });
        const data = await res.json();
        showToast(data.message || `User '${originalId}' updated!`);
        closeEditModal();
        await loadUsers(originalId);
      } catch (err) {
        showToast('Error updating user: ' + err);
      }
    }

    async function resetTestData() {
      if (!confirm('Re-seed all test directory users back to defaults?')) return;
      try {
        await fetch('/api/ad/reset_test_data', { method: 'POST' });
        showToast('Default test accounts successfully re-seeded!');
        await loadUsers();
      } catch (err) {
        showToast('Error resetting test data');
      }
    }

    // Live Sync Toggle & Manual Refresh
    function toggleAutoSync() {
      autoSyncActive = !autoSyncActive;
      const badge = document.getElementById('liveSyncBadge');
      const text = document.getElementById('liveSyncText');
      if (autoSyncActive) {
        badge.classList.remove('paused');
        text.innerText = 'Live Sync: ON (2s)';
        startAutoSync();
        showToast('Real-time background sync resumed');
      } else {
        badge.classList.add('paused');
        text.innerText = 'Live Sync: PAUSED';
        stopAutoSync();
        showToast('Real-time sync paused');
      }
    }

    function startAutoSync() {
      stopAutoSync();
      autoSyncTimer = setInterval(() => {
        if (autoSyncActive) {
          loadUsers();
        }
      }, 2500);
    }

    function stopAutoSync() {
      if (autoSyncTimer) {
        clearInterval(autoSyncTimer);
        autoSyncTimer = null;
      }
    }

    async function manualRefresh() {
      const icon = document.getElementById('refreshIcon');
      icon.style.display = 'inline-block';
      icon.style.transform = 'rotate(360deg)';
      icon.style.transition = 'transform 0.5s';
      await loadUsers();
      setTimeout(() => {
        icon.style.transform = 'none';
        icon.style.transition = 'none';
      }, 500);
      showToast('Directory synchronized with database');
    }

    function showToast(msg) {
      const toast = document.getElementById('toast');
      document.getElementById('toast-msg').innerHTML = msg;
      toast.style.display = 'flex';
      setTimeout(() => { toast.style.display = 'none'; }, 4000);
    }

    document.getElementById('qc-username').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') quickSubmitUser();
    });
    document.getElementById('qc-display').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') quickSubmitUser();
    });
    document.getElementById('qc-mail').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') quickSubmitUser();
    });

    // Start live sync and initial load
    loadUsers();
    startAutoSync();
  </script>
</body>
</html>
"""

@app.route("/", methods=["GET"])
@app.route("/portal", methods=["GET"])
def index():
    if "text/html" in request.headers.get("Accept", "") and request.args.get("json") != "1":
        return render_template_string(PORTAL_HTML)
    
    return jsonify({
        "service": "Active Directory REST API Simulator",
        "version": "2.1",
        "status": "RUNNING",
        "portal_url": "http://127.0.0.1:5000/",
        "endpoints": {
            "next_emp_id": "/api/ad/next_emp_id",
            "is_user_exists": "/api/ad/is_user_exists?username=<username_or_empid>",
            "is_account_disabled": "/api/ad/is_account_disabled?username=<username_or_empid>",
            "is_account_locked": "/api/ad/is_account_locked?username=<username_or_empid>",
            "unlock_account": "/api/ad/unlock_account (POST or GET with ?username=<username_or_empid>)",
            "lock_account": "/api/ad/lock_account (POST or GET with ?username=<username_or_empid>)",
            "reset_password": "/api/ad/reset_password (POST or GET with ?username=<username_or_empid>&temp_password=<optional>)",
            "get_user": "/api/ad/user/<username_or_empid>",
            "create_user": "/api/ad/create_user (POST with username, employeeID, displayName, etc.)",
            "update_user": "/api/ad/update_user (POST)",
            "delete_user": "/api/ad/delete_user (POST or DELETE)",
            "list_users": "/api/ad/users",
            "reset_test_data": "/api/ad/reset_test_data (POST or GET)"
        }
    })

@app.route("/api/ad/next_emp_id", methods=["GET"])
def next_emp_id():
    """Generates the next available unique Employee ID (e.g. EP_105)"""
    return jsonify({
        "status": "SUCCESS",
        "next_employee_id": ad.generate_next_employee_id()
    })

@app.route("/api/ad/is_user_exists", methods=["GET", "POST"])
def is_user_exists():
    """Replaces AD_IsUserExists step in Process Studio (supports username OR employeeID)"""
    data = request.get_json(silent=True) or {}
    username = request.args.get("username") or data.get("username") or ""
    exists, user = ad.check_user_exists(username)
    return jsonify({
        "username": username,
        "exists": exists,
        "result": exists,
        "user_exists": exists,
        "sAMAccountName": user.get("sAMAccountName") if user else None,
        "employeeID": user.get("employeeID") if user else None,
        "displayName": user.get("displayName") if user else None,
        "message": f"User '{username}' found in Active Directory" if exists else f"User '{username}' not found in Active Directory"
    })

@app.route("/api/ad/is_account_disabled", methods=["GET", "POST"])
def is_account_disabled():
    """Replaces AD_IsAccountDisabled step in Process Studio (supports username OR employeeID)"""
    data = request.get_json(silent=True) or {}
    username = request.args.get("username") or data.get("username") or ""
    exists, user = ad.check_user_exists(username)
    if not exists:
        return jsonify({
            "username": username,
            "exists": False,
            "is_disabled": True,
            "is_active": False,
            "result": True,
            "message": "User not found"
        }), 404

    is_active, msg = ad.is_user_active(username)
    is_disabled = not is_active
    return jsonify({
        "username": username,
        "sAMAccountName": user.get("sAMAccountName"),
        "employeeID": user.get("employeeID"),
        "exists": True,
        "is_active": is_active,
        "is_disabled": is_disabled,
        "result": is_disabled,
        "message": f"Account '{username}' is {msg}"
    })

@app.route("/api/ad/is_account_locked", methods=["GET", "POST"])
def is_account_locked():
    """Replaces AD_IsAccountLocked step in Process Studio (supports username OR employeeID)"""
    data = request.get_json(silent=True) or {}
    username = request.args.get("username") or data.get("username") or ""
    exists, user = ad.check_user_exists(username)
    if not exists:
        return jsonify({
            "username": username,
            "exists": False,
            "is_locked": False,
            "result": False,
            "message": "User not found"
        }), 404

    is_locked, msg = ad.is_user_locked(username)
    return jsonify({
        "username": username,
        "sAMAccountName": user.get("sAMAccountName"),
        "employeeID": user.get("employeeID"),
        "exists": True,
        "is_locked": is_locked,
        "result": is_locked,
        "badPwdCount": user.get("badPwdCount", 0),
        "message": f"Account '{username}' is {'Locked' if is_locked else 'Not Locked'}"
    })

@app.route("/api/ad/unlock_account", methods=["GET", "POST"])
def unlock_account():
    """Replaces AD_UnlockAccount step in Process Studio (supports username OR employeeID)"""
    data = request.get_json(silent=True) or {}
    username = request.args.get("username") or data.get("username") or ""
    success, msg = ad.unlock_user(username)
    if success:
        key, user = ad.find_user(username)
        return jsonify({
            "status": "SUCCESS",
            "result": "SUCCESS",
            "success": True,
            "username": username,
            "sAMAccountName": user.get("sAMAccountName") if user else username,
            "employeeID": user.get("employeeID") if user else None,
            "message": msg
        })
    else:
        return jsonify({
            "status": "FAILED",
            "result": "FAILED",
            "success": False,
            "username": username,
            "message": msg
        }), 400

@app.route("/api/ad/lock_account", methods=["GET", "POST"])
def lock_account():
    """Locks a user account for testing workflow automation (supports username OR employeeID)"""
    data = request.get_json(silent=True) or {}
    username = request.args.get("username") or data.get("username") or ""
    success, msg = ad.lock_user(username)
    if success:
        key, user = ad.find_user(username)
        return jsonify({
            "status": "SUCCESS",
            "result": "SUCCESS",
            "success": True,
            "username": username,
            "sAMAccountName": user.get("sAMAccountName") if user else username,
            "employeeID": user.get("employeeID") if user else None,
            "message": msg
        })
    else:
        return jsonify({
            "status": "FAILED",
            "result": "FAILED",
            "success": False,
            "username": username,
            "message": f"User '{username}' not found in Active Directory."
        }), 404

@app.route("/api/ad/reset_password", methods=["GET", "POST"])
def reset_password():
    """Replaces AD_ResetAccountPassword step in Process Studio (supports username OR employeeID)"""
    data = request.get_json(silent=True) or {}
    username = request.args.get("username") or data.get("username") or ""
    custom_password = request.args.get("temp_password") or data.get("temp_password") or None
    
    exists, user = ad.check_user_exists(username)
    if not exists:
        return jsonify({
            "status": "FAILED",
            "result": "FAILED",
            "success": False,
            "username": username,
            "message": f"User '{username}' not found in Active Directory."
        }), 404

    success, temp_password, msg = ad.reset_password(username, temp_password=custom_password)
    if success:
        return jsonify({
            "status": "SUCCESS",
            "result": "SUCCESS",
            "success": True,
            "username": username,
            "sAMAccountName": user.get("sAMAccountName"),
            "employeeID": user.get("employeeID"),
            "temp_password": temp_password,
            "pwdLastSet": 0,
            "must_change_at_next_logon": True,
            "message": f"Password for user '{user.get('sAMAccountName', username)}' has been reset successfully. Temporary password: {temp_password}"
        })
    else:
        return jsonify({
            "status": "FAILED",
            "result": "FAILED",
            "success": False,
            "username": username,
            "message": msg
        }), 400

@app.route("/api/ad/user/<path:username>", methods=["GET"])
def get_user(username):
    import urllib.parse
    clean_username = urllib.parse.unquote(username).strip()
    exists, user = ad.check_user_exists(clean_username)
    if not exists:
        return jsonify({"exists": False, "username": clean_username, "message": "User not found"}), 404
    return jsonify({
        "exists": True,
        "user": user
    })

@app.route("/api/ad/create_user", methods=["POST"])
def create_user():
    data = request.get_json(force=True) or {}
    username = data.get("username", "").strip()
    if not username:
        return jsonify({"status": "FAILED", "error": "Missing 'username'"}), 400
    
    employee_id = data.get("employeeID") or data.get("employee_id") or ""
    display_name = data.get("displayName", "").strip() or username.upper()
    mail = (data.get("mail") or data.get("email") or "").strip() or f"{username.lower()}@bank.corp"
    is_active = data.get("is_active", True)
    is_locked = data.get("is_locked", False)
    bad_pwd_count = data.get("badPwdCount", 5 if is_locked else 0)
    dept = data.get("department", "Branch Banking").strip() or "Branch Banking"
    
    # Auto-generate employeeID if not supplied
    if not employee_id:
        employee_id = ad.generate_next_employee_id()
    else:
        employee_id = str(employee_id).strip().upper()

    # Check if this user already exists by username OR employeeID to prevent duplicates
    existing_key = ad.find_user_key(username) or ad.find_user_key(employee_id)
    if existing_key and existing_key in ad.users:
        # Update the existing record instead of creating a second duplicate!
        ad.update_user(
            identifier=existing_key,
            display_name=display_name,
            mail=mail,
            employee_id=employee_id,
            is_active=is_active,
            is_locked=is_locked,
            bad_pwd_count=bad_pwd_count,
            dept=dept,
            last_action="Updated via AD Portal"
        )
        return jsonify({
            "status": "SUCCESS",
            "message": f"User '{ad.users[existing_key].get('sAMAccountName')}' (Emp ID: {employee_id}) updated successfully in Active Directory (Unified single account).",
            "user": ad.users[existing_key]
        }), 200

    # Otherwise create new unified account
    user_record = ad.add_user(
        username=username,
        display_name=display_name,
        mail=mail,
        employee_id=employee_id,
        is_active=is_active,
        is_locked=is_locked,
        bad_pwd_count=bad_pwd_count,
        dept=dept,
        last_action="Created via AD Portal"
    )
    ad.save()
    return jsonify({
        "status": "SUCCESS",
        "message": f"User '{username}' (Emp ID: {employee_id}) created successfully in Active Directory.",
        "user": user_record
    }), 201

@app.route("/api/ad/update_user", methods=["POST"])
def update_user():
    data = request.get_json(force=True) or {}
    username = data.get("username", "").strip()
    if not username:
        return jsonify({"status": "FAILED", "error": "Missing 'username'"}), 400
    
    employee_id = data.get("employeeID") or data.get("employee_id")
    success, msg = ad.update_user(
        identifier=username,
        display_name=data.get("displayName"),
        mail=data.get("mail"),
        employee_id=employee_id,
        dept=data.get("department"),
        is_active=data.get("is_active"),
        is_locked=data.get("is_locked"),
        bad_pwd_count=data.get("badPwdCount"),
        last_action=data.get("last_action", "Edited in AD Portal")
    )
    if success:
        key, user = ad.find_user(username)
        return jsonify({
            "status": "SUCCESS",
            "message": msg,
            "user": user
        })
    else:
        return jsonify({"status": "FAILED", "message": msg}), 404

@app.route("/api/ad/delete_user", methods=["GET", "POST", "DELETE", "OPTIONS"])
def delete_user():
    if request.method == "OPTIONS":
        return "", 200
    try:
        data = request.get_json(silent=True) or {}
        username = (
            request.args.get("username")
            or data.get("username")
            or request.form.get("username")
            or request.args.get("identifier")
            or data.get("identifier")
            or request.args.get("employeeID")
            or data.get("employeeID")
            or request.args.get("employee_id")
            or data.get("employee_id")
            or ""
        )
        if not username and request.data:
            try:
                raw_text = request.data.decode("utf-8").strip()
                if raw_text and not raw_text.startswith("{"):
                    username = raw_text
            except Exception:
                pass

        username = str(username).strip()
        if not username:
            return jsonify({
                "status": "FAILED",
                "result": "FAILED",
                "success": False,
                "error": "Missing 'username'",
                "message": "Missing 'username' parameter in query or request body"
            }), 400

        success, msg = ad.delete_user(username)
        if success:
            return jsonify({
                "status": "SUCCESS",
                "result": "SUCCESS",
                "success": True,
                "message": msg,
                "username": username
            }), 200
        else:
            return jsonify({
                "status": "FAILED",
                "result": "FAILED",
                "success": False,
                "message": msg,
                "username": username
            }), 404
    except Exception as e:
        return jsonify({
            "status": "FAILED",
            "result": "FAILED",
            "success": False,
            "error": str(e),
            "message": f"Server error deleting user: {str(e)}"
        }), 500

@app.route("/api/ad/users", methods=["GET"])
def list_users():
    # Return user list sorted by most recently updated/created first
    with ad.lock:
        user_list = list(ad.users.values())
        users_dict = dict(ad.users)
    user_list.sort(key=lambda u: u.get("updated_at", 0), reverse=True)
    return jsonify({
        "count": len(user_list),
        "users": users_dict,
        "user_list": user_list,
        "timestamp": int(time.time())
    })

@app.route("/api/ad/reset_test_data", methods=["GET", "POST"])
def reset_test_data():
    ad.seed_default_users()
    ad.save()
    offb.reset()  # clears offboarding audit, idempotency store and faults
    return jsonify({
        "status": "SUCCESS",
        "message": "All default test users re-seeded successfully."
    })

from ad_offboarding_routes import register_offboarding_routes, inject_offboarding_portal  # noqa: E402
register_offboarding_routes(app, ad, offb)
PORTAL_HTML = inject_offboarding_portal(PORTAL_HTML)

if __name__ == "__main__":
    print("=" * 60)
    print("  Active Directory Portal & REST API Server (v2.1 Unified ID)")
    print("  Portal URL:  http://127.0.0.1:5000/ or http://localhost:5000/")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
