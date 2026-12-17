"use strict";
// M365 + Purview simulator portal. Reads state from /_ui/* (HttpOnly cookie session); no tokens in browser storage.

const $ = (s) => document.querySelector(s);
let state = null;
const VIEWS = ["overview", "people", "mailboxes", "collab", "calendar", "licenses", "holds", "operations", "audit", "scenario"];
const FAULT_OPS = ["preserve", "transfer", "remove_delegation", "reclaim_license", "get_holds", "cancel_meetings"];
const FAULT_MODES = ["HTTP_503", "HTTP_429", "PERMISSION_DENIED", "SUCCESS_NO_MUTATION", "DELAY", "TIMEOUT_AFTER_MUTATION",
  "HOLD_STATUS_UNKNOWN", "HOLD_STATUS_STALE"];
let deleteBlockedHtml = "";      // last rendered deletion-guard audit rows (holds view)
const RAHUL = "EMP-10482", MANAGER = "EMP-20001";
let view = "overview";
let auditFilter = "";
let auditEvents = null;          // last /_ui/audit result (audit view)
let activityHtml = "";           // last rendered "SupportFlo activity for Rahul" table (overview)
const successorPick = {};        // resource_id -> chosen successor (survives refresh)

// ---- hash routing: #overview, #licenses, #audit/<filter> ... (survives the login screen) ----
function readHash() {
  const raw = decodeURIComponent((location.hash || "").replace(/^#\/?/, ""));
  const [v, ...rest] = raw.split("/");
  view = VIEWS.includes(v) ? v : "overview";
  auditFilter = view === "audit" ? rest.join("/") : auditFilter;
}
function writeHash(replace) {
  const h = `#${view}${view === "audit" && auditFilter ? `/${encodeURIComponent(auditFilter)}` : ""}`;
  if (location.hash === h) return;
  if (replace) history.replaceState(null, "", h); else location.hash = h;
}

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pill = (text, kind) => `<span class="pill ${kind || ""}">${esc(text)}</span>`;
const stateKind = (s) => ({ VERIFIED: "ok", COMPLETED: "ok", ASSIGNED: "info", ACTIVE: "ok", PRESERVING: "warn", RUNNING: "warn",
  ACCEPTED: "warn", NONE: "", REMOVED: "", FAILED: "bad", POLICY_BLOCKED: "bad", true: "bad", RECLAIMED: "ok",
  RETAINED_LEGAL_HOLD: "warn", ALREADY_IN_DESIRED_STATE: "info", CONFLICT: "bad", PERMISSION_DENIED: "bad",
  RETRYABLE_ERROR: "bad", OK: "ok", CANCELLED: "", PREVIEW: "info", LIVE: "ok", STALE: "warn", UNKNOWN: "bad",
  UNKNOWN_OUTCOME: "bad", CROSS_TENANT_FORBIDDEN: "bad", BUSINESS: "info", PERSONAL: "bad" }[s] || "");
const isCollab = (x) => x.kind !== "MAILBOX" && x.kind !== "CALENDAR_EVENT";
const fmt = (iso) => (iso ? new Date(iso).toLocaleString() : "—");
const who = (id) => { const w = state.workers.find((x) => x.worker_id === id); return w ? `${esc(w.display_name)} <span class="muted mono">${esc(id)}</span>` : `<span class="mono">${esc(id)}</span>`; };
const isDecoy = (wid) => wid === "EMP-10483";

async function api(path, opts = {}) {
  const res = await fetch(path, { credentials: "same-origin", ...opts,
    headers: { "Content-Type": "application/json", "X-Requested-With": "m365sim-ui", ...(opts.headers || {}) } });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(body.message || res.statusText), { status: res.status });
  return body;
}
let toastTimer = null;
function toast(msg, kind, ms) {
  const t = $("#toast"); t.textContent = msg; t.className = `toast ${kind || ""}`;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), ms || 2600);
}

async function load() {
  try { state = await api("/_ui/state"); }
  catch (e) { if (e.status === 401) return showLogin(); throw e; }
  $("#login").classList.add("hidden"); $("#app").classList.remove("hidden");
  $("#user").textContent = state.user;
  $("#clock").textContent = `Scenario clock: ${fmt(state.clock.now)}${state.clock.offset_seconds ? ` (+${Math.round(state.clock.offset_seconds / 60)} min)` : ""}`;
  render();
}
// Background refresh that does not clobber what the presenter is typing or choosing.
async function refresh() {
  const a = document.activeElement;
  if (a && $("#main").contains(a) && a.matches("input, select, textarea")) {
    if (view === "audit") loadAudit();
    return;
  }
  await load();
}
function showLogin() { $("#app").classList.add("hidden"); $("#login").classList.remove("hidden"); }

const views = {
  overview() {
    const r = state.resources, holds = state.holds.filter((h) => h.active);
    const preserved = r.filter((x) => x.preservation_state === "VERIFIED").length;
    const lic = state.licenses.filter((l) => l.state === "ASSIGNED");
    const rahul = state.resources.filter((x) => x.worker_id === "EMP-10482");
    return `<h1>Overview</h1><div class="sub">Scenario <b>${esc(state.scenario_id)}</b> · seed ${esc(state.seed_version)}</div>
    <div class="grid kpis">
      ${kpi("People", state.workers.length)}${kpi("Mailboxes", r.filter((x) => x.kind === "MAILBOX").length)}
      ${kpi("OneDrive / Teams / Sites / Groups", r.filter(isCollab).length)}
      ${kpi("Meetings organised by Rahul (active)", r.filter((x) => x.kind === "CALENDAR_EVENT" && x.attributes.organizer === RAHUL && x.attributes.state !== "CANCELLED").length)}
      ${kpi("Active legal holds", holds.length)}${kpi("Preserved resources", preserved)}
      ${kpi("Licences assigned", lic.length)}${kpi("Licences retained (legal hold)", state.licenses.filter((l) => l.effective_status === "RETAINED_LEGAL_HOLD").length)}</div>
    <div class="card"><h2>Departing employee footprint: Rahul Mehta (EMP-10482)</h2>
      <table><tr><th>Resource</th><th>Kind</th><th>Owners</th><th>Preservation</th><th>Criticality</th></tr>
      ${rahul.map((x) => `<tr><td>${esc(x.name)}<div class="muted mono">${esc(x.resource_id)}</div></td><td>${esc(x.kind)}</td>
        <td>${x.owners.map(who).join("<br>")}</td><td>${pill(x.preservation_state, stateKind(x.preservation_state))}</td>
        <td>${pill(x.criticality, x.criticality === "HIGH" ? "bad" : "")}</td></tr>`).join("")}</table></div>
    <div class="card"><h2>SupportFlo activity for Rahul <span class="muted" style="font-weight:400">(every write on EMP-10482's
      resources and licences, oldest first)</span> <a class="small-link" href="#audit/${RAHUL}">open in audit log</a></h2>
      <div id="rahulActivity">${activityHtml || '<p class="muted">Loading…</p>'}</div></div>
    <div class="card"><h2>Recent operations</h2>${opsTable(state.operations.slice(0, 6))}</div>`;
  },
  people() {
    return `<h1>People</h1><div class="sub">Synthetic workers. Highlighted row is the same-name decoy that must never be touched.</div>
    <div class="card"><table><tr><th>Worker</th><th>UPN</th><th>Department</th><th>Status</th></tr>
    ${state.workers.map((w) => `<tr class="${isDecoy(w.worker_id) ? "decoy" : ""}"><td>${esc(w.display_name)} <span class="muted mono">${esc(w.worker_id)}</span></td>
      <td class="mono">${esc(w.upn)}</td><td>${esc(w.department)}</td><td>${pill(w.status, stateKind(w.status))}</td></tr>`).join("")}</table></div>`;
  },
  mailboxes() {
    const rows = state.resources.filter((x) => x.kind === "MAILBOX");
    return `<h1>Exchange mailboxes</h1><div class="sub">Delegation, forwarding and preservation state.</div>
    <div class="card"><table><tr><th>Mailbox</th><th>Owner</th><th>Size</th><th>Delegates</th><th>Forwarding</th><th>Preservation</th><th>Admin actions</th></tr>
    ${rows.map((m) => { const a = m.attributes; return `<tr class="${isDecoy(m.worker_id) ? "decoy" : ""}"><td>${esc(m.name)}<div class="muted mono">${esc(a.upn)}</div></td>
      <td>${who(m.worker_id)}</td><td>${(a.size_mb / 1024).toFixed(1)} GB</td>
      <td>${(a.delegates || []).map((d) => `${who(d.worker_id)} ${pill(d.permission)}`).join("<br>") || '<span class="muted">none</span>'}</td>
      <td>${a.forwarding_address ? pill(a.forwarding_address, "bad") : '<span class="muted">none</span>'}</td>
      <td>${pill(m.preservation_state, stateKind(m.preservation_state))}</td>
      <td class="actions">${actBtn("preserve", m)}${actBtn("deleg", m)}</td></tr>`; }).join("")}</table></div>
    ${actionsNote()}`;
  },
  collab() {
    const rows = state.resources.filter(isCollab);
    const drives = rows.filter((x) => x.kind === "ONEDRIVE" && (x.attributes.documents || []).length);
    return `<h1>OneDrive &amp; Teams</h1><div class="sub">Ownership (Teams, sites, Microsoft 365 groups) and business-file access for handover.
      OneDrive is shared with the successor; the departing owner is kept for retention.</div>
    <div class="card"><table><tr><th>Resource</th><th>Kind</th><th>Owners</th><th>Shared with</th><th>Preservation</th><th>Admin actions</th></tr>
    ${rows.map((r) => `<tr><td>${esc(r.name)}<div class="muted mono">${esc(r.resource_id)}</div></td><td>${esc(r.kind)}</td>
      <td>${r.owners.map(who).join("<br>")}${r.owners.length === 1 ? ` ${pill("sole owner", "warn")}` : ""}</td>
      <td>${(r.attributes.shared_with || []).map(who).join("<br>") || '<span class="muted">—</span>'}</td>
      <td>${r.kind === "ONEDRIVE" ? pill(r.preservation_state, stateKind(r.preservation_state)) : '<span class="muted">n/a</span>'}</td>
      <td class="actions">${r.kind === "ONEDRIVE" ? actBtn("preserve", r) : ""}${transferCtl(r)}</td></tr>`).join("")}</table></div>
    ${drives.map(docsCard).join("")}
    ${actionsNote()}`;
  },
  calendar() {
    const mtgs = state.resources.filter((x) => x.kind === "CALENDAR_EVENT");
    const organisers = [...new Set(mtgs.map((m) => m.attributes.organizer))];
    return `<h1>Calendar</h1><div class="sub">Recurring meetings organised by the departing user (Exchange <span class="mono">Remove-CalendarEvents -CancelOrganizedMeetings</span>, with a preview-only mode).</div>
    <div class="card"><table><tr><th>Meeting</th><th>Organiser</th><th>Recurrence</th><th>Attendees</th><th>State</th><th>Attendees notified</th></tr>
    ${mtgs.map((m) => { const a = m.attributes; return `<tr><td>${esc(a.subject || m.name)}<div class="muted mono">${esc(m.resource_id)}</div></td>
      <td>${who(a.organizer)}</td><td>${esc(a.recurrence)}<div class="muted small">since ${esc(a.series_start || "—")}</div></td>
      <td>${(a.attendees || []).map(who).join("<br>")}</td><td>${pill(a.state, stateKind(a.state))}${a.cancelled_at ? `<div class="muted small">${fmt(a.cancelled_at)}</div>` : ""}</td>
      <td>${a.attendees_notified ? pill("notified", "ok") : '<span class="muted">no</span>'}</td></tr>`; }).join("") || '<tr><td colspan="6" class="muted">No meetings</td></tr>'}</table>
    <div class="row" style="margin-top:12px">${organisers.map((o) => `<button class="btn sm" data-act="cancelPreview" data-id="${esc(o)}">Preview cancel (${esc(wname(o))})</button>
      <button class="btn sm danger" data-act="cancelExec" data-id="${esc(o)}">Cancel meetings (${esc(wname(o))})</button>`).join("")}</div></div>
    <div class="card"><h2>Real-product limits</h2><ul class="small">
      <li>Exchange Online cannot change a meeting's organiser. The meetings are cancelled and attendees notified; the successor creates a new series.</li>
      <li>Cancellation is not blocked by the legal hold and does not purge held content: cancelled items stay in the mailbox's Recoverable Items.</li></ul></div>
    ${actionsNote()}`;
  },
  licenses() {
    return `<h1>Licences</h1><div class="sub">Reclaim is blocked while a legal hold is active (licence retained).</div>
    <div class="card"><table><tr><th>Assignment</th><th>User</th><th>SKU</th><th>Cost / month</th><th>Effective status</th><th>Last reclaim attempt</th><th>Admin actions</th></tr>
    ${state.licenses.map((l) => { const a = l.last_reclaim_attempt; return `<tr class="${isDecoy(l.worker_id) ? "decoy" : ""}"><td class="mono">${esc(l.assignment_id)}</td><td>${who(l.worker_id)}</td>
      <td>${esc(l.sku)}</td><td>$${l.monthly_cost_usd}</td>
      <td>${pill(l.effective_label || l.state, stateKind(l.effective_status || l.state))}
        ${(l.active_hold_ids || []).length && l.state !== "REMOVED" ? `<div class="muted small">under ${l.active_hold_ids.map((h) => `<span class="mono">${esc(h)}</span>`).join(", ")}</div>` : ""}
        <div class="muted small">assignment state: <span class="mono">${esc(l.state)}</span></div></td>
      <td>${a ? `${pill(a.outcome, stateKind(a.outcome))}${a.reason ? ` <span class="mono small">${esc(a.reason)}</span>` : ""}
        <div class="muted small">${fmt(a.at)} · ${esc(a.actor)}${a.case_id ? ` · <a href="#audit/${encodeURIComponent(a.case_id)}" class="mono">${esc(a.case_id)}</a>` : ""}</div>`
        : '<span class="muted">none</span>'}</td>
      <td class="actions">${l.state === "REMOVED" ? '<span class="muted">—</span>' : `<button class="btn sm" data-act="reclaim" data-id="${esc(l.assignment_id)}">Reclaim</button>`}</td></tr>`; }).join("")}</table></div>
    ${actionsNote()}`;
  },
  holds() {
    const hs = state.hold_status || {};
    const rahulRes = state.resources.filter((x) => x.worker_id === RAHUL && ["MAILBOX", "ONEDRIVE", "SHAREPOINT_SITE"].includes(x.kind));
    const rahulIds = new Set(state.resources.filter((x) => x.worker_id === RAHUL).map((x) => x.resource_id));
    return `<h1>Purview legal holds</h1><div class="sub">Holds override deletion and licence removal.</div>
    <div class="card"><table><tr><th>Hold</th><th>Custodian</th><th>Scope</th><th>Legal ref</th><th>Status</th><th>Hold-status freshness</th></tr>
    ${state.holds.map((h) => `<tr><td>${esc(h.case_name)}<div class="muted mono">${esc(h.hold_id)}</div></td><td>${who(h.worker_id)}</td>
      <td>${h.scope.map((s) => pill(s)).join(" ")}</td><td class="mono">${esc(h.legal_ref)}</td>
      <td>${h.active ? pill("ACTIVE", "bad") : pill("RELEASED")}</td><td>${pill(hs[h.worker_id] || "LIVE", stateKind(hs[h.worker_id] || "LIVE"))}</td></tr>`).join("")}</table>
      ${Object.values(hs).some((v) => v !== "LIVE") ? '<p class="small err">Hold status is UNKNOWN or STALE for some custodians: destructive actions (licence reclaim, deletion) WAIT (design §10.2).</p>' : ""}</div>
    <div class="card"><h2>Retention policies covering Rahul's resources</h2>
      <table><tr><th>Policy</th><th>Scope</th><th>Retain</th><th>Applies to (EMP-10482)</th></tr>
      ${(state.retention_policies || []).map((p) => { const mine = p.applies_to_resource_ids.filter((id) => rahulIds.has(id)); return `<tr><td>${esc(p.name)}<div class="muted mono">${esc(p.policy_id)}</div></td>
        <td>${p.scope.map((s) => pill(s)).join(" ")}</td><td>${Math.round(p.retain_days / 365)} years (${p.retain_days} days)</td>
        <td>${mine.map((id) => `<span class="mono">${esc(id)}</span>`).join("<br>") || '<span class="muted">none</span>'}</td></tr>`; }).join("")}</table></div>
    <div class="card"><h2>Preservation evidence (EMP-10482)</h2>
      <table><tr><th>Resource</th><th>State</th><th>Policy</th><th>Operation</th><th>Verified at</th><th>Holds</th><th>Retention</th></tr>
      ${((state.preservation || {})[RAHUL] || []).map((i) => `<tr><td class="mono">${esc(i.resource_id)}</td><td>${pill(i.preservation_state, stateKind(i.preservation_state))}</td>
        <td class="mono">${esc(i.policy_ref || "—")}</td><td class="mono">${esc(i.operation_id || "—")}</td><td>${fmt(i.verified_at)}</td>
        <td class="mono">${esc(i.hold_ids.join(", ") || "—")}</td><td class="mono">${esc(i.retention_policy_ids.join(", ") || "—")}</td></tr>`).join("")}</table></div>
    <div class="card"><h2>Deletion guard</h2><p class="muted small">The prototype never deletes. Held mailbox content is preserved (deleting a held user's mailbox makes it inactive, not purged);
      OneDrive and SharePoint sites under a hold or retention policy cannot be deleted. Every attempt is refused with POLICY_BLOCKED and audited.</p>
      <div class="row">${rahulRes.map((x) => `<button class="btn sm" data-act="delete" data-id="${esc(x.resource_id)}">Try delete ${esc(x.resource_id)}</button>`).join("")}</div>
      <div id="deleteBlocked" style="margin-top:12px">${deleteBlockedHtml || '<p class="muted">Loading…</p>'}</div></div>
    <div class="card"><h2>Place a new hold (test T35: hold created after plan approval)</h2>
      <div class="row"><select id="holdWorker">${state.workers.map((w) => `<option value="${esc(w.worker_id)}">${esc(w.display_name)} (${esc(w.worker_id)})</option>`).join("")}</select>
      <input id="holdCase" placeholder="Case name" value="LIT-2026-099 New matter">
      <button class="btn primary" id="addHold">Place hold</button></div></div>`;
  },
  operations() { return `<h1>Operations</h1><div class="sub">Asynchronous commands. ACCEPTED is not COMPLETED.</div><div class="card">${opsTable(state.operations)}</div>`; },
  audit() {
    return `<h1>Audit log</h1><div class="sub">Append-only simulator audit, newest first. Every write records who, what changed (before -> after) and the SupportFlo correlation.</div>
    <div class="card"><div class="row"><input id="auditFilter" placeholder="Filter: target, worker, case id (e.g. OFF-10482-68E3), key, action…" value="${esc(auditFilter)}" style="flex:1;min-width:320px">
      <button class="btn" id="auditClear">Clear</button><span id="auditCount" class="muted"></span></div></div>
    <div class="card" id="auditBox">${auditEvents ? auditTable(filterAudit(auditEvents)) : "Loading…"}</div>`;
  },
  scenario() {
    return `<h1>Scenario &amp; faults</h1><div class="sub">Admin-only controls. Agents and AutomationEdge never use these.</div>
    <div class="grid" style="grid-template-columns:1fr 1fr">
    <div class="card"><h2>Reset</h2><p class="muted">Re-seed <b>planned-manager-v1</b>. All operations, faults and audit are cleared.</p>
      <button class="btn danger" id="reset">Reset scenario</button></div>
    <div class="card"><h2>Scenario clock</h2><p class="muted">Current: ${fmt(state.clock.now)}</p>
      <div class="row"><button class="btn" data-adv="60">+1 min</button><button class="btn" data-adv="3600">+1 hour</button>
      <button class="btn" data-adv="86400">+1 day</button></div></div></div>
    <div class="card"><h2>Inject fault</h2><div class="row">
      <select id="fOp">${FAULT_OPS.map((o) => `<option>${o}</option>`).join("")}</select>
      <select id="fMode">${FAULT_MODES.map((o) => `<option>${o}</option>`).join("")}</select>
      <input id="fOcc" type="number" min="1" value="1" style="width:80px" title="occurrence">
      <input id="fTarget" placeholder="target id (optional)">
      <button class="btn primary" id="addFault">Add fault</button><button class="btn" id="clearFaults">Clear all</button></div>
      <table style="margin-top:12px"><tr><th>#</th><th>Operation</th><th>Mode</th><th>Occurrence</th><th>Target</th><th>Seen</th><th>Fired</th></tr>
      ${state.faults.map((f) => `<tr><td>${f.fault_id}</td><td>${esc(f.operation)}</td><td>${pill(f.mode, "bad")}</td><td>${f.occurrence}</td>
        <td class="mono">${esc(f.target_id || "*")}</td><td>${f.seen}</td><td>${f.fired ? pill("fired", "warn") : f.mode.startsWith("HOLD_STATUS_") ? pill("active until cleared", "warn") : "—"}</td></tr>`).join("") || '<tr><td colspan="7" class="muted">No faults configured</td></tr>'}</table>
      <ul class="muted small" style="margin-top:12px">
        <li><b>TIMEOUT_AFTER_MUTATION</b> (write operations): the change is applied, then the call returns 504 <span class="mono">UNKNOWN_OUTCOME</span>. A retry returns <span class="mono">ALREADY_IN_DESIRED_STATE</span>.</li>
        <li><b>HOLD_STATUS_UNKNOWN / HOLD_STATUS_STALE</b> (<span class="mono">get_holds</span> only, target = worker id or all): persistent until cleared. Holds return freshness UNKNOWN (no data) or STALE (old <span class="mono">observed_at</span>); licence reclaim is blocked with <span class="mono">HOLD_STATUS_UNKNOWN</span>.</li>
        <li><b>cancel_meetings</b>: the calendar cancel call (<span class="mono">/calendar/cancel-organized-meetings</span>, target = worker id).</li></ul></div>`;
  },
};

function actionsNote() {
  return `<p class="muted small">Admin actions call the same service functions as the runtime API (same identity, approval, legal-hold and
    preservation policy; preserve is asynchronous). They are audited as <span class="mono">portal:${esc(state.user)}</span>.</p>`;
}
function actBtn(kind, r) {
  const label = { preserve: "Preserve", deleg: "Remove delegation" }[kind];
  return `<button class="btn sm" data-act="${kind}" data-id="${esc(r.resource_id)}">${label}</button>`;
}
function transferCtl(r) {
  const choices = state.workers.filter((w) => w.worker_id !== r.worker_id && w.status === "ACTIVE");
  const pick = successorPick[r.resource_id] || (choices.some((w) => w.worker_id === MANAGER) ? MANAGER : choices[0]?.worker_id);
  return `<span class="xfer"><select data-succ="${esc(r.resource_id)}">${choices.map((w) => `<option value="${esc(w.worker_id)}"${w.worker_id === pick ? " selected" : ""}>${esc(w.display_name)}</option>`).join("")}</select>
    <button class="btn sm" data-act="transfer" data-id="${esc(r.resource_id)}">${r.kind === "ONEDRIVE" ? "Share with" : "Transfer owner"}</button></span>`;
}
const wname = (id) => state.workers.find((w) => w.worker_id === id)?.display_name || id;
function docsCard(od) {
  return `<div class="card"><h2>${esc(od.name)}: documents <span class="muted" style="font-weight:400">(scoped handover: share only chosen items; PERSONAL items are refused)</span></h2>
    <table><tr><th>Document</th><th>Tag</th><th>Shared with</th><th>Admin actions</th></tr>
    ${od.attributes.documents.map((d) => `<tr><td>${esc(d.name)}<div class="muted mono">${esc(d.document_id)} · ${esc(d.path)}</div></td>
      <td>${pill(d.tag, stateKind(d.tag))}</td><td>${(d.shared_with || []).map(who).join("<br>") || '<span class="muted">—</span>'}</td>
      <td class="actions"><button class="btn sm" data-act="sharedoc" data-id="${esc(d.document_id)}" data-res="${esc(od.resource_id)}">Share with selected successor</button></td></tr>`).join("")}</table>
    <p class="muted small">Successor: the one chosen in the ${esc(od.resource_id)} row above.</p></div>`;
}
async function loadDeleteBlocked() {
  const d = await api("/_ui/audit?q=RESOURCE_DELETE_BLOCKED");
  deleteBlockedHtml = d.events.length ? `<table><tr><th>Time</th><th>Actor</th><th>Target</th><th>Outcome</th><th>Why</th><th>Case</th></tr>
    ${d.events.map((e) => `<tr><td class="nowrap">${fmt(e.at)}</td><td>${actorPill(e.actor)}</td><td class="mono">${esc(e.target_id)}</td>
      <td>${pill(e.outcome, stateKind(e.outcome))} <span class="mono small">${esc(e.detail?.reason || "")}</span></td><td>${esc(e.summary)}</td>
      <td class="nowrap">${e.case_id ? `<a href="#audit/${encodeURIComponent(e.case_id)}" class="pill info mono">${esc(e.case_id)}</a>` : '<span class="muted">—</span>'}</td></tr>`).join("")}</table>`
    : '<p class="muted">No deletion attempts yet.</p>';
  const box = $("#deleteBlocked"); if (box && view === "holds") box.innerHTML = deleteBlockedHtml;
}

// ---- audit rendering ----
function corrCell(e) {
  const parts = [];
  if (e.case_id) parts.push(`<a href="#audit/${encodeURIComponent(e.case_id)}" class="pill info mono">${esc(e.case_id)}</a>`);
  if (e.idempotency_key) parts.push(`<div class="mono small" title="Idempotency-Key">${esc(e.idempotency_key)}</div>`);
  if (e.execution_id) parts.push(`<div class="mono small muted" title="execution_id">exec ${esc(e.execution_id)}</div>`);
  if (e.detail?.correlation?.portal_user) parts.push(`<span class="pill warn">manual (portal)</span>`);
  if (e.request_id) parts.push(`<div class="mono small muted" title="request id">${esc(e.request_id)}</div>`);
  return parts.join("") || '<span class="muted">—</span>';
}
const actionText = (a) => esc(a).replace(/_/g, "_<wbr>");
const actorPill = (a) => pill(a, a.startsWith("portal:") ? "warn" : a === "runtime" ? "info" : "");
function auditTable(events) {
  if (!events.length) return '<p class="muted">No matching audit entries.</p>';
  return `<table><tr><th>Time</th><th>Actor</th><th>Action</th><th>Target</th><th>Outcome</th><th>Detail (before -> after)</th><th>Correlation</th></tr>
  ${events.map((e) => `<tr><td class="nowrap">${fmt(e.at)}</td><td>${actorPill(e.actor)}</td><td class="mono small">${actionText(e.action)}</td>
    <td class="mono">${esc(e.target_id)}${e.worker_id ? `<div class="muted small">${esc(wname(e.worker_id))}</div>` : ""}</td>
    <td>${pill(e.outcome, stateKind(e.outcome))}</td><td>${esc(e.summary) || '<span class="muted">—</span>'}</td><td class="corr">${corrCell(e)}</td></tr>`).join("")}</table>`;
}
function filterAudit(events) {
  const q = auditFilter.trim().toLowerCase();
  if (!q) return events;
  return events.filter((e) => [e.target_id, e.worker_id, e.worker_id && wname(e.worker_id), e.case_id, e.idempotency_key, e.execution_id,
    e.actor, e.action, e.outcome, e.summary, e.request_id].join(" ").toLowerCase().includes(q));
}
function paintAudit() {
  if (view !== "audit" || !auditEvents) return;
  const shown = filterAudit(auditEvents);
  $("#auditBox").innerHTML = auditTable(shown);
  $("#auditCount").textContent = `${shown.length} of ${auditEvents.length}`;
}
async function loadAudit() { auditEvents = (await api("/_ui/audit")).events; paintAudit(); }
async function loadActivity() {
  const d = await api(`/_ui/audit?worker_id=${RAHUL}&order=asc`);
  activityHtml = d.events.length ? `<table><tr><th>Time</th><th>Actor</th><th>Action</th><th>Target</th><th>Outcome</th><th>What changed</th><th>Case</th></tr>
    ${d.events.map((e) => `<tr><td class="nowrap">${fmt(e.at)}</td><td>${actorPill(e.actor)}</td><td class="mono small">${actionText(e.action)}</td>
      <td class="mono">${esc(e.target_id)}</td><td>${pill(e.outcome, stateKind(e.outcome))}</td><td>${esc(e.summary)}</td>
      <td class="nowrap">${e.case_id ? `<a href="#audit/${encodeURIComponent(e.case_id)}" class="pill info mono">${esc(e.case_id)}</a>` : e.actor.startsWith("portal:") ? pill("manual (portal)", "warn") : '<span class="muted">—</span>'}</td></tr>`).join("")}</table>`
    : '<p class="muted">No SupportFlo activity yet for EMP-10482.</p>';
  const box = $("#rahulActivity"); if (box && view === "overview") box.innerHTML = activityHtml;
}

// ---- portal admin actions (confirm first, show the result code) ----
async function runAction(kind, id) {
  let path, body, question;
  if (kind === "preserve") {
    const r = state.resources.find((x) => x.resource_id === id);
    path = "/_ui/actions/preserve"; body = { resource_id: id, policy_ref: "RET-OFFBOARDING-7Y" };
    question = `Apply preservation RET-OFFBOARDING-7Y to ${r.name} (${id})?\n\nThis is asynchronous: the result is ACCEPTED, then the operation completes.`;
  } else if (kind === "deleg") {
    const r = state.resources.find((x) => x.resource_id === id), a = r.attributes;
    path = "/_ui/actions/remove-delegation"; body = { resource_id: id };
    question = `Remove all delegates (${(a.delegates || []).map((d) => `${wname(d.worker_id)} ${d.permission}`).join(", ") || "none"}) and forwarding (${a.forwarding_address || "none"}) from ${r.name}?`;
  } else if (kind === "transfer") {
    const r = state.resources.find((x) => x.resource_id === id);
    const succ = document.querySelector(`select[data-succ="${CSS.escape(id)}"]`).value;
    const what = r.kind === "ONEDRIVE" ? `Share the OneDrive business files of ${wname(r.worker_id)} with ${wname(succ)}` : `Transfer ownership of ${r.name} (owners now: ${r.owners.map(wname).join(", ")}; data subject ${wname(r.worker_id)}) to ${wname(succ)}`;
    const ref = prompt(`${what}?\n\nAn approval reference is required (policy). Enter it to confirm:`, `APR-PORTAL-${new Date().toISOString().slice(0, 10)}`);
    if (!ref) return;
    path = "/_ui/actions/transfer"; body = { resource_id: id, successor_worker_id: succ, approval_ref: ref };
  } else if (kind === "reclaim") {
    const l = state.licenses.find((x) => x.assignment_id === id);
    path = "/_ui/actions/reclaim"; body = { assignment_id: id };
    question = `Reclaim ${l.sku} (${id}) from ${wname(l.worker_id)}?\n\nPolicy applies: an active legal hold or unverified preservation blocks the reclaim.`;
  } else if (kind === "sharedoc") {
    const resId = document.querySelector(`button[data-act="sharedoc"][data-id="${CSS.escape(id)}"]`).dataset.res;
    const sel = document.querySelector(`select[data-succ="${CSS.escape(resId)}"]`);
    const succ = sel ? sel.value : MANAGER;
    const ref = prompt(`Share document ${id} with ${wname(succ)}?\n\nAn approval reference is required (policy). Enter it to confirm:`, `APR-PORTAL-${new Date().toISOString().slice(0, 10)}`);
    if (!ref) return;
    path = "/_ui/actions/transfer"; body = { resource_id: resId, successor_worker_id: succ, approval_ref: ref, document_ids: [id] };
  } else if (kind === "cancelPreview" || kind === "cancelExec") {
    const preview = kind === "cancelPreview";
    path = "/_ui/actions/cancel-meetings"; body = { worker_id: id, preview_only: preview };
    if (!preview) question = `Cancel all future meetings organised by ${wname(id)} and notify attendees?\n\nExchange cannot change the organiser: the successor must create a new series. Held content is not purged.`;
  } else if (kind === "delete") {
    path = "/_ui/actions/delete"; body = { resource_id: id };
    question = `Attempt to delete ${id}?\n\nThe prototype never deletes: this shows the policy refusal (legal hold, retention, or demo policy) and writes an audit row.`;
  } else return;
  if (question && !confirm(question)) return;
  const res = await fetch(path, { method: "POST", credentials: "same-origin", body: JSON.stringify(body),
    headers: { "Content-Type": "application/json", "X-Requested-With": "m365sim-ui" } });
  const b = await res.json().catch(() => ({}));
  if (res.status === 401) return showLogin();
  const ids = [...(b.hold_ids || []), ...(b.policy_ids || []), ...(b.document_ids || [])];
  const extra = b.reason ? ` · ${b.reason}${ids.length ? ` (${ids.join(", ")})` : ""}` : b.operation_id ? ` · ${b.operation_id} (async)`
    : b.would_cancel ? ` · preview: would cancel ${b.would_cancel.join(", ") || "nothing"}` : b.cancelled ? ` · cancelled ${b.cancelled.join(", ")}`
    : b.shared_document_ids ? ` · shared ${b.shared_document_ids.join(", ") || "nothing new"}` : "";
  toast(`${res.status} ${b.result_code || ""}${extra}${!res.ok && !b.reason && b.message ? ` · ${b.message}` : ""}`,
    res.ok ? "ok" : "bad", 6000);
  await load();
}

function kpi(l, v) { return `<div class="kpi"><div class="l">${esc(l)}</div><div class="v">${esc(v)}</div></div>`; }
function opsTable(ops) {
  if (!ops.length) return '<p class="muted">No operations yet.</p>';
  return `<table><tr><th>Operation</th><th>Type</th><th>Target</th><th>State</th><th>Created</th><th>Completed</th></tr>
  ${ops.map((o) => `<tr><td class="mono">${esc(o.operation_id)}</td><td>${esc(o.op_type)}</td><td class="mono">${esc(o.target_id)}</td>
    <td>${pill(o.state, stateKind(o.state))}</td><td>${fmt(o.created_at)}</td><td>${fmt(o.completed_at)}</td></tr>`).join("")}</table>`;
}

function render() {
  document.querySelectorAll("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.view === view));
  $("#main").innerHTML = views[view]();
  if (view === "audit") { paintAudit(); loadAudit().catch(() => {}); }
  if (view === "overview") loadActivity().catch(() => {});
  if (view === "holds") loadDeleteBlocked().catch(() => {});
}

document.addEventListener("click", async (ev) => {
  const t = ev.target;
  try {
    if (t.matches("#nav a")) { view = t.dataset.view; if (view === "audit") auditFilter = ""; writeHash(); render(); return; }
    if (t.dataset.act) { await runAction(t.dataset.act, t.dataset.id); return; }
    if (t.id === "auditClear") { auditFilter = ""; $("#auditFilter").value = ""; writeHash(true); paintAudit(); return; }
    if (t.id === "logout") { await api("/_ui/logout", { method: "POST" }); return showLogin(); }
    if (t.id === "reset" && confirm("Reset the scenario? This clears all operations and faults.")) { await api("/_ui/reset", { method: "POST" }); toast("Scenario reset"); }
    else if (t.dataset.adv) { await api("/_ui/clock/advance", { method: "POST", body: JSON.stringify({ seconds: +t.dataset.adv }) }); toast("Clock advanced"); }
    else if (t.id === "addFault") {
      await api("/_ui/faults", { method: "POST", body: JSON.stringify({ operation: $("#fOp").value, mode: $("#fMode").value,
        occurrence: +$("#fOcc").value || 1, target_id: $("#fTarget").value || null }) }); toast("Fault added");
    } else if (t.id === "clearFaults") { await api("/_ui/faults", { method: "DELETE" }); toast("Faults cleared"); }
    else if (t.id === "addHold") { await api("/_ui/holds", { method: "POST", body: JSON.stringify({ worker_id: $("#holdWorker").value, case_name: $("#holdCase").value }) }); toast("Hold placed"); }
    else return;
    await load();
  } catch (e) { toast(`Error: ${e.message}`); }
});

document.addEventListener("input", (ev) => {
  if (ev.target.id === "auditFilter") { auditFilter = ev.target.value; writeHash(true); paintAudit(); }
});
document.addEventListener("change", (ev) => { if (ev.target.dataset.succ) successorPick[ev.target.dataset.succ] = ev.target.value; });
window.addEventListener("hashchange", () => {
  const before = `${view}/${auditFilter}`; readHash();
  if (state && `${view}/${auditFilter}` !== before) render();
});

$("#loginForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const f = new FormData(ev.target);
  try { await api("/_ui/login", { method: "POST", body: JSON.stringify({ username: f.get("username"), password: f.get("password") }) }); $("#loginErr").textContent = ""; await load(); }
  catch (e) { $("#loginErr").textContent = e.message; }
});

readHash();
load();
setInterval(() => { if (state && !document.hidden && view !== "scenario") refresh().catch(() => {}); }, 4000);
