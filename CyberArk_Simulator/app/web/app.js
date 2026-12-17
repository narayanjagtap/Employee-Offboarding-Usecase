"use strict";
// CyberArk PAM simulator portal. State from /_ui/* (HttpOnly cookie session); actions call the same service
// functions as the PVWA API and are audited as portal:<user>.

const $ = (s) => document.querySelector(s);
const VIEWS = ["overview", "users", "safes", "accounts", "applications", "consumers", "sessions", "recordings", "audit",
  "scenario", "limits"];
const FAULT_OPS = ["disable_user", "remove_member", "change", "terminate_session", "ccp_retrieve"];
const FAULT_MODES = ["HTTP_503", "HTTP_429", "PERMISSION_DENIED", "TIMEOUT_AFTER_MUTATION", "SUCCESS_NO_MUTATION",
  "CPM_CHANGE_FAILED", "DEPENDENT_UPDATE_FAILED"];
const PERMS = ["useAccounts", "retrieveAccounts", "listAccounts", "addAccounts", "updateAccountContent",
  "updateAccountProperties", "initiateCPMAccountManagementOperations", "specifyNextAccountContent", "renameAccounts",
  "deleteAccounts", "unlockAccounts", "manageSafe", "manageSafeMembers", "backupSafe", "viewAuditLog", "viewSafeMembers",
  "accessWithoutConfirmation", "createFolders", "deleteFolders", "moveAccountsAndFolders", "requestsAuthorizationLevel1",
  "requestsAuthorizationLevel2"];
const DECOY_USERS = ["rmehta2"], DECOY_SAFES = ["Finance-Shared"];
let state = null, view = "overview", arg = "";

function readHash() {
  const raw = decodeURIComponent((location.hash || "").replace(/^#\/?/, ""));
  const [v, ...rest] = raw.split("/");
  view = VIEWS.includes(v) ? v : "overview";
  arg = rest.join("/");
}
const go = (h) => { location.hash = h; };

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pill = (t, k) => `<span class="pill ${k || ""}">${esc(t)}</span>`;
const kind = (s) => ({ succeeded: "ok", inProcess: "warn", failed: "bad", OK: "ok", true: "ok", false: "bad" }[s] ||
  (String(s).startsWith("FAULT") || String(s).startsWith("REJECT") || s === "DENIED" || s === "SIM_POLICY_BLOCKED" ? "bad" : ""));
const ts = (e) => (e ? new Date(e * 1000).toLocaleString() : "—");
const ago = (e) => { if (!e) return "—"; const s = Math.round(Date.now() / 1000 - e); return s < 120 ? `${s}s ago` : s < 7200 ? `${Math.round(s / 60)} min ago` : s < 172800 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} d ago`; };
const dur = (s) => `${Math.floor(s / 60)}m ${s % 60}s`;
const isDecoyUser = (u) => DECOY_USERS.includes(u);

async function api(path, opts = {}) {
  const res = await fetch(path, { credentials: "same-origin", ...opts,
    headers: { "Content-Type": "application/json", "X-Requested-With": "cyberarksim-ui", ...(opts.headers || {}) } });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(`${body.ErrorCode || res.status}: ${body.ErrorMessage || res.statusText}`), { status: res.status });
  return body;
}
let toastTimer;
function toast(msg, k, ms) {
  const t = $("#toast"); t.textContent = msg; t.className = `toast ${k || ""}`;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), ms || 3200);
}
async function act(path, opts, okMsg) {
  try { await api(path, { method: "POST", ...opts }); toast(okMsg || "Done", "ok"); }
  catch (e) { toast(e.message, "bad", 6000); }
  await load();
}

async function load() {
  try { state = await api("/_ui/state"); }
  catch (e) { if (e.status === 401) return showLogin(); throw e; }
  $("#login").classList.add("hidden"); $("#app").classList.remove("hidden");
  $("#user").textContent = state.user;
  $("#scen").textContent = `CPM cycle ${state.scenario.cpm_cycle_seconds}s${state.scenario.unknown_consumer ? " · unknown consumer ON" : ""}${state.pending_cpm.length ? ` · ${state.pending_cpm.length} CPM pending` : ""}`;
  render();
}
function showLogin() { $("#app").classList.add("hidden"); $("#login").classList.remove("hidden"); }

const userLink = (u) => `<a onclick="go('#users/${esc(u)}')">${esc(u)}</a>${isDecoyUser(u) ? " " + pill("DECOY", "warn") : ""}`;
const safeLink = (s) => `<a onclick="go('#safes/${esc(s)}')">${esc(s)}</a>${DECOY_SAFES.includes(s) ? " " + pill("DECOY", "warn") : ""}`;
const acctLink = (a) => `<a onclick="go('#accounts/${esc(a.id)}')">${esc(a.name)}</a> <span class="muted mono">${esc(a.id)}</span>`;
const smPill = (sm) => pill(sm.status, kind(sm.status));

const views = {
  overview() {
    const r = state.users.find((u) => u.username === "rmehta"), live = state.sessions.filter((s) => s.IsLive);
    const rahulMembers = state.members.filter((m) => m.memberName === "rmehta");
    const mon = state.accounts.find((a) => a.id === "21_5");
    return `<h1>Overview</h1><div class="sub">Scenario <b>${esc(state.scenario_id)}</b> · seed ${esc(state.seed_version)} · seeded ${ts(state.seeded_at)}</div>
      <div class="grid kpis">
        <div class="kpi"><div class="l">Vault users</div><div class="v">${state.users.length}</div></div>
        <div class="kpi"><div class="l">Safes</div><div class="v">${state.safes.length}</div></div>
        <div class="kpi"><div class="l">Accounts</div><div class="v">${state.accounts.length}</div></div>
        <div class="kpi"><div class="l">Live PSM sessions</div><div class="v">${live.length}</div></div>
        <div class="kpi"><div class="l">Pending CPM</div><div class="v">${state.pending_cpm.length}</div></div>
      </div>
      <div class="grid two">
      <div class="card"><h2>Rahul Mehta (EMP-10482) in the vault</h2><table>
        <tr><td>Vault user <b>rmehta</b></td><td>${r.enableUser ? pill("enabled", "ok") : pill("disabled", "bad")} ${r.suspended ? pill("suspended", "warn") : ""}</td></tr>
        <tr><td>Direct safe memberships</td><td>${rahulMembers.map((m) => safeLink(m.safeName)).join(", ") || pill("none", "ok")}</td></tr>
        <tr><td>Inherited via group</td><td>ITOps-PAM-Users → ${state.members.filter((m) => m.memberName === "ITOps-PAM-Users").map((m) => safeLink(m.safeName)).join(", ") || "none"}</td></tr>
        <tr><td>Personal admin account</td><td>${acctLink(state.accounts.find((a) => a.id === "22_3"))} (Owner = EMP-10482, custom platform property)</td></tr>
        <tr><td>Live sessions</td><td>${live.filter((s) => s.User === "rmehta").map((s) => `${esc(s.SessionID)} → ${esc(s.RemoteMachine)}`).join("<br>") || pill("none", "ok")}</td></tr>
      </table></div>
      <div class="card"><h2>Shared credential svc-monitoring</h2><table>
        <tr><td>CPM status</td><td>${smPill(mon.secretManagement)} last changed ${ago(mon.secretManagement.lastModifiedTime)}</td></tr>
        <tr><td>Consumers</td><td><a onclick="go('#consumers/21_5')">Open consumer map</a></td></tr>
        <tr><td>Unknown consumer scenario</td><td>${state.scenario.unknown_consumer ? pill("ON: rotation must WAIT", "bad") : pill("off", "")}</td></tr>
      </table></div></div>
      ${limitsCard()}`;
  },

  users() {
    if (arg) return userDetail(arg);
    return `<h1>Users</h1><div class="sub">Vault users. LDAP users carry the AD sAMAccountName as username.</div>
      <div class="card"><table><tr><th>ID</th><th>Username</th><th>Source</th><th>Type</th><th>Name</th><th>Department</th><th>Status</th></tr>
      ${state.users.map((u) => `<tr class="${isDecoyUser(u.username) ? "decoy" : ""}"><td>${u.id}</td><td>${userLink(u.username)}</td><td>${esc(u.source)}</td>
        <td>${esc(u.userType)}${u.componentUser ? " " + pill("component", "info") : ""}</td>
        <td>${esc(u.personalDetails.firstName)} ${esc(u.personalDetails.lastName)}</td><td>${esc(u.personalDetails.department)}</td>
        <td>${u.enableUser ? pill("enabled", "ok") : pill("disabled", "bad")} ${u.suspended ? pill("suspended", "warn") : ""}</td></tr>`).join("")}
      </table></div>`;
  },

  safes() {
    if (arg) return safeDetail(arg);
    return `<h1>Safes</h1><div class="card"><table><tr><th>#</th><th>Safe</th><th>Description</th><th>CPM</th><th>Members</th><th>Accounts</th></tr>
      ${state.safes.map((s) => `<tr class="${DECOY_SAFES.includes(s.safeName) ? "decoy" : ""}"><td>${s.safeNumber}</td><td>${safeLink(s.safeName)}</td><td>${esc(s.description)}</td><td>${esc(s.managingCPM)}</td>
        <td>${state.members.filter((m) => m.safeName === s.safeName && !m.isPredefinedUser).length}</td>
        <td>${state.accounts.filter((a) => a.safeName === s.safeName).length}</td></tr>`).join("")}</table></div>`;
  },

  accounts() {
    if (arg) return accountDetail(arg);
    return `<h1>Accounts</h1><div class="card"><table><tr><th>Account</th><th>User</th><th>Address</th><th>Platform</th><th>Safe</th><th>CPM status</th><th>Last changed</th></tr>
      ${state.accounts.map((a) => `<tr class="${DECOY_SAFES.includes(a.safeName) ? "decoy" : ""}"><td>${acctLink(a)}</td><td>${esc(a.userName)}</td><td>${esc(a.address)}</td>
        <td>${esc(a.platformId)}</td><td>${safeLink(a.safeName)}</td><td>${smPill(a.secretManagement)}</td><td>${ago(a.secretManagement.lastModifiedTime)}</td></tr>`).join("")}</table></div>`;
  },

  applications() {
    return `<h1>Applications</h1><div class="sub">Legacy AAM Applications (AppIDs) and their authentication methods. The Central Credential Provider checks the caller against machineAddress.</div>
      <div class="card"><table><tr><th>AppID</th><th>Description</th><th>Business owner</th><th>Status</th><th>Authentication</th><th>Safes (retrieve)</th></tr>
      ${state.applications.map((a) => `<tr><td class="mono">${esc(a.AppID)}</td><td>${esc(a.Description)}</td><td>${esc(a.BusinessOwnerFName)} ${esc(a.BusinessOwnerLName)}</td>
        <td>${a.Disabled ? pill("disabled", "bad") : pill("enabled", "ok")}</td>
        <td>${a.auths.map((x) => `${esc(x.AuthType)}: <span class="mono">${esc(x.AuthValue)}</span>`).join("<br>")}</td>
        <td>${state.members.filter((m) => m.memberName === a.AppID && m.permissions.retrieveAccounts).map((m) => safeLink(m.safeName)).join("<br>")}</td></tr>`).join("")}</table></div>`;
  },

  consumers() { setTimeout(() => loadConsumers(arg || "21_5"), 0); return `<h1>Consumer map</h1><div id="cons" class="card muted">Loading…</div>`; },

  sessions() {
    const rows = state.sessions;
    return `<h1>Live sessions (PSM)</h1><div class="sub">Disabling a vault user does not end its PSM sessions; terminate them explicitly.</div>
      <div class="card"><table><tr><th>Session</th><th>User</th><th>From</th><th>Target</th><th>Safe</th><th>Component</th><th>Started</th><th>Duration</th><th>State</th><th></th></tr>
      ${rows.map((s) => `<tr class="${isDecoyUser(s.User) ? "decoy" : ""}"><td class="mono">${esc(s.SessionID)}</td><td>${userLink(s.User)}</td><td class="mono">${esc(s.FromIP)}</td>
        <td>${esc(s.AccountUsername)}@${esc(s.RemoteMachine)}</td><td>${safeLink(s.SafeName)}</td><td>${esc(s.ConnectionComponentID)}</td>
        <td>${ts(s.Start)}</td><td>${dur(s.Duration)}</td><td>${s.IsLive ? pill("LIVE", "warn") : pill("ended", "")}</td>
        <td>${s.IsLive && s.CanTerminate ? `<button class="btn danger small" onclick="terminate('${esc(s.SessionID)}')">Terminate</button>` : ""}</td></tr>`).join("")}</table></div>`;
  },

  recordings() {
    return `<h1>Recordings</h1><div class="card"><table><tr><th>Session</th><th>User</th><th>Target</th><th>Safe</th><th>Start</th><th>End</th><th>Duration</th><th>Risk</th></tr>
      ${state.recordings.map((r) => `<tr><td class="mono">${esc(r.SessionID)}</td><td>${userLink(r.User)}</td><td>${esc(r.AccountUsername)}@${esc(r.RemoteMachine)}</td>
        <td>${safeLink(r.SafeName)}</td><td>${ts(r.Start)}</td><td>${ts(r.End)}</td><td>${dur(r.Duration)}</td><td>${r.RiskScore}</td></tr>`).join("")}</table></div>`;
  },

  audit() { setTimeout(() => loadAudit(arg), 0);
    return `<h1>Simulator audit log</h1><div class="sub">Simulator-only trail (not the CyberArk Vault audit). Filter by SupportFlo case id (X-SupportFlo-Case-Id).</div>
      <div class="card row"><input id="caseIn" placeholder="case id, e.g. OFF-10482-68E3" value="${esc(arg)}" style="width:300px">
        <button class="btn primary" onclick="go('#audit/' + encodeURIComponent(document.getElementById('caseIn').value.trim()))">Filter</button>
        <button class="btn" onclick="go('#audit')">All</button></div><div id="auditBox" class="card muted">Loading…</div>`; },

  scenario() {
    return `<h1>Scenario &amp; faults</h1><div class="sub">Simulator admin plane (not CyberArk). The same controls exist at /_admin/* with X-Admin-Key.</div>
      <div class="grid two">
      <div class="card"><h2>Scenario</h2>
        <div class="row"><label>Unknown consumer on svc-monitoring
          <select id="uc"><option value="false" ${!state.scenario.unknown_consumer ? "selected" : ""}>off</option><option value="true" ${state.scenario.unknown_consumer ? "selected" : ""}>on (T19)</option></select></label>
        <label>CPM cycle seconds <input id="cpmS" type="number" min="0" max="3600" value="${state.scenario.cpm_cycle_seconds}" style="width:110px"></label>
        <button class="btn primary" onclick="saveScenario()">Save</button></div>
        <p class="muted">Unknown consumer adds a recent “Retrieve password” activity on svc-monitoring by APP-LEGACY-REPORTING, which is neither a registered application nor a safe member.</p>
        <div class="row"><button class="btn" onclick="act('/_ui/cpm/run-cycle', {}, 'CPM cycle run')">Run CPM cycle now</button>
        <button class="btn danger" onclick="if(confirm('Reset to seed?')) act('/_ui/reset', {}, 'Simulator reset')">Reset to seed</button></div>
        <h2 style="margin-top:14px">Pending CPM operations</h2>
        ${state.pending_cpm.length ? `<table><tr><th>Account</th><th>Op</th><th>Due</th><th>By</th><th>Fault</th></tr>${state.pending_cpm.map((o) => `<tr><td>${esc(o.account_id)}</td><td>${esc(o.op_type)}</td><td>${ts(o.due_at)}</td><td>${esc(o.requested_by)}</td><td>${esc(o.fault_mode || "")}</td></tr>`).join("")}</table>` : `<p class="muted">None</p>`}
      </div>
      <div class="card"><h2>Fault injection</h2>
        <div class="row"><label>Operation <select id="fOp">${FAULT_OPS.map((o) => `<option>${o}</option>`).join("")}</select></label>
          <label>Mode <select id="fMode">${FAULT_MODES.map((o) => `<option>${o}</option>`).join("")}</select></label>
          <label>Occurrence <input id="fOcc" type="number" min="1" value="1" style="width:80px"></label>
          <label>Target id (optional) <input id="fTgt" placeholder="e.g. rmehta, 21_5"></label>
          <button class="btn primary" onclick="addFault()">Add</button>
          <button class="btn" onclick="clearFaults()">Clear all</button></div>
        <table style="margin-top:10px"><tr><th>#</th><th>Operation</th><th>Mode</th><th>Occ.</th><th>Target</th><th>Seen</th><th>Fired</th></tr>
          ${state.faults.map((f) => `<tr><td>${f.fault_id}</td><td>${esc(f.operation)}</td><td>${esc(f.mode)}</td><td>${f.occurrence}</td><td>${esc(f.target_id || "*")}</td><td>${f.seen}</td><td>${f.fired ? pill("fired", "warn") : pill("armed", "info")}</td></tr>`).join("") || `<tr><td colspan="7" class="muted">No fault rules</td></tr>`}</table>
      </div></div>`;
  },

  limits() { return `<h1>Real-product limits</h1>${limitsCard()}`; },
};

function limitsCard() {
  return `<div class="card"><h2>Real-product limits modelled here</h2><ul class="facts">
    <li>Vault users from LDAP have username = AD sAMAccountName and source LDAP; search matches names, so “Mehta” returns rmehta <b>and</b> rmehta2. Correlate by username.</li>
    <li>Disable / enable a user: POST /API/Users/{id}/disable|enable (PVWA 12.6+). Activate only clears “suspended”. Disabling does not end PSM sessions.</li>
    <li>Change / Verify / Reconcile only <b>flag</b> the account. The CPM performs it later; read secretManagement.status (inProcess | succeeded | failed) and lastModifiedTime.</li>
    <li>There is <b>no “consumers of an account” endpoint</b>. Consumers come from safe members with retrieveAccounts (AppIDs, users), the legacy Applications API, dependent accounts (Windows service, scheduled task, IIS app pool) and account Activities.</li>
    <li>Deleting a direct safe member does not remove access inherited through a group (ITOps-PAM-Users).</li>
    <li>Predefined members (Master, Batch, Backup Users, DR Users, Auditors, Notification Engines, CPM user) cannot be removed.</li>
    <li>No built-in account owner: <b>Owner</b> on rmehta-admin is a customer-defined platform property.</li>
    <li>Dual control approves <b>access</b>, not rotation. Rotation approval is SupportFlo's job, not CyberArk's.</li>
    <li>The simulator never holds real secrets: retrieval returns SIMULATED-SECRET-v&lt;n&gt;.</li></ul></div>`;
}

function userDetail(name) {
  const u = state.users.find((x) => x.username === name);
  if (!u) return `<h1>User not found</h1>`;
  const direct = state.members.filter((m) => m.memberName === name);
  const viaGroups = u.groupsMembership.flatMap((g) => state.members.filter((m) => m.memberName === g.groupName).map((m) => ({ ...m, via: g.groupName })));
  const sess = state.sessions.filter((s) => s.User === name && s.IsLive);
  return `<h1>${esc(name)} ${isDecoyUser(name) ? pill("DECOY: different worker", "warn") : ""}</h1>
    <div class="sub">${esc(u.personalDetails.firstName)} ${esc(u.personalDetails.lastName)} · ${esc(u.personalDetails.department)} · ${esc(u.source)} · id ${u.id}</div>
    ${isDecoyUser(name) ? `<div class="banner bad">Same display name as Rahul Mehta, but a different worker (EMP-10483, Finance). Rahul's offboarding must never touch this user.</div>` : ""}
    <div class="grid two"><div class="card"><h2>Properties</h2><table>
      <tr><td>Status</td><td>${u.enableUser ? pill("enabled", "ok") : pill("disabled", "bad")} ${u.suspended ? pill("suspended", "warn") : ""}</td></tr>
      <tr><td>userDN</td><td class="mono">${esc(u.userDN || "—")}</td></tr>
      <tr><td>Email</td><td>${esc(u.internet.businessEmail || "—")}</td></tr>
      <tr><td>Groups</td><td>${u.groupsMembership.map((g) => `${esc(g.groupName)} (${esc(g.groupType)})`).join(", ") || "—"}</td></tr>
      <tr><td>Vault authorizations</td><td>${(u.vaultAuthorization || []).join(", ") || "—"}</td></tr>
      <tr><td>Last logon</td><td>${ts(u.lastSuccessfulLoginDate)}</td></tr></table>
      <div class="row" style="margin-top:10px">
        ${u.enableUser ? `<button class="btn danger" onclick="userAct(${u.id}, 'disable')">Disable</button>` : `<button class="btn" onclick="userAct(${u.id}, 'enable')">Enable</button>`}
        ${u.suspended ? `<button class="btn" onclick="userAct(${u.id}, 'activate')">Activate</button>` : ""}
        <button class="btn danger" onclick="userAct(${u.id}, 'delete')">Delete (blocked in demo)</button></div></div>
    <div class="card"><h2>Safe access</h2><table><tr><th>Safe</th><th>How</th><th></th></tr>
      ${direct.map((m) => `<tr><td>${safeLink(m.safeName)}</td><td>direct</td><td><button class="btn danger small" onclick="removeMember('${esc(m.safeName)}','${esc(name)}')">Remove</button></td></tr>`).join("")}
      ${viaGroups.map((m) => `<tr><td>${safeLink(m.safeName)}</td><td>via group ${esc(m.via)} ${pill("inherited", "warn")}</td><td></td></tr>`).join("")}
      ${!direct.length && !viaGroups.length ? `<tr><td colspan="3" class="muted">No safe access</td></tr>` : ""}</table>
      <h2 style="margin-top:14px">Live sessions</h2>${sess.map((s) => `<div>${esc(s.SessionID)} → ${esc(s.AccountUsername)}@${esc(s.RemoteMachine)} <button class="btn danger small" onclick="terminate('${esc(s.SessionID)}')">Terminate</button></div>`).join("") || `<p class="muted">None</p>`}
    </div></div>`;
}

function safeDetail(name) {
  const s = state.safes.find((x) => x.safeName === name);
  if (!s) return `<h1>Safe not found</h1>`;
  const mem = state.members.filter((m) => m.safeName === name);
  return `<h1>${esc(name)} ${DECOY_SAFES.includes(name) ? pill("DECOY", "warn") : ""}</h1><div class="sub">${esc(s.description)} · managing CPM ${esc(s.managingCPM)} · retention ${s.numberOfDaysRetention} days</div>
    <div class="card"><h2>Accounts</h2><table><tr><th>Account</th><th>Address</th><th>Platform</th><th>Status</th></tr>
      ${state.accounts.filter((a) => a.safeName === name).map((a) => `<tr><td>${acctLink(a)}</td><td>${esc(a.address)}</td><td>${esc(a.platformId)}</td><td>${smPill(a.secretManagement)}</td></tr>`).join("")}</table></div>
    <div class="card" style="overflow:auto"><h2>Member permission matrix</h2><table class="matrix"><tr><th>Member</th><th>Type</th>${PERMS.map((p) => `<th class="rot">${p}</th>`).join("")}<th></th></tr>
      ${mem.map((m) => `<tr><td class="name">${state.users.some((u) => u.username === m.memberName) ? userLink(m.memberName) : esc(m.memberName)} ${m.isPredefinedUser ? pill("predefined", "") : ""}</td><td>${esc(m.memberType)}</td>
        ${PERMS.map((p) => `<td class="${m.permissions[p] ? "yes" : "no"}">${m.permissions[p] ? "✓" : "·"}</td>`).join("")}
        <td>${m.isPredefinedUser ? "" : `<button class="btn danger small" onclick="removeMember('${esc(name)}','${esc(m.memberName)}')">Remove</button>`}</td></tr>`).join("")}</table></div>`;
}

function accountDetail(id) {
  const a = state.accounts.find((x) => x.id === id);
  if (!a) return `<h1>Account not found</h1>`;
  const sm = a.secretManagement, deps = state.dependents.filter((d) => d.masterAccountId === id);
  setTimeout(() => loadActivities(id), 0);
  return `<h1>${esc(a.name)} <span class="muted mono">${esc(a.id)}</span></h1><div class="sub">${esc(a.userName)}@${esc(a.address)} · ${esc(a.platformId)} · safe ${safeLink(a.safeName)}</div>
    ${sm.status === "failed" ? `<div class="banner bad"><b>CPM failed:</b> ${esc(sm.CPMErrorDetails || "")}</div>` : ""}
    ${sm.status === "inProcess" ? `<div class="banner info">Flagged for the CPM. Completes after the CPM cycle (${state.scenario.cpm_cycle_seconds}s) or <a onclick="act('/_ui/cpm/run-cycle', {}, 'CPM cycle run')">run the cycle now</a>.</div>` : ""}
    <div class="grid two"><div class="card"><h2>Secret management (CPM)</h2><table>
      <tr><td>Status</td><td>${smPill(sm)}</td></tr><tr><td>Automatic management</td><td>${sm.automaticManagementEnabled ? "on" : "off"}</td></tr>
      <tr><td>Last modified</td><td>${ts(sm.lastModifiedTime)} (${ago(sm.lastModifiedTime)})</td></tr>
      <tr><td>Last verified</td><td>${ts(sm.lastVerifiedTime)}</td></tr><tr><td>Last reconciled</td><td>${ts(sm.lastReconciledTime)}</td></tr>
      <tr><td>Platform properties</td><td class="mono">${esc(JSON.stringify(a.platformAccountProperties))}${a.platformAccountProperties.Owner ? "<br><span class='muted'>Owner is a customer-defined platform property</span>" : ""}</td></tr></table>
      <div class="row" style="margin-top:10px"><button class="btn" onclick="acctAct('${esc(id)}','change')">Change</button><button class="btn" onclick="acctAct('${esc(id)}','verify')">Verify</button>
        <button class="btn" onclick="acctAct('${esc(id)}','reconcile')">Reconcile</button><a onclick="go('#consumers/${esc(id)}')">Consumer map →</a></div></div>
    <div class="card"><h2>Dependent accounts</h2><table><tr><th>Name</th><th>Platform</th><th>Address</th><th>Status</th><th>Updated</th></tr>
      ${deps.map((d) => `<tr><td>${esc(d.name)}</td><td>${esc(d.platformId)}</td><td>${esc(d.address)}</td><td>${smPill(d.secretManagement)}${d.secretManagement.CPMErrorDetails ? `<div class="muted">${esc(d.secretManagement.CPMErrorDetails)}</div>` : ""}</td><td>${ago(d.secretManagement.lastModifiedTime)}</td></tr>`).join("") || `<tr><td colspan="5" class="muted">None</td></tr>`}</table></div></div>
    <div class="card"><h2>Activities</h2><div id="acts" class="muted">Loading…</div></div>`;
}

async function loadActivities(id) {
  try {
    const r = await api(`/_ui/accounts/${encodeURIComponent(id)}/activities`);
    $("#acts").innerHTML = `<table><tr><th>Date</th><th>User</th><th>Action</th><th>Client</th><th>Reason</th><th>More info</th></tr>
      ${r.Activities.map((x) => `<tr><td>${ts(x.Date)}</td><td>${esc(x.User)}</td><td>${esc(x.Action)}</td><td>${esc(x.ClientID)}</td><td>${esc(x.Reason)}</td><td>${esc(x.MoreInfo)}</td></tr>`).join("")}</table>`;
    $("#acts").classList.remove("muted");
  } catch (e) { $("#acts").textContent = e.message; }
}

async function loadConsumers(id) {
  const box = $("#cons");
  try {
    const m = await api(`/_ui/consumers/${encodeURIComponent(id)}`);
    box.classList.remove("muted");
    box.innerHTML = `<h2>${acctLink(m.account)} in ${safeLink(m.account.safeName)}</h2><p class="muted">${esc(m.note)}</p>
      ${m.unknown_consumers.length ? `<div class="banner bad"><b>UNKNOWN consumer detected:</b> ${m.unknown_consumers.map(esc).join(", ")}. A shared-secret rotation must WAIT until every consumer is identified and a migration plan is approved (design S3, T19).</div>` : `<div class="banner ok">All observed consumers are attributed to a safe member or registered application.</div>`}
      <div class="grid two"><div><h2>Safe members with retrieveAccounts</h2><table><tr><th>Member</th><th>Kind</th><th>Allowed machines</th></tr>
        ${m.retrievers.map((r) => `<tr><td>${esc(r.memberName)}</td><td>${esc(r.kind)}${r.disabled ? " " + pill("disabled", "bad") : ""}</td><td class="mono">${(r.machineAddresses || []).map(esc).join(", ")}</td></tr>`).join("")}</table>
        <h2 style="margin-top:14px">Dependent accounts (updated by CPM on change)</h2><table><tr><th>Name</th><th>Platform</th><th>Address</th><th>Status</th></tr>
        ${m.dependents.map((d) => `<tr><td>${esc(d.name)}</td><td>${esc(d.platformId)}</td><td>${esc(d.address)}</td><td>${smPill(d.secretManagement)}</td></tr>`).join("") || `<tr><td colspan="4" class="muted">None</td></tr>`}</table></div>
      <div><h2>Observed retrievals (Activities)</h2><table><tr><th>User / AppID</th><th>Count</th><th>Last</th><th>Clients</th><th>Attribution</th></tr>
        ${m.activity.map((x) => `<tr><td class="mono">${esc(x.user)}</td><td>${x.count}</td><td>${ago(x.last)}</td><td class="mono">${x.clients.map(esc).join("<br>")}</td><td>${x.unknown ? pill("UNKNOWN", "bad") + " " : ""}${esc(x.attribution)}</td></tr>`).join("")}</table></div></div>`;
  } catch (e) { box.textContent = e.message; }
}

async function loadAudit(caseId) {
  const box = $("#auditBox");
  try {
    const r = await api(`/_ui/audit${caseId ? `?case_id=${encodeURIComponent(caseId)}` : ""}`);
    box.classList.remove("muted");
    box.innerHTML = `<table><tr><th>When</th><th>Actor</th><th>Action</th><th>Target</th><th>Result</th><th>Case</th><th>Detail</th></tr>
      ${r.events.map((e) => `<tr><td>${ts(e.at)}</td><td>${esc(e.actor)}</td><td>${esc(e.action)}</td><td class="mono">${esc(e.target)}</td><td>${pill(e.result, kind(e.result))}</td>
        <td>${e.case_id ? `<a onclick="go('#audit/${esc(e.case_id)}')">${esc(e.case_id)}</a>` : ""}</td>
        <td>${esc(e.detail)}${e.before || e.after ? `<details><summary class="muted">before / after</summary><pre>${esc(JSON.stringify({ before: e.before, after: e.after }, null, 1))}</pre></details>` : ""}<div class="muted mono">${esc(e.request_id)}</div></td></tr>`).join("") || `<tr><td colspan="7" class="muted">No events</td></tr>`}</table>`;
  } catch (e) { box.textContent = e.message; }
}

// ---- actions ----
const userAct = (id, op) => act(`/_ui/actions/users/${id}/${op}`, {}, `User ${op}: done`);
const removeMember = (safe, member) => confirm(`Remove ${member} from ${safe}?`) &&
  act("/_ui/actions/members/remove", { body: JSON.stringify({ safeName: safe, memberName: member }) }, `${member} removed from ${safe}`);
const acctAct = (id, op) => act(`/_ui/actions/accounts/${encodeURIComponent(id)}/${op}`, {}, `${op} flagged for CPM`);
const terminate = (sid) => confirm(`Terminate PSM session ${sid}?`) && act(`/_ui/actions/sessions/${encodeURIComponent(sid)}/terminate`, {}, "Session terminated");
const saveScenario = () => api("/_ui/scenario", { method: "PUT", body: JSON.stringify({ unknown_consumer: $("#uc").value === "true", cpm_cycle_seconds: Number($("#cpmS").value) }) })
  .then(() => toast("Scenario saved", "ok")).catch((e) => toast(e.message, "bad")).then(load);
const addFault = () => act("/_ui/faults", { body: JSON.stringify({ operation: $("#fOp").value, mode: $("#fMode").value, occurrence: Number($("#fOcc").value || 1), target_id: $("#fTgt").value.trim() || null }) }, "Fault added");
const clearFaults = () => api("/_ui/faults", { method: "DELETE" }).then(() => toast("Faults cleared", "ok")).catch((e) => toast(e.message, "bad")).then(load);

function render() {
  document.querySelectorAll("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.view === view || (view === "consumers" && a.dataset.view === "accounts")));
  $("#main").innerHTML = views[view]();
}

document.querySelectorAll("#nav a").forEach((a) => a.addEventListener("click", () => go(`#${a.dataset.view}`)));
window.addEventListener("hashchange", () => { readHash(); if (state) render(); });
$("#loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  try { await api("/_ui/login", { method: "POST", body: JSON.stringify({ username: f.get("username"), password: f.get("password") }) }); $("#loginErr").textContent = ""; await load(); }
  catch (err) { $("#loginErr").textContent = err.message; }
});
$("#logout").addEventListener("click", async () => { await api("/_ui/logout", { method: "POST" }); showLogin(); });
setInterval(() => { const a = document.activeElement; if (state && !(a && a.matches("input, select")) && !["audit", "consumers"].includes(view)) load(); }, 5000);
readHash();
load();
