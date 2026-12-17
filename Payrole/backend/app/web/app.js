// Payroll & Finance Clearance Simulator - demo console. All data comes from backend APIs; nothing is fabricated here.
"use strict";
const $ = (s) => document.querySelector(s);
let ME = null;

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function csrf() {
  const m = document.cookie.match(/(?:^|; )paysim_csrf=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}
async function api(path, opts = {}) {
  const o = { method: opts.method || "GET", headers: { "Content-Type": "application/json" }, credentials: "same-origin" };
  if (o.method !== "GET") {
    o.headers["X-CSRF-Token"] = csrf();
    o.headers["Idempotency-Key"] = crypto.randomUUID();
    o.body = JSON.stringify(opts.body || {});
  }
  const r = await fetch(path, o);
  let data = null;
  try { data = await r.json(); } catch (_) { data = null; }
  if (!r.ok) {
    const msg = data && (data.message_code ? `${data.message_code}: ${data.detail}` : JSON.stringify(data));
    throw new Error(`${r.status} ${msg}`);
  }
  return data;
}
function badge(s) {
  if (s === null || s === undefined || s === "") return '<span class="mute">-</span>';
  const v = String(s);
  let cls = "";
  if (/COMPLETED|APPROVED|CLEARED|RESOLVED|WAIVED|APPLIED|VERIFIED|PASS|CONFIRMED|ACTIVE_OK|SETTLED|SUCCESS/.test(v)) cls = "ok";
  else if (/REJECTED|FAILED|FAIL|EXCEPTION|UNKNOWN|CANCELLED|RESCINDED|ERROR|INVALID|DENIED/.test(v)) cls = "bad";
  else if (/PENDING|AWAITING|PROPOSED|SUBMITTED|OPEN|HOLD|INFO|REVIEW|IN_PROGRESS|REQUIRES/.test(v)) cls = "warn";
  else if (/PROCESSING|ACCEPTED|INITIATED|PARTIAL/.test(v)) cls = "info";
  return `<span class="b ${cls}">${esc(v)}</span>`;
}
function table(cols, rows, onclick) {
  if (!rows.length) return '<p class="mute">No records.</p>';
  const head = cols.map((c) => `<th>${esc(c[0])}</th>`).join("");
  const body = rows.map((r, i) => `<tr class="${onclick ? "click" : ""}" data-i="${i}">${cols.map((c) => `<td>${c[1](r)}</td>`).join("")}</tr>`).join("");
  setTimeout(() => {
    if (onclick) document.querySelectorAll("tr.click").forEach((tr) => tr.addEventListener("click", () => onclick(rows[+tr.dataset.i])));
  });
  return `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}
function flash(msg, bad) {
  const f = $("#flash");
  f.textContent = msg;
  f.style.color = bad ? "var(--bad)" : "var(--ok)";
  setTimeout(() => (f.textContent = ""), 6000);
}
async function act(fn, okMsg, reload) {
  try { await fn(); flash(okMsg); if (reload) await reload(); } catch (e) { flash(e.message, true); }
}

const SCREENS = [
  ["dashboard", "Dashboard", dashboard], ["employees", "Employees", employees], ["cases", "Clearance cases", cases],
  ["approvals", "Approval inbox", approvals], ["obligations", "Financial obligations", obligations],
  ["finalpay", "Final pay", finalPay], ["external", "External processing", external], ["callbacks", "Callback history", callbacks],
  ["audit", "Audit log", auditLog], ["scenarios", "Scenario management", scenarios],
];

function route() {
  const [name, arg] = (location.hash.slice(1) || "dashboard").split("/");
  document.querySelectorAll("nav a").forEach((a) => a.classList.toggle("on", a.dataset.s === name));
  if (name === "case") return caseDetail(decodeURIComponent(arg));
  if (name === "employee") return employeeDetail(decodeURIComponent(arg));
  if (name === "finalpay" && arg) { $("#title").textContent = "Final pay"; return finalPay(decodeURIComponent(arg)); }
  const s = SCREENS.find((x) => x[0] === name) || SCREENS[0];
  $("#title").textContent = s[1];
  s[2]().catch((e) => ($("#view").innerHTML = `<p class="err">${esc(e.message)}</p>`));
}

// SupportFlo Demo V1: "Final pay" screen for browser automation (stable element ids, fp*). Submits the simulated
// final-pay request through the existing service; no money moves and no payroll is calculated.
async function finalPay(preset) {
  $("#view").innerHTML = `<p class="mute">Search an employee, check the pending amount and submit the final pay. Amounts are synthetic references.</p>
  <div class="filters"><input id="fpEmployeeId" placeholder="Employee ID, e.g. EMP-10482" value="${esc(preset || "")}">
  <button id="fpSearch">Search</button></div><div id="fpResult"></div>`;
  const load = async () => {
    const id = $("#fpEmployeeId").value.trim();
    if (!id) return;
    const box = $("#fpResult");
    try {
      const d = await api(`/v1/finance/workers/${encodeURIComponent(id)}/final-pay-summary`);
      box.innerHTML = `<div class="card kv" id="fpCard" data-worker="${esc(d.worker_id)}">
        <div>Employee</div><div id="fpEmployeeName">${esc(d.display_name)} (${esc(d.worker_id)})</div>
        <div>Employment</div><div>${esc(d.employment_id)}</div>
        <div>Clearance</div><div>${esc(d.clearance_id || "-")} ${badge(d.clearance_status)}</div>
        <div>Final payment status</div><div id="fpPaymentStatus" data-value="${esc(d.final_payment_status)}">${badge(d.final_payment_status)} <span class="mute">${esc(d.payment_stage)}</span></div>
        <div>Pending amount</div><div><span id="fpPendingAmount" data-value="${d.pending_amount}">${d.pending_amount.toFixed(2)}</span> <span id="fpCurrency">${esc(d.currency)}</span>
          <div class="mute">${esc(d.amount_basis)}</div></div>
        <div>Recoveries (loans / advances / dues)</div><div><span id="fpRecoverableAmount" data-value="${d.recoverable_amount}">${(d.recoverable_amount ?? 0).toFixed(2)}</span>
          <span class="mute">${(d.recoverable_items || []).map((i) => `${esc(i.obligation_ref)} ${esc(i.obligation_type)} ${esc(i.amount)}`).join(", ")}</span>
          <div class="mute">Net of recoveries: ${(d.net_settlement_amount ?? 0).toFixed(2)} (negative = due from employee)</div></div>
        <div>Payment transaction ID</div><div id="fpTxnId">${esc(d.payment_transaction_id || "")}</div>
        <div>Processing</div><div>${badge(d.processing_status)}</div></div>
        ${d.payable_items.length ? `<h2>${d.final_payment_status === "PAID" ? "Payable items (settled by the final payment)" : "Payable items"}</h2>` + table([["Item", (r) => esc(r.obligation_ref)], ["Description", (r) => esc(r.description)],
          ["Amount", (r) => esc(r.amount)]], d.payable_items) : ""}
        <p><button id="fpPayButton" ${d.can_submit_final_pay ? "" : "disabled"}>Pay Remaining Amount</button>
        <span id="fpMessage" class="${d.blocked_reason ? "err" : d.final_payment_status === "PAID" ? "fp-ok" : "mute"}">${esc(d.blocked_reason
          || (d.final_payment_status === "PAID" ? `Final payment completed and verified (transaction ${d.payment_transaction_id || "-"}). Nothing left to pay.`
          : !d.can_submit_final_pay && d.payment_stage ? `Final pay not available: ${d.payment_stage}` : ""))}</span></p>`;
      if (d.final_payment_status === "PAID") $("#fpResult").querySelectorAll("table tbody tr").forEach((tr) => tr.classList.add("settled"));
      $("#fpPayButton").addEventListener("click", async () => {
        $("#fpPayButton").disabled = true;
        try {
          const r = await api(`/v1/finance/clearances/${encodeURIComponent(d.clearance_id)}/final-pay`, { method: "POST", body: {} });
          await load();
          $("#fpMessage").className = "fp-ok";
          $("#fpMessage").textContent = `Final pay submitted: ${r.status} (${r.message_code}). Transaction ${r.operation_id}.`;
        } catch (e) {
          $("#fpMessage").className = "err";
          $("#fpMessage").textContent = e.message;
          $("#fpPayButton").disabled = false;
        }
      });
    } catch (e) { box.innerHTML = `<p class="err" id="fpMessage">${esc(e.message)}</p>`; }
  };
  $("#fpSearch").addEventListener("click", load);
  $("#fpEmployeeId").addEventListener("keydown", (e) => { if (e.key === "Enter") load(); });
  if (preset) await load();
}

async function dashboard() {
  const [st, pa, ob, fd] = await Promise.all(["settlement-status", "pending-approvals", "outstanding-obligations", "failed-delayed"]
    .map((n) => api(`/v1/finance/reports/${n}`)));
  const c = st.counts_by_status;
  const kpi = (label, v) => `<div class="kpi"><b>${v}</b><span>${esc(label)}</span></div>`;
  $("#view").innerHTML = `<div class="grid">${kpi("Clearance cases", st.clearances.length)}${kpi("Completed (verified)", c.COMPLETED || 0)}
    ${kpi("Pending approvals", pa.count)}${kpi("Outstanding obligations", ob.count)}${kpi("Failed / delayed / on hold", fd.count)}</div>
    <h2>Cases by status</h2><div class="card">${Object.entries(c).map(([k, v]) => `${badge(k)} ${v}`).join(" &nbsp; ") || '<span class="mute">No cases yet - initiate one via the API (AutomationEdge / Postman).</span>'}</div>
    <h2>Needs attention</h2>${table([["Clearance", (r) => esc(r.clearance_id)], ["Worker", (r) => esc(r.worker_id)], ["Employment", (r) => esc(r.employment_id)],
      ["Status", (r) => badge(r.status)], ["Reason", (r) => badge(r.reason)]], fd.clearances, (r) => (location.hash = `case/${r.clearance_id}`))}`;
}

async function employees() {
  const d = await api("/_ui/workers");
  $("#view").innerHTML = `<div class="filters"><input id="q" placeholder="Search worker / employment / country"></div><div id="tbl"></div>`;
  const draw = () => {
    const q = $("#q").value.toLowerCase();
    const rows = d.items.flatMap((w) => w.employments.map((e) => ({ w, e }))).filter((x) => JSON.stringify(x).toLowerCase().includes(q));
    $("#tbl").innerHTML = table([["Worker", (r) => esc(r.w.worker_id)], ["Name (synthetic)", (r) => esc(r.w.display_name)], ["Employment", (r) => esc(r.e.employment_id)],
      ["Country", (r) => esc(r.e.country)], ["Payroll profile", (r) => esc(r.e.payroll_profile || "NOT CONFIGURED")], ["Employment status", (r) => badge(r.e.status)],
      ["Termination", (r) => r.e.terminations.map((t) => `${esc(t.termination_ref)} v${t.version} ${badge(t.status)}`).join("<br>") || '<span class="mute">none</span>']],
      rows, (r) => (location.hash = `employee/${r.e.employment_id}`));
  };
  $("#q").addEventListener("input", draw);
  draw();
}

async function employeeDetail(empId) {
  $("#title").textContent = `Employee payroll details - ${empId}`;
  const e = await api(`/v1/finance/employments/${encodeURIComponent(empId)}`);
  const cs = await api(`/v1/finance/clearances?employment_id=${encodeURIComponent(empId)}`);
  const p = e.payroll_profile_detail;
  $("#view").innerHTML = `<div class="card kv"><div>Worker</div><div>${esc(e.worker_id)}</div><div>Employment</div><div>${esc(e.employment_id)} ${badge(e.status)}</div>
    <div>Country / pay group</div><div>${esc(e.country)} / ${esc(e.pay_group)} (${esc(e.currency)})</div>
    <div>Current period</div><div>${esc(e.current_period.start)} to ${esc(e.current_period.end)}</div>
    <div>Payroll profile</div><div>${p ? `${esc(p.code)} - ${badge(p.payroll_model)} - final pay: ${esc(p.final_pay_modes.join(", "))}<br><span class="mute">${esc(p.notes)}</span>` : badge("NOT CONFIGURED")}</div></div>
    <h2>Terminations (authoritative HR feed)</h2>${table([["Ref", (t) => esc(t.termination_ref)], ["Authority", (t) => esc(t.authority_ref)], ["Version", (t) => t.version],
      ["Status", (t) => badge(t.status)], ["Type", (t) => esc(t.termination_type)], ["Termination date", (t) => esc(t.termination_date)], ["Pay-through", (t) => esc(t.pay_through_date)]], e.terminations)}
    <h2>Clearance cases</h2>${table([["Clearance", (r) => esc(r.clearance_id)], ["Status", (r) => badge(r.status)], ["Finance state", (r) => badge(r.finance_state)]],
      cs.items, (r) => (location.hash = `case/${r.clearance_id}`))}`;
}

async function cases() {
  $("#view").innerHTML = `<div class="filters"><select id="fs"><option value="">All statuses</option>${["INITIATED", "AWAITING_PAYROLL_REVIEW", "AWAITING_FINANCE_APPROVAL",
    "AWAITING_HR_APPROVAL", "APPROVED", "PROCESSING", "AWAITING_EXTERNAL_PAYROLL_RESULT", "AWAITING_SETTLEMENT_COMPLETION", "COMPLETED", "REJECTED", "ON_HOLD",
    "FAILED", "CANCELLED"].map((s) => `<option>${s}</option>`).join("")}</select><input id="fw" placeholder="Worker ID"></div><div id="tbl"></div>`;
  const draw = async () => {
    const qs = new URLSearchParams({ page_size: "100" });
    if ($("#fs").value) qs.set("status", $("#fs").value);
    if ($("#fw").value) qs.set("worker_id", $("#fw").value.trim());
    const d = await api(`/v1/finance/clearances?${qs}`);
    $("#tbl").innerHTML = table([["Clearance", (r) => esc(r.clearance_id)], ["Worker", (r) => esc(r.worker_id)], ["Employment", (r) => esc(r.employment_id)],
      ["Profile", (r) => esc(r.payroll_profile)], ["Status", (r) => badge(r.status)], ["Finance", (r) => badge(r.finance_state)], ["Hold", (r) => badge(r.hold_reason)],
      ["Updated", (r) => esc(r.updated_at.slice(0, 19))]], d.items, (r) => (location.hash = `case/${r.clearance_id}`));
  };
  $("#fs").addEventListener("change", draw);
  $("#fw").addEventListener("change", draw);
  await draw();
}

async function caseDetail(cid, tab = "overview") {
  $("#title").textContent = `Clearance ${cid}`;
  const c = await api(`/v1/finance/clearances/${cid}`);
  const tabs = ["overview", "payroll inputs", "obligations", "approvals", "settlement", "callbacks", "audit", "report"];
  const head = `<div class="card kv"><div>Worker / employment</div><div>${esc(c.worker_id)} / ${esc(c.employment_id)} (${esc(c.country)})</div>
    <div>Status</div><div>${badge(c.status)} ${badge(c.finance_state)} ${c.hold_reason ? badge(c.hold_reason) : ""}</div>
    <div>Termination</div><div>${esc(c.termination_ref)} v${c.termination_version} (current v${c.current_termination_version}) ${badge(c.termination_status)} - date ${esc(c.termination_date)}, pay-through ${esc(c.pay_through_date)}</div>
    <div>Payroll profile</div><div>${esc(c.payroll_profile)} ${badge(c.payroll_model)}</div><div>Next actions</div><div>${c.next_actions.map(badge).join(" ") || "-"}</div>
    <div>Settlement ref</div><div>${esc(c.settlement_reference || "-")}</div></div>
    <div class="tabs">${tabs.map((t) => `<a href="#" data-t="${t}" class="${t === tab ? "on" : ""}">${t}</a>`).join("")}</div><div id="tabv"></div>`;
  $("#view").innerHTML = head;
  document.querySelectorAll(".tabs a").forEach((a) => a.addEventListener("click", (ev) => { ev.preventDefault(); caseDetail(cid, a.dataset.t); }));
  const tv = $("#tabv");
  const reload = () => caseDetail(cid, tab);
  if (tab === "overview") {
    tv.innerHTML = `<div class="card">${c.approvals.map((a) => `${esc(a.approval_type)} ${badge(a.status)} (rev ${a.revision})`).join("<br>")}
      <p>Mandatory obligations unresolved: <b>${c.obligations.mandatory_unresolved}</b> / ${c.obligations.total}</p>
      <p>Residual actions: ${c.residual_actions.map(esc).join("<br>") || "none"}</p>
      <button id="vf">Run independent verification</button> <span class="mute">Verification reads back each source; it never trusts a callback alone.</span></div>`;
    $("#vf").addEventListener("click", () => act(() => api(`/v1/finance/clearances/${cid}/verify`, { method: "POST" }), "Verification recorded", reload));
  } else if (tab === "payroll inputs") {
    const d = await api(`/v1/finance/clearances/${cid}/payroll-inputs`);
    tv.innerHTML = (d.note ? `<p class="err">${esc(d.note)}</p>` : "") + table([["Input", (r) => esc(r.input_ref)], ["Source", (r) => badge(r.source)], ["Type", (r) => esc(r.input_type)],
      ["Component", (r) => esc(r.pay_component)], ["Amount (synthetic)", (r) => `${esc(r.amount)} ${esc(r.currency)}`], ["Start", (r) => esc(r.start_date)], ["End", (r) => esc(r.end_date || "-")],
      ["Input status", (r) => badge(r.status)], ["End request", (r) => r.end_request ? `${badge(r.end_request.status)} → ${esc(r.end_request.proposed_end_date)}<br><span class="mute">${esc(r.end_request.handling)}</span>` : `<span class="mute">${esc(r.not_ended_reason)}</span>`]], d.items);
  } else if (tab === "obligations") {
    const d = await api(`/v1/finance/clearances/${cid}/obligations`);
    tv.innerHTML = obligationTable(d.items);
    bindObligationActions(reload);
  } else if (tab === "approvals") {
    const d = await api(`/v1/finance/approvals?clearance_id=${cid}&status=ALL`);
    tv.innerHTML = approvalTable(d.items);
    bindApprovalActions(reload);
  } else if (tab === "settlement") {
    const d = await api(`/v1/finance/clearances/${cid}/final-pay`);
    tv.innerHTML = d.history.length ? d.history.map((p) => `<div class="card kv"><div>Operation</div><div>${esc(p.operation_id)} ${badge(p.status)}</div><div>Mode</div><div>${badge(p.mode)} (native calculation: ${p.is_native_workday_calculation})</div>
      <div>Completion source</div><div>${esc(p.completion_source)}</div><div>External ref</div><div>${esc(p.external_reference || "-")}</div><div>Result / settlement</div><div>${esc(p.result_reference || "-")} / ${esc(p.settlement_reference || "-")}</div>
      <div>Pay result</div><div>${p.pay_result ? `${badge(p.pay_result.status)} gross ${p.pay_result.gross_amount} net ${p.pay_result.net_amount} ${esc(p.pay_result.currency)} <span class="mute">(${esc(p.pay_result.amount_basis)})</span>` : "-"}</div>
      <div>Failure</div><div>${esc(p.failure_reason || "-")}</div></div>`).join("") : '<p class="mute">No payroll processing initiated.</p>';
  } else if (tab === "callbacks") {
    const d = await api(`/v1/finance/clearances/${cid}/callbacks`);
    const o = await api(`/v1/finance/clearances/${cid}/outbound-webhooks`);
    tv.innerHTML = `<h2>Inbound settlement callbacks</h2>${callbackTable(d.items)}<h2>Outbound completion webhooks</h2>
      <p class="mute">callback_url: ${esc(o.callback_url || "none registered")}</p>${outboundTable(o.items)}`;
  } else if (tab === "audit") {
    const d = await api(`/v1/finance/clearances/${cid}/audit`);
    tv.innerHTML = auditTable(d.items);
  } else if (tab === "report") {
    const d = await api(`/v1/finance/clearances/${cid}/report`);
    tv.innerHTML = `<div class="card">Overall: ${badge(d.overall_clearance_status)} ${d.final_report ? badge("FINAL") : `<span class="err">${esc(d.final_report_note)}</span>`}
      <p>Unresolved: ${d.unresolved_items.map(esc).join(", ") || "none"}</p></div><pre>${esc(JSON.stringify(d, null, 2))}</pre>`;
  }
}

function approvalTable(items) {
  return table([["Approval", (r) => esc(r.approval_id)], ["Clearance", (r) => `<a href="#case/${esc(r.clearance_id)}">${esc(r.clearance_id)}</a>`], ["Worker", (r) => esc(r.worker_id)],
    ["Type", (r) => esc(r.approval_type)], ["Role", (r) => esc(r.required_role)], ["Status", (r) => badge(r.status)], ["Rev", (r) => r.revision],
    ["Step", (r) => `<span class="mute">${esc(r.workday_step)}</span>`], ["Last decision", (r) => r.last_decision ? `${esc(r.last_decision.decision)} by ${esc(r.last_decision.actor_id)}<br><span class="mute">${esc(r.last_decision.comment)}</span>` : "-"],
    ["Action", (r) => r.status === "PENDING" && ME.roles.includes(r.required_role)
      ? `<input data-c="${esc(r.approval_id)}" placeholder="comment"> <button data-a="${esc(r.approval_id)}" data-d="APPROVE">Approve</button> <button class="danger" data-a="${esc(r.approval_id)}" data-d="REJECT">Reject</button> <button class="sec" data-a="${esc(r.approval_id)}" data-d="REQUEST_INFO">Request info</button>`
      : '<span class="mute">-</span>']], items);
}
function bindApprovalActions(reload) {
  setTimeout(() => document.querySelectorAll("button[data-a]").forEach((b) => b.addEventListener("click", (ev) => {
    ev.stopPropagation();
    const id = b.dataset.a;
    const comment = document.querySelector(`input[data-c="${id}"]`).value;
    act(() => api(`/v1/finance/approvals/${id}/decision`, { method: "POST", body: { decision: b.dataset.d, comment: comment || undefined } }), `${b.dataset.d} recorded`, reload);
  })));
}
async function approvals() {
  const d = await api(`/v1/finance/approvals?status=PENDING&page_size=100`);
  const info = await api(`/v1/finance/approvals?status=INFO_REQUESTED&page_size=100`);
  $("#view").innerHTML = `<p class="mute">Signed in as ${esc(ME.reviewer_id)} (${esc(ME.roles.join(", "))}). You can act only on approvals requiring your role; decisions are attributed to you.</p>
    ${approvalTable(d.items.concat(info.items))}`;
  bindApprovalActions(approvals);
}

function obligationTable(items) {
  const fin = ME.roles.includes("FINANCE_APPROVER");
  return table([["Obligation", (r) => esc(r.obligation_ref)], ["Employment", (r) => esc(r.employment_id || "")], ["Type", (r) => esc(r.obligation_type)],
    ["Direction", (r) => esc(r.direction)], ["Amount", (r) => r.amount === null ? '<span class="mute">reference only</span>' : `${r.amount} ${esc(r.currency)} <span class="mute">(${esc(r.amount_basis)})</span>`],
    ["Status", (r) => badge(r.status)], ["Reviewer", (r) => esc(r.assigned_reviewer || "-")], ["Resolution", (r) => r.resolution_type ? `${esc(r.resolution_type)} ${esc(r.resolution_ref || "")}` : "-"],
    ["Action", (r) => fin && ["OPEN", "UNDER_REVIEW"].includes(r.status)
      ? `<select data-rt="${esc(r.obligation_ref)}"><option>SETTLED_SEPARATELY</option><option>RECOVERED_IN_FINAL_PAY</option><option>PAID_IN_FINAL_PAY</option><option>CONFIRMED_REFERENCE</option><option>WAIVED</option></select>
         <input data-rr="${esc(r.obligation_ref)}" placeholder="evidence ref / comment"> <button data-o="${esc(r.obligation_ref)}">Resolve</button>`
      : '<span class="mute">-</span>']], items);
}
function bindObligationActions(reload) {
  setTimeout(() => document.querySelectorAll("button[data-o]").forEach((b) => b.addEventListener("click", (ev) => {
    ev.stopPropagation();
    const ref = b.dataset.o;
    const rt = document.querySelector(`select[data-rt="${ref}"]`).value;
    const val = document.querySelector(`input[data-rr="${ref}"]`).value;
    const body = { resolution_type: rt };
    if (rt === "WAIVED") body.comment = val; else body.resolution_ref = val;
    act(() => api(`/v1/finance/obligations/${ref}/resolve`, { method: "POST", body }), `${ref} resolved`, reload);
  })));
}
async function obligations() {
  const d = await api("/v1/finance/reports/outstanding-obligations");
  $("#view").innerHTML = `<p class="mute">Outstanding (OPEN / UNDER_REVIEW) clearance items. Amounts are synthetic or externally supplied references - never calculated.</p>${obligationTable(d.obligations)}`;
  bindObligationActions(obligations);
}

async function external() {
  const d = await api("/_ui/provider-jobs");
  $("#view").innerHTML = `<p class="mute">Records held by the simulated external payroll partner (partner-side truth used for independent read-back).</p>` +
    table([["Job", (r) => esc(r.job_ref)], ["Provider", (r) => esc(r.provider)], ["Operation", (r) => esc(r.operation_id)], ["Employment", (r) => esc(r.employment_id)],
      ["Status", (r) => badge(r.status)], ["Result ref", (r) => esc(r.result_reference || "-")], ["Settlement ref", (r) => esc(r.settlement_reference || "-")],
      ["Failure", (r) => esc(r.failure_reason || "-")], ["Updated", (r) => esc(r.updated_at.slice(0, 19))]], d.items);
}
function callbackTable(items) {
  return table([["Event", (r) => esc(r.event_id)], ["Clearance", (r) => esc(r.clearance_id || "")], ["Source", (r) => esc(r.source)], ["Operation", (r) => esc(r.operation_id)],
    ["State", (r) => badge(r.state)], ["Version", (r) => r.event_version], ["Outcome", (r) => badge(r.outcome)], ["Reason", (r) => `<span class="mute">${esc(r.reason)}</span>`],
    ["Received", (r) => esc(r.received_at.slice(0, 19))]], items);
}
async function callbacks() {
  const d = await api("/_ui/callbacks");
  $("#view").innerHTML = `<h2>Accepted / recorded callbacks</h2>${callbackTable(d.items)}<h2>Rejected callbacks</h2>` +
    table([["Event", (r) => esc(r.event_id || "-")], ["Source", (r) => esc(r.source || "-")], ["Reason", (r) => badge(r.reason_code)], ["Detail", (r) => esc(r.detail)],
      ["Received", (r) => esc(r.received_at.slice(0, 19))]], d.rejected) +
    `<h2>Outbound completion webhooks</h2><p class="mute">Notifications sent to the callback_url given at initiate. Delivery never changes case state; polling the clearance stays the source of truth.</p>` +
    outboundTable(d.outbound || []);
}
function outboundTable(items) {
  return table([["Event", (r) => esc(r.event_id)], ["Clearance", (r) => `<a href="#case/${esc(r.clearance_id)}">${esc(r.clearance_id)}</a>`], ["SupportFlo case", (r) => esc(r.supportflo_case_id || "-")],
    ["State", (r) => badge(r.state)], ["Version", (r) => r.event_version], ["Delivery", (r) => badge(r.delivery_status)], ["Signature", (r) => esc(r.signature_status)],
    ["Attempts", (r) => r.attempt_log.map((a) => `#${a.attempt_no} ${badge(a.outcome)} ${esc(a.http_status ?? "")}${a.fault_mode ? ` <span class="mute">fault ${esc(a.fault_mode)}</span>` : ""}`).join("<br>") || "-"],
    ["URL", (r) => `<span class="mute">${esc(r.callback_url)}</span>`], ["Created", (r) => esc((r.created_at || "").slice(0, 19))]], items);
}
function auditTable(items) {
  return table([["#", (r) => r.seq], ["Time", (r) => esc(r.created_at.slice(0, 19))], ["Actor", (r) => `${esc(r.actor)} <span class="mute">${esc(r.actor_type)}</span>`],
    ["Action", (r) => esc(r.action)], ["Case", (r) => esc(r.clearance_id || "")], ["SupportFlo case", (r) => esc(r.supportflo_case_id || "")], ["Target", (r) => esc(r.target_ref || "")],
    ["State", (r) => r.prev_state || r.new_state ? `${esc(r.prev_state || "")} → ${esc(r.new_state || "")}` : ""], ["Result", (r) => badge(r.result)],
    ["Error", (r) => esc(r.error_code || "")], ["Correlation", (r) => `<span class="mute">${esc(r.correlation_id)}</span>`]], items);
}
async function auditLog() {
  let d = await api("/_ui/audit?limit=300");
  $("#view").innerHTML = `<div class="filters"><input id="q" placeholder="Filter (action, actor, case, error)">
    <input id="sfc" placeholder="SupportFlo case id (server filter)"><button id="sfcGo" class="sec">Apply</button></div><div id="tbl"></div>`;
  const draw = () => {
    const q = $("#q").value.toLowerCase();
    $("#tbl").innerHTML = auditTable(d.items.filter((r) => JSON.stringify(r).toLowerCase().includes(q)));
  };
  const refetch = async () => {
    const sfc = $("#sfc").value.trim();
    d = await api(`/_ui/audit?limit=1000${sfc ? `&supportflo_case_id=${encodeURIComponent(sfc)}` : ""}`);
    draw();
  };
  $("#q").addEventListener("input", draw);
  $("#sfcGo").addEventListener("click", () => refetch().catch((e) => flash(e.message, true)));
  $("#sfc").addEventListener("keydown", (e) => { if (e.key === "Enter") refetch().catch((er) => flash(er.message, true)); });
  draw();
}

async function scenarios() {
  if (!ME.is_admin) {
    $("#view").innerHTML = '<p class="mute">Scenario management requires the SIM-ADMIN reviewer (separate admin plane).</p>';
    return;
  }
  const s = await api("/_admin/scenarios");
  const f = await api("/_admin/faults");
  $("#view").innerHTML = `<div class="card">Current scenario: ${badge(s.current)} &middot; demo base date ${esc(s.demo_base_date)} &middot; logical now ${esc(ME.logical_now.slice(0, 19))}
      <p><button id="reset" class="danger">Reset to baseline</button> <button id="adv" class="sec">Advance demo clock +1 day</button> <button id="clk" class="sec">Reset clock</button></p></div>
    <h2>Scenarios</h2>${table([["ID", (r) => esc(r.id)], ["Title", (r) => esc(r.title)], ["Worker / employment", (r) => `${esc(r.worker_id)} / ${esc(r.employment_id)}`],
      ["Faults", (r) => r.faults.map((x) => `${esc(x.operation)}:${esc(x.mode)}`).join("<br>") || "-"], ["", (r) => `<button data-sc="${esc(r.id)}">Load</button>`]], s.items)}
    <h2>Fault injection</h2><div class="filters"><select id="fop"><option>provider.submit</option><option>provider.list_inputs</option><option>provider.get_status</option><option>provider.cancel</option>
      <option>clearance.initiate</option><option>final_pay.submit</option><option>webhook.outbound</option></select>
      <input id="fmode" placeholder="mode e.g. TIMEOUT_AFTER_ACCEPT / HTTP_503 / HTTP_429 / DROP / DUPLICATE"><input id="fref" placeholder="employment_id / clearance_id / SupportFlo case (optional)"><button id="fadd">Add fault</button> <button id="fclr" class="sec">Clear faults</button></div>
    ${table([["Operation", (r) => esc(r.operation)], ["Mode", (r) => esc(r.mode)], ["Match", (r) => esc(r.match_ref || "*")], ["Remaining", (r) => r.remaining], ["Fired", (r) => r.fired]], f.items)}
    <h2>Advance payroll source of truth</h2><p class="mute">Updates the partner job or native settlement record, then (optionally) delivers the signed callback through the authenticated callback path.</p>
    <div class="filters"><input id="aop" placeholder="operation_id (FPO-...)"><select id="ast"><option>COMPLETED</option><option>PROCESSING</option><option>FAILED</option></select>
      <label><input type="checkbox" id="adl" checked> deliver callback</label><button id="ago">Advance</button></div><pre id="aout" class="hidden"></pre>`;
  const reload = scenarios;
  document.querySelectorAll("button[data-sc]").forEach((b) => b.addEventListener("click", () => {
    if (confirm(`Load ${b.dataset.sc}? This resets all simulator business data (audit log is kept).`))
      act(() => api(`/_admin/scenarios/${b.dataset.sc}/load`, { method: "POST" }), `${b.dataset.sc} loaded`, reload);
  }));
  $("#reset").addEventListener("click", () => confirm("Reset to baseline?") && act(() => api("/_admin/reset", { method: "POST" }), "Reset", reload));
  $("#adv").addEventListener("click", () => act(() => api("/_admin/clock", { method: "POST", body: { advance_seconds: 86400 } }), "Clock advanced", loadMe));
  $("#clk").addEventListener("click", () => act(() => api("/_admin/clock", { method: "POST", body: { reset: true } }), "Clock reset", loadMe));
  $("#fadd").addEventListener("click", () => act(() => api("/_admin/faults", { method: "POST", body: { operation: $("#fop").value, mode: $("#fmode").value.trim(), match_ref: $("#fref").value.trim() || null } }), "Fault added", reload));
  $("#fclr").addEventListener("click", () => act(() => api("/_admin/faults", { method: "DELETE" }), "Faults cleared", reload));
  $("#ago").addEventListener("click", () => act(async () => {
    const out = await api(`/_admin/processing/${$("#aop").value.trim()}/advance`, { method: "POST", body: { state: $("#ast").value, deliver_callback: $("#adl").checked } });
    $("#aout").classList.remove("hidden");
    $("#aout").textContent = JSON.stringify(out, null, 2);
  }, "Advanced"));
}

async function loadMe() {
  ME = await api("/_ui/me");
  $("#who").innerHTML = `${esc(ME.display_name)} &middot; ${esc(ME.tenant)} <button class="sec" id="lo">Sign out</button>`;
  $("#lo").addEventListener("click", async () => { await api("/_ui/auth/logout", { method: "POST" }); location.reload(); });
}

async function boot() {
  $("#nav").innerHTML = SCREENS.map((s) => `<a href="#${s[0]}" data-s="${s[0]}">${s[1]}</a>`).join("");
  try {
    await loadMe();
    $("#app").classList.remove("hidden");
    window.addEventListener("hashchange", route);
    route();
  } catch (_) {
    $("#login").classList.remove("hidden");
  }
}
$("#lg-btn").addEventListener("click", async () => {
  try {
    await api("/_ui/auth/login", { method: "POST", body: { tenant: $("#lg-tenant").value, reviewer_id: $("#lg-reviewer").value, password: $("#lg-pass").value } });
    location.reload();
  } catch (e) { $("#lg-err").textContent = e.message; }
});
boot();
