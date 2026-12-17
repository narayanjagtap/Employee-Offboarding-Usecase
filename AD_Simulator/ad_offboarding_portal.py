r"""
Portal fragments for the SupportFlo offboarding views. They are injected into the
existing portal page (ad_rest_server.PORTAL_HTML) by
ad_offboarding_routes.inject_offboarding_portal. The page goes through Jinja's
render_template_string, so these fragments must not contain Jinja delimiters
(double curly braces, curly-percent or curly-hash).

Hash routes:
  #directory            existing Help Desk view (also the default with no hash)
  #offboarding          offboarding accounts for the focus worker (contoso.sim)
  #user/<sam>           offboarding view focused on one account (detail panel)
  #audit                audit trail (all cases)
  #audit/<case_id>      audit trail pre-filtered to one case
  #faults               fault-injection panel
"""

OFFBOARDING_STYLE = r"""
    /* ===== SupportFlo offboarding views ===== */
    .view-tabs { display: flex; gap: 8px; margin-bottom: 22px; flex-wrap: wrap; }
    .view-tab {
      background: rgba(255,255,255,0.05); border: 1px solid var(--card-border); color: var(--text-muted);
      padding: 9px 16px; border-radius: 10px; font-size: 13px; font-weight: 600; cursor: pointer;
      text-decoration: none; transition: all 0.2s;
    }
    .view-tab:hover { color: #fff; background: rgba(255,255,255,0.1); }
    .view-tab.active { background: rgba(139, 92, 246, 0.22); border-color: var(--accent); color: #c4b5fd; }
    .ob-hidden { display: none !important; }
    .ob-card {
      background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 16px;
      padding: 18px 20px; margin-bottom: 18px; box-shadow: 0 10px 30px rgba(0,0,0,0.35);
    }
    .ob-card h2 { font-size: 16px; margin-bottom: 4px; }
    .ob-sub { font-size: 12px; color: var(--text-muted); }
    .ob-ctx { display: flex; gap: 14px; flex-wrap: wrap; align-items: flex-end; margin-top: 14px; }
    .ob-field { display: flex; flex-direction: column; gap: 6px; min-width: 170px; }
    .ob-field label { font-size: 11px; color: var(--text-muted); font-weight: 600; text-transform: uppercase; letter-spacing: .5px; }
    .ob-input {
      background: rgba(15, 23, 42, 0.85); border: 1px solid var(--card-border); color: var(--text);
      padding: 9px 12px; border-radius: 8px; font-size: 13px; font-family: var(--font-mono); outline: none;
    }
    .ob-input:focus { border-color: var(--primary); }
    .ob-input option { background: #1e293b; }
    .ob-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }
    .ob-stat { background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 14px; padding: 14px 18px; }
    .ob-stat .k { font-size: 11px; color: var(--text-muted); text-transform: uppercase; letter-spacing: .5px; font-weight: 600; }
    .ob-stat .v { font-size: 26px; font-weight: 800; margin-top: 4px; }
    .badge-type { font-family: var(--font-mono); }
    .badge-primary { background: rgba(59,130,246,0.18); color: #93c5fd; border: 1px solid rgba(59,130,246,0.4); }
    .badge-admin { background: rgba(239,68,68,0.16); color: #fca5a5; border: 1px solid rgba(239,68,68,0.4); }
    .badge-standard { background: rgba(148,163,184,0.15); color: #cbd5e1; border: 1px solid rgba(148,163,184,0.35); }
    .badge-match { background: rgba(139,92,246,0.18); color: #c4b5fd; border: 1px solid rgba(139,92,246,0.4); }
    .badge-decoy { background: rgba(245,158,11,0.18); color: #fbbf24; border: 1px solid rgba(245,158,11,0.5); }
    .badge-enabled { background: rgba(16,185,129,0.2); color: #34d399; border: 1px solid rgba(16,185,129,0.4); }
    .badge-disabledx { background: rgba(239,68,68,0.18); color: #fca5a5; border: 1px solid rgba(239,68,68,0.45); }
    tr.ob-decoy td { background: rgba(245,158,11,0.07); }
    tr.ob-decoy td:first-child { box-shadow: inset 4px 0 0 #f59e0b; }
    tr.ob-match td:first-child { box-shadow: inset 4px 0 0 #8b5cf6; }
    .grp-chip {
      display: inline-block; margin: 2px 4px 2px 0; padding: 2px 8px; border-radius: 6px; font-size: 11px;
      background: rgba(255,255,255,0.06); color: #cbd5e1; font-family: var(--font-mono);
    }
    .grp-chip.primary { border: 1px dashed rgba(148,163,184,0.6); color: #94a3b8; }
    .ob-mono { font-family: var(--font-mono); font-size: 11.5px; color: #cbd5e1; word-break: break-word; }
    .ob-desc { font-size: 12px; color: #cbd5e1; max-width: 260px; }
    .btn-ob-disable { background: rgba(239,68,68,0.2); color: #f87171; border: 1px solid rgba(239,68,68,0.35); }
    .btn-ob-disable:hover { background: rgba(239,68,68,0.35); }
    .btn-ob-groups { background: rgba(245,158,11,0.18); color: #fbbf24; border: 1px solid rgba(245,158,11,0.35); }
    .btn-ob-groups:hover { background: rgba(245,158,11,0.32); }
    .btn-ob-move { background: rgba(59,130,246,0.2); color: #60a5fa; border: 1px solid rgba(59,130,246,0.35); }
    .btn-ob-move:hover { background: rgba(59,130,246,0.35); }
    .btn[disabled] { opacity: .35; cursor: not-allowed; }
    .ob-detail { display: grid; grid-template-columns: 200px 1fr; gap: 6px 16px; margin-top: 12px; font-size: 13px; }
    .ob-detail .k { color: var(--text-muted); font-size: 12px; }
    .ob-banner { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
    .ob-link { color: #93c5fd; text-decoration: none; font-weight: 600; }
    .ob-link:hover { text-decoration: underline; }
    .diff-line { font-family: var(--font-mono); font-size: 11.5px; line-height: 1.6; }
    .diff-old { color: #fca5a5; text-decoration: line-through; text-decoration-color: rgba(252,165,165,.5); }
    .diff-new { color: #6ee7b7; }
    .diff-same { color: #94a3b8; }
    .res-COMPLETED { color: #34d399; }
    .res-ALREADY_IN_DESIRED_STATE { color: #93c5fd; }
    .res-CONFLICT, .res-HTTP_503, .res-RETRYABLE_ERROR { color: #fbbf24; }
    .res-UNKNOWN_OUTCOME, .res-PERMISSION_DENIED, .res-NOT_FOUND { color: #f87171; }
    .badge-ambiguous { background: rgba(245,158,11,0.22); color: #fbbf24; border: 1px dashed rgba(245,158,11,0.7); }
    .badge-testadmin { background: rgba(236,72,153,0.18); color: #f9a8d4; border: 1px solid rgba(236,72,153,0.45); }
    .ob-testadmin { margin-top: 8px; padding-top: 6px; border-top: 1px dashed rgba(236,72,153,0.45); display: flex; flex-direction: column; gap: 4px; }
    .ob-testadmin .lbl { font-size: 10px; color: #f9a8d4; text-transform: uppercase; letter-spacing: .4px; font-weight: 700; }
    .btn-ob-test { background: rgba(236,72,153,0.14); color: #f9a8d4; border: 1px dashed rgba(236,72,153,0.5); }
    .btn-ob-test:hover { background: rgba(236,72,153,0.28); }
    td.ob-wrap { white-space: normal; }
"""

OFFBOARDING_NAV = r"""
    <nav class="view-tabs" id="viewTabs">
      <a class="view-tab active" href="#directory" id="tab-directory">&#128101; Help Desk Directory</a>
      <a class="view-tab" href="#offboarding" id="tab-offboarding">&#128682; Offboarding (SupportFlo)</a>
      <a class="view-tab" href="#audit" id="tab-audit">&#128221; Audit Trail</a>
      <a class="view-tab" href="#faults" id="tab-faults">&#9888;&#65039; Fault Injection</a>
    </nav>
"""

OFFBOARDING_VIEWS = r"""
    <!-- ===== Offboarding view ===== -->
    <div id="view-offboarding" class="ob-hidden">
      <div class="ob-card">
        <div class="ob-banner">
          <div>
            <h2>&#128682; Employee Offboarding &mdash; Domain <span style="font-family: var(--font-mono);">contoso.sim</span></h2>
            <div class="ob-sub">Accounts are linked to a worker only by <b>employeeID</b> or the <b>PAM owner attribute</b> (owner_worker_id) &mdash; never by name. Every action revalidates the expected worker ID before writing.</div>
          </div>
          <label class="ob-sub" style="display:flex; gap:6px; align-items:center; cursor:pointer;">
            <input type="checkbox" id="ob-showall" onchange="obLoad()"> Show legacy bank.corp accounts too
          </label>
        </div>
        <div class="ob-ctx">
          <div class="ob-field"><label>Focus / expected worker ID</label><input class="ob-input" id="ob-worker" value="EMP-10482" onchange="obSaveCtx(); obLoad()"></div>
          <div class="ob-field"><label>Case ID</label><input class="ob-input" id="ob-case" value="OFF-10482-PORTAL" onchange="obSaveCtx()"></div>
          <div class="ob-field"><label>Exit authority ref</label><input class="ob-input" id="ob-exit" value="EXIT-10482-v3" onchange="obSaveCtx()"></div>
          <div class="ob-field"><label>Target OU for move</label><input class="ob-input" id="ob-target-ou" style="min-width: 380px;" value="OU=Disabled Users,OU=Offboarding,DC=contoso,DC=sim" readonly></div>
        </div>
      </div>

      <div class="ob-stats">
        <div class="ob-stat"><div class="k">Accounts linked to worker</div><div class="v" id="ob-st-linked" style="color:#c4b5fd;">0</div></div>
        <div class="ob-stat"><div class="k">Still enabled (UAC 512)</div><div class="v" id="ob-st-enabled" style="color:#34d399;">0</div></div>
        <div class="ob-stat"><div class="k">Non-primary groups left</div><div class="v" id="ob-st-groups" style="color:#fbbf24;">0</div></div>
        <div class="ob-stat"><div class="k">In Disabled Users OU</div><div class="v" id="ob-st-moved" style="color:#93c5fd;">0</div></div>
      </div>

      <div class="ob-card ob-hidden" id="ob-disc-card"></div>

      <div class="ob-card ob-hidden" id="ob-focus-card"></div>

      <div class="table-card">
        <table>
          <thead>
            <tr>
              <th>Account</th>
              <th>Worker link</th>
              <th>Status</th>
              <th>OU / Distinguished name</th>
              <th>Groups (memberOf)</th>
              <th>Description / whenChanged</th>
              <th>Offboarding actions</th>
            </tr>
          </thead>
          <tbody id="ob-tbody"><tr><td colspan="7" style="text-align:center; padding: 28px; color: var(--text-muted);">Loading...</td></tr></tbody>
        </table>
      </div>
    </div>

    <!-- ===== Audit view ===== -->
    <div id="view-audit" class="ob-hidden">
      <div class="ob-card">
        <h2>&#128221; Offboarding Audit Trail</h2>
        <div class="ob-sub">Every disable / remove-groups / move attempt (runtime and portal), newest first, with before &rarr; after state.</div>
        <div class="ob-ctx">
          <div class="ob-field"><label>Case ID</label><input class="ob-input" id="au-case" placeholder="e.g. OFF-10482-TEST" onkeydown="if(event.key==='Enter') auApply()"></div>
          <div class="ob-field"><label>Target (sAMAccountName)</label><input class="ob-input" id="au-target" placeholder="e.g. rmehta" onkeydown="if(event.key==='Enter') auApply()"></div>
          <button class="btn btn-primary" onclick="auApply()">Filter</button>
          <button class="btn btn-secondary" onclick="location.hash='#audit'">Clear</button>
          <span class="ob-sub" id="au-count"></span>
        </div>
      </div>
      <div class="table-card">
        <table>
          <thead>
            <tr><th>Time (UTC)</th><th>Actor</th><th>Action</th><th>Target</th><th>Worker</th><th>Case</th><th>Result</th><th>Before &rarr; After</th><th>Request / Idempotency key</th></tr>
          </thead>
          <tbody id="au-tbody"><tr><td colspan="9" style="text-align:center; padding: 28px; color: var(--text-muted);">Loading...</td></tr></tbody>
        </table>
      </div>
    </div>

    <!-- ===== Faults view ===== -->
    <div id="view-faults" class="ob-hidden">
      <div class="ob-card">
        <h2>&#9888;&#65039; Fault Injection (demo admin)</h2>
        <div class="ob-sub">Deterministic faults for runtime (/v1) calls only. <b>HTTP_503</b>: the call fails with 503 and nothing changes. <b>SUCCESS_NO_MUTATION</b>: the call answers 200 COMPLETED but nothing changes, so only an independent read-back catches it. <b>TIMEOUT_AFTER_MUTATION</b>: the change IS written, but the caller gets 504 UNKNOWN_OUTCOME (read back; a re-run returns ALREADY_IN_DESIRED_STATE). <b>PERMISSION_DENIED</b>: 403, LDAP insufficientAccessRights (50). <b>NOT_FOUND</b>: 404, LDAP noSuchObject (32). <b>BUSY</b>: 503, LDAP busy (51) with Retry-After. The last three change nothing. Portal buttons are never faulted.</div>
        <div class="ob-ctx">
          <div class="ob-field"><label>Operation</label>
            <select class="ob-input" id="ft-op"><option value="disable">disable</option><option value="remove_groups">remove_groups</option><option value="move">move</option></select></div>
          <div class="ob-field"><label>Mode</label>
            <select class="ob-input" id="ft-mode"><option value="HTTP_503">HTTP_503</option><option value="SUCCESS_NO_MUTATION">SUCCESS_NO_MUTATION</option><option value="TIMEOUT_AFTER_MUTATION">TIMEOUT_AFTER_MUTATION</option><option value="PERMISSION_DENIED">PERMISSION_DENIED</option><option value="NOT_FOUND">NOT_FOUND</option><option value="BUSY">BUSY</option></select></div>
          <div class="ob-field" style="min-width:110px;"><label>Occurrence</label><input class="ob-input" id="ft-occ" type="number" min="1" value="1" style="width:110px;"></div>
          <div class="ob-field"><label>Target (blank = any)</label><input class="ob-input" id="ft-target" placeholder="e.g. rmehta"></div>
          <button class="btn btn-primary" onclick="ftAdd()">+ Add fault</button>
          <button class="btn btn-secondary" onclick="ftClear()">Clear all faults</button>
        </div>
      </div>
      <div class="table-card">
        <table>
          <thead><tr><th>ID</th><th>Operation</th><th>Mode</th><th>Occurrence</th><th>Target</th><th>Matching calls seen</th><th>Status</th></tr></thead>
          <tbody id="ft-tbody"><tr><td colspan="7" style="text-align:center; padding: 28px; color: var(--text-muted);">Loading...</td></tr></tbody>
        </table>
      </div>
    </div>
"""

OFFBOARDING_SCRIPT = r"""
  <script>
    // ===== SupportFlo offboarding views (hash routed) =====
    const OB_DISABLED_OU = 'OU=Disabled Users,OU=Offboarding,DC=contoso,DC=sim';
    let obAccounts = [];
    let obFocusSam = null;
    let obView = 'directory';
    let obTimer = null;
    let obHighlight = null, obHighlightAt = 0;
    let auCase = '', auTarget = '';
    let obDisc = null;  // server-side discovery (/api/ad/offboarding/discovery) for the focus worker

    // Optional AD_ADMIN_KEY: admin endpoints answer 401 AdminKeyRequired when the server has a key.
    // The operator types it once; it is kept in sessionStorage only (never embedded in the page).
    (function () {
      const ADMIN = ['/api/ad/faults', '/api/ad/reset_test_data', '/api/ad/test/'];
      const origFetch = window.fetch.bind(window);
      window.fetch = async function (url, opts) {
        const u = String(url || '');
        if (!ADMIN.some(p => u.startsWith(p))) return origFetch(url, opts);
        const withKey = () => {
          const o = Object.assign({}, opts || {});
          o.headers = Object.assign({}, (opts && opts.headers) || {});
          const k = sessionStorage.getItem('adAdminKey');
          if (k) o.headers['X-Admin-Key'] = k;
          return o;
        };
        let res = await origFetch(url, withKey());
        if (res.status === 401) {
          const k = prompt('This simulator is protected by AD_ADMIN_KEY. Enter the admin key:');
          if (k) { sessionStorage.setItem('adAdminKey', k.trim()); res = await origFetch(url, withKey()); }
        }
        return res;
      };
    })();

    function h(s) {
      return String(s === null || s === undefined ? '' : s)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function obLoadCtx() {
      try {
        const c = JSON.parse(localStorage.getItem('adObCtx') || 'null');
        if (c) {
          if (c.worker) document.getElementById('ob-worker').value = c.worker;
          if (c.caseId) document.getElementById('ob-case').value = c.caseId;
          if (c.exitRef) document.getElementById('ob-exit').value = c.exitRef;
        }
      } catch (e) {}
    }
    function obSaveCtx() {
      localStorage.setItem('adObCtx', JSON.stringify({
        worker: document.getElementById('ob-worker').value.trim(),
        caseId: document.getElementById('ob-case').value.trim(),
        exitRef: document.getElementById('ob-exit').value.trim()
      }));
    }

    function route() {
      const raw = decodeURIComponent((location.hash || '').replace(/^#\/?/, ''));
      const parts = raw.split('/');
      let view = parts[0] || 'directory';
      obFocusSam = null;
      if (view === 'user') { obFocusSam = parts.slice(1).join('/') || null; view = 'offboarding'; }
      if (view === 'audit') {
        auCase = parts.slice(1).join('/') || '';
        auTarget = '';
        document.getElementById('au-case').value = auCase;
        document.getElementById('au-target').value = '';
      }
      if (!['directory', 'offboarding', 'audit', 'faults'].includes(view)) view = 'directory';
      obView = view;
      ['directory', 'offboarding', 'audit', 'faults'].forEach(v => {
        document.getElementById('view-' + v).classList.toggle('ob-hidden', v !== view);
        document.getElementById('tab-' + v).classList.toggle('active', v === view);
      });
      obRefreshCurrent();
    }

    function obRefreshCurrent() {
      if (obView === 'offboarding') obLoad();
      else if (obView === 'audit') auLoad();
      else if (obView === 'faults') ftLoad();
    }

    // ---------- Offboarding accounts ----------
    async function obLoad() {
      const showAll = document.getElementById('ob-showall').checked || !!obFocusSam;
      try {
        const res = await fetch('/api/ad/offboarding/accounts?' + (showAll ? 'all=1&' : '') + '_t=' + Date.now());
        const data = await res.json();
        obAccounts = data.items || [];
        const worker = document.getElementById('ob-worker').value.trim();
        obDisc = null;
        if (worker) {
          try {
            const dr = await fetch('/api/ad/offboarding/discovery?worker_id=' + encodeURIComponent(worker) + '&_t=' + Date.now());
            if (dr.ok) obDisc = await dr.json();
          } catch (e) {}
        }
        obRender();
      } catch (e) { console.error('offboarding load failed', e); }
    }

    function nameTokens(s) {
      return String(s || '').toLowerCase().replace(/\(.*?\)/g, ' ').replace(/[^a-z ]/g, ' ').split(/\s+/).filter(t => t.length > 1);
    }

    function obClassify(worker) {
      const w = (worker || '').trim().toLowerCase();
      const linked = a => {
        if (!w) return null;
        if ((a.employeeID || '').toLowerCase() === w) return 'EMPLOYEE_ID';
        if ((a.owner_worker_id || '').toLowerCase() === w) return 'PAM_OWNER_ATTRIBUTE';
        return null;
      };
      const primary = obAccounts.find(a => linked(a) && a.account_type === 'PRIMARY') || obAccounts.find(a => linked(a));
      const ptoks = primary ? nameTokens(primary.displayName) : [];
      const serverColl = (obDisc && obDisc.worker_id && obDisc.worker_id.toLowerCase() === w && obDisc.name_collisions)
        ? new Set(obDisc.name_collisions.map(c => c.sAMAccountName.toLowerCase())) : null;
      return obAccounts.map(a => {
        const m = linked(a);
        let decoy = false;
        if (serverColl) {
          decoy = !m && serverColl.has(a.sAMAccountName.toLowerCase());
        } else if (!m && ptoks.length) {
          const t = nameTokens(a.displayName);
          decoy = ptoks.every(x => t.includes(x));
        }
        return Object.assign({}, a, { _match: m, _decoy: decoy });
      });
    }

    function obRender() {
      const worker = document.getElementById('ob-worker').value.trim();
      let rows = obClassify(worker);
      const linked = rows.filter(r => r._match);
      document.getElementById('ob-st-linked').innerText = linked.length;
      document.getElementById('ob-st-enabled').innerText = linked.filter(r => r.enabled).length;
      document.getElementById('ob-st-groups').innerText = linked.reduce((n, r) => n + r.memberOf.filter(g => g !== r.primaryGroup).length, 0);
      document.getElementById('ob-st-moved').innerText = linked.filter(r => r.ou === OB_DISABLED_OU).length;

      // Order: linked accounts first, then decoys, then everything else.
      rows.sort((a, b) => ((b._match ? 2 : 0) + (b._decoy ? 1 : 0)) - ((a._match ? 2 : 0) + (a._decoy ? 1 : 0)) || a.sAMAccountName.localeCompare(b.sAMAccountName));

      const discCard = document.getElementById('ob-disc-card');
      if (obDisc && !obFocusSam) {
        const conf = obDisc.items || [], coll = obDisc.name_collisions || [];
        discCard.classList.remove('ob-hidden');
        discCard.innerHTML = `
          <h2>&#128269; Server-side discovery for <span style="font-family: var(--font-mono);">${h(obDisc.worker_id)}</span></h2>
          <div class="ob-sub">GET /v1/ad/accounts?worker_id=&hellip; &mdash; coverage ${h(obDisc.coverage)}. Only CONFIRMED accounts are actionable.</div>
          <div style="margin-top:10px; display:flex; flex-wrap:wrap; gap:8px;">
            ${conf.map(c => `<span class="badge badge-match">CONFIRMED &middot; ${h(c.sAMAccountName)} &middot; ${h(c.match_method)}</span>`).join('') || '<span class="ob-sub">No confirmed accounts.</span>'}
          </div>
          ${coll.length ? `<div style="margin-top:8px; display:flex; flex-wrap:wrap; gap:8px;">${coll.map(c => `<span class="badge badge-ambiguous" title="${h(c.reason)}">&#9888; AMBIGUOUS - name only, not actionable &middot; ${h(c.sAMAccountName)} (${h(c.worker_id || 'no worker id')}, ${h(c.matched_on)})</span>`).join('')}</div>` : ''}`;
      } else {
        discCard.classList.add('ob-hidden');
        discCard.innerHTML = '';
      }

      const focusCard = document.getElementById('ob-focus-card');
      if (obFocusSam) {
        const f = rows.find(r => r.sAMAccountName.toLowerCase() === obFocusSam.toLowerCase());
        rows = rows.filter(r => r.sAMAccountName.toLowerCase() === obFocusSam.toLowerCase());
        focusCard.classList.remove('ob-hidden');
        if (!f) {
          focusCard.innerHTML = `<div class="ob-banner"><h2>Account '${h(obFocusSam)}' not found</h2><a class="ob-link" href="#offboarding">&larr; Show all offboarding accounts</a></div>`;
        } else {
          const fields = ['sAMAccountName', 'userPrincipalName', 'displayName', 'employeeID', 'owner_worker_id', 'account_type', 'enabled', 'userAccountControl', 'distinguishedName', 'ou', 'primaryGroup', 'memberOf', 'is_locked', 'description', 'whenChanged', 'onPremisesImmutableId', 'givenName', 'sn', 'whenCreated', 'recreated'];
          focusCard.innerHTML = `
            <div class="ob-banner">
              <h2>Account detail: <span style="font-family: var(--font-mono);">${h(f.sAMAccountName)}</span> ${f._decoy ? '<span class="badge badge-ambiguous">&#9888; AMBIGUOUS - name only, not actionable</span>' : ''}</h2>
              <div style="display:flex; gap:14px;">
                <a class="ob-link" href="#audit/" onclick="event.preventDefault(); auOpenTarget('${h(f.sAMAccountName)}')">Audit for this account &rarr;</a>
                <a class="ob-link" href="#offboarding">&larr; Show all offboarding accounts</a>
              </div>
            </div>
            <div class="ob-detail">${fields.map(k => `<div class="k">${k}</div><div class="ob-mono">${h(Array.isArray(f[k]) ? f[k].join(', ') : (f[k] === '' ? '(empty)' : f[k]))}</div>`).join('')}</div>`;
        }
      } else {
        focusCard.classList.add('ob-hidden');
        focusCard.innerHTML = '';
      }

      const tbody = document.getElementById('ob-tbody');
      if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; padding: 28px; color: var(--text-muted);">No accounts to show.</td></tr>';
        return;
      }
      const recent = Date.now() - obHighlightAt < 5000;
      tbody.innerHTML = rows.map(a => {
        const sam = a.sAMAccountName;
        const typeCls = a.account_type === 'ADMIN' ? 'badge-admin' : (a.account_type === 'PRIMARY' ? 'badge-primary' : 'badge-standard');
        const status = a.enabled
          ? `<span class="badge badge-enabled">&#9989; Enabled</span><div class="ob-sub" style="margin-top:4px;">UAC ${a.userAccountControl}</div>`
          : `<span class="badge badge-disabledx">&#128683; Disabled</span><div class="ob-sub" style="margin-top:4px;">UAC ${a.userAccountControl}</div>`;
        let link = '';
        if (a._match === 'EMPLOYEE_ID') link = `<span class="badge badge-match">employeeID</span>`;
        else if (a._match === 'PAM_OWNER_ATTRIBUTE') link = `<span class="badge badge-match">PAM owner attribute</span>`;
        else if (a._decoy) link = `<span class="badge badge-ambiguous" title="Same name as the worker's account but a different worker id">&#9888; AMBIGUOUS - name only, not actionable</span>`;
        const ids = `<div class="ob-mono" style="margin-top:5px;">employeeID: ${h(a.employeeID || '(empty)')}<br>owner: ${h(a.owner_worker_id || '-')}</div>`;
        const groups = a.memberOf.length
          ? a.memberOf.map(g => `<span class="grp-chip ${g === a.primaryGroup ? 'primary' : ''}" title="${g === a.primaryGroup ? 'Primary group (retained)' : ''}">${h(g)}</span>`).join('')
          : '<span class="ob-sub">(none)</span>';
        const nonPrimary = a.memberOf.filter(g => g !== a.primaryGroup).length;
        const inDisabled = a.ou === OB_DISABLED_OU;
        const hl = recent && obHighlight && obHighlight === sam.toLowerCase() ? ' row-highlight' : '';
        const cls = (a._decoy ? 'ob-decoy' : (a._match ? 'ob-match' : '')) + hl;
        return `
          <tr class="${cls}" id="ob-row-${h(sam.toLowerCase())}">
            <td>
              <div class="user-col">
                <a class="user-name ob-link" style="color:#fff;" href="#user/${encodeURIComponent(sam)}">${h(a.displayName)}</a>
                <span class="user-id">${h(sam)}</span>
                <span class="user-id">${h(a.userPrincipalName)}</span>
              </div>
            </td>
            <td><span class="badge badge-type ${typeCls}">${h(a.account_type)}</span> ${link}${ids}</td>
            <td>${status}</td>
            <td class="ob-wrap"><div class="ob-mono" style="max-width: 250px;">${h(a.distinguishedName)}</div></td>
            <td class="ob-wrap" style="max-width: 260px;">${groups}</td>
            <td class="ob-wrap"><div class="ob-desc">${h(a.description || '-')}</div><div class="action-time" style="margin-top:4px;">${h(a.whenChanged || '-')}</div></td>
            <td>
              <div class="actions" style="flex-direction: column; align-items: stretch;">
                <button type="button" class="btn btn-sm btn-ob-disable" ${a.enabled ? '' : 'disabled'} onclick="obAction('${h(sam)}', 'disable')">&#128683; Disable</button>
                <button type="button" class="btn btn-sm btn-ob-groups" ${nonPrimary ? '' : 'disabled'} onclick="obAction('${h(sam)}', 'remove-groups')">&#10134; Remove groups</button>
                <button type="button" class="btn btn-sm btn-ob-move" ${inDisabled ? 'disabled' : ''} onclick="obAction('${h(sam)}', 'move')">&#128230; Move to Disabled OU</button>
                <div class="ob-testadmin">
                  <span class="lbl">Reconciliation test (test admin)</span>
                  <button type="button" class="btn btn-sm btn-ob-test" ${a.enabled ? 'disabled' : ''} onclick="obTestAdmin('${h(sam)}', 'reenable')" title="POST /api/ad/test/reenable - simulates someone re-enabling the account after offboarding">&#8635; Re-enable (test admin)</button>
                  <button type="button" class="btn btn-sm btn-ob-test" onclick="obTestAdmin('${h(sam)}', 'recreate')" title="POST /api/ad/test/recreate - simulates the account being recreated in its original OU">&#10133; Recreate (test admin)</button>
                </div>
              </div>
            </td>
          </tr>`;
      }).join('');
    }

    async function obAction(sam, action) {
      const worker = document.getElementById('ob-worker').value.trim();
      const caseId = document.getElementById('ob-case').value.trim();
      const exitRef = document.getElementById('ob-exit').value.trim();
      const label = { 'disable': 'DISABLE', 'remove-groups': 'REMOVE ALL NON-PRIMARY GROUPS FROM', 'move': 'MOVE TO THE DISABLED USERS OU' }[action];
      if (!confirm(`${label} account '${sam}'?\n\nExpected worker ID: ${worker || '(none)'}\nCase: ${caseId || '-'}\nExit authority: ${exitRef || '-'}\n\nThe simulator revalidates the expected worker ID before writing.`)) return;
      const body = { expected_worker_id: worker, case_id: caseId || null, exit_authority_ref: exitRef || null, execution_id: 'portal-' + Date.now() };
      if (action === 'move') body.target_ou = OB_DISABLED_OU;
      try {
        const res = await fetch('/api/ad/offboarding/accounts/' + encodeURIComponent(sam) + '/' + action, {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
        });
        const data = await res.json();
        if (res.status === 409) {
          showToast(`&#9940; Blocked: ${h(data.reason || 'CONFLICT')} &mdash; '${h(sam)}' does not belong to ${h(worker)}. Nothing was changed.`);
        } else if (res.ok) {
          let extra = '';
          if (action === 'remove-groups' && data.removed) extra = ` (removed ${data.removed.length}, kept Domain Users)`;
          if (action === 'move' && data.to_ou) extra = ` &rarr; ${h(data.to_ou)}`;
          showToast(`${h(sam)}: ${h(action)} &rarr; <b>${h(data.result_code)}</b>${extra}`);
        } else {
          showToast(`Error ${res.status}: ${h(data.result_code || '')} ${h(data.reason || data.message || '')}`);
        }
        obHighlight = sam.toLowerCase(); obHighlightAt = Date.now();
        await obLoad();
        if (typeof loadUsers === 'function') loadUsers();
      } catch (e) { showToast('Request failed: ' + h(e)); }
    }

    async function obTestAdmin(sam, what) {
      const label = what === 'reenable' ? 'RE-ENABLE' : 'RECREATE (new object in its original OU, employeeID kept)';
      if (!confirm(`Reconciliation test (test admin)\n\n${label} account '${sam}'?\n\nThis is NOT an offboarding action: it simulates access coming back after offboarding so reconciliation can detect it. Audited with actor "test-admin".`)) return;
      try {
        const caseId = document.getElementById('ob-case').value.trim();
        const res = await fetch('/api/ad/test/' + what + '/' + encodeURIComponent(sam), {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ case_id: caseId || null })
        });
        const data = await res.json();
        showToast(res.ok ? `Test admin: ${h(sam)} ${h(what)} &rarr; <b>${h(data.result_code)}</b>` : `Error ${res.status}: ${h(data.result_code || (data.error && data.error.code) || '')}`);
        obHighlight = sam.toLowerCase(); obHighlightAt = Date.now();
        await obLoad();
        if (typeof loadUsers === 'function') loadUsers();
      } catch (e) { showToast('Request failed: ' + h(e)); }
    }

    // ---------- Audit ----------
    function auOpenTarget(sam) {
      location.hash = '#audit';
      setTimeout(() => { document.getElementById('au-target').value = sam; auApply(); }, 0);
    }
    function auApply() {
      const c = document.getElementById('au-case').value.trim();
      const t = document.getElementById('au-target').value.trim();
      if (c && ('#audit/' + c) !== decodeURIComponent(location.hash)) { auTarget = t; history.replaceState(null, '', '#audit/' + encodeURIComponent(c)); }
      if (!c && location.hash !== '#audit') history.replaceState(null, '', '#audit');
      auCase = c; auTarget = t;
      auLoad();
    }
    function fmtVal(v) {
      if (Array.isArray(v)) return '[' + v.join(', ') + ']';
      if (v === '') return '(empty)';
      return String(v);
    }
    function diffHtml(before, after) {
      before = before || {}; after = after || {};
      const keys = Array.from(new Set(Object.keys(before).concat(Object.keys(after))));
      return keys.map(k => {
        const b = fmtVal(before[k]), a = fmtVal(after[k]);
        if (b === a) return `<div class="diff-line diff-same">${h(k)}: ${h(b)}</div>`;
        if (Array.isArray(before[k]) && Array.isArray(after[k])) {
          const gone = before[k].filter(x => !after[k].includes(x));
          return `<div class="diff-line">${h(k)}: <span class="diff-old">${h(gone.join(', '))}</span> &rarr; <span class="diff-new">${h(a)}</span></div>`;
        }
        return `<div class="diff-line">${h(k)}: <span class="diff-old">${h(b)}</span> &rarr; <span class="diff-new">${h(a)}</span></div>`;
      }).join('');
    }
    async function auLoad() {
      const q = new URLSearchParams();
      if (auCase) q.set('case_id', auCase);
      if (auTarget) q.set('target', auTarget);
      q.set('_t', Date.now());
      try {
        const res = await fetch('/api/ad/offboarding/audit?' + q.toString());
        const data = await res.json();
        const items = data.items || [];
        document.getElementById('au-count').innerText = items.length + ' event(s)' + (auCase ? ' for case ' + auCase : '') + (auTarget ? ' on ' + auTarget : '');
        const tbody = document.getElementById('au-tbody');
        if (!items.length) {
          tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; padding: 28px; color: var(--text-muted);">No audit events match.</td></tr>';
          return;
        }
        tbody.innerHTML = items.map(e => `
          <tr>
            <td class="ob-mono">${h((e.at || '').replace('T', ' ').replace('Z', ''))}</td>
            <td><span class="badge ${e.actor === 'portal' ? 'badge-standard' : (e.actor === 'test-admin' ? 'badge-testadmin' : 'badge-match')}">${h(e.actor)}</span></td>
            <td class="ob-mono" style="color:#fff;">${h(e.action)}</td>
            <td><a class="ob-link" href="#user/${encodeURIComponent(e.target || '')}">${h(e.target)}</a></td>
            <td class="ob-mono">${h(e.worker_id || '-')}</td>
            <td>${e.case_id ? `<a class="ob-link ob-mono" href="#audit/${encodeURIComponent(e.case_id)}">${h(e.case_id)}</a>` : '<span class="ob-sub">-</span>'}</td>
            <td><b class="res-${h(e.result)}">${h(e.result)}</b>${e.reason ? `<div class="ob-sub">${h(e.reason)}</div>` : ''}${e.injected_fault ? `<div class="ob-sub">fault ${h(e.injected_fault === true ? 'HTTP_503' : e.injected_fault)}${e.client_response ? ' &rarr; caller saw ' + h(e.client_response) : ''}</div>` : ''}${e.expected_worker_id ? `<div class="ob-sub">expected ${h(e.expected_worker_id)}</div>` : ''}</td>
            <td class="ob-wrap" style="max-width: 420px;">${diffHtml(e.before, e.after)}</td>
            <td class="ob-mono" style="max-width: 220px; word-break: break-all;">${h(e.request_id || '')}<br><span class="ob-sub">${h(e.idempotency_key || '')}</span></td>
          </tr>`).join('');
      } catch (e) { console.error('audit load failed', e); }
    }

    // ---------- Faults ----------
    async function ftLoad() {
      try {
        const res = await fetch('/api/ad/faults?_t=' + Date.now());
        const data = await res.json();
        const items = data.items || [];
        const tbody = document.getElementById('ft-tbody');
        if (!items.length) {
          tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; padding: 28px; color: var(--text-muted);">No faults configured &mdash; every runtime call behaves normally.</td></tr>';
          return;
        }
        tbody.innerHTML = items.map(f => `
          <tr>
            <td class="ob-mono">${h(f.id)}</td>
            <td class="ob-mono" style="color:#fff;">${h(f.operation)}</td>
            <td><span class="badge badge-decoy">${h(f.mode)}</span></td>
            <td>${h(f.occurrence)}</td>
            <td class="ob-mono">${h(f.target || 'any')}</td>
            <td>${h(f.seen)}</td>
            <td>${f.triggered ? `<span class="badge badge-disabledx">FIRED ${h((f.triggered_at || '').replace('T', ' ').replace('Z', ''))}</span>` : '<span class="badge badge-enabled">ARMED</span>'}</td>
          </tr>`).join('');
      } catch (e) { console.error('faults load failed', e); }
    }
    async function ftAdd() {
      const body = {
        operation: document.getElementById('ft-op').value,
        mode: document.getElementById('ft-mode').value,
        occurrence: parseInt(document.getElementById('ft-occ').value || '1', 10),
        target: document.getElementById('ft-target').value.trim() || null
      };
      const res = await fetch('/api/ad/faults', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      const data = await res.json();
      showToast(res.ok ? `Fault ${h(data.fault.id)} armed: ${h(body.operation)} &rarr; ${h(body.mode)}` : 'Error: ' + h(data.error));
      ftLoad();
    }
    async function ftClear() {
      if (!confirm('Remove all configured faults?')) return;
      await fetch('/api/ad/faults', { method: 'DELETE' });
      showToast('All faults cleared');
      ftLoad();
    }

    // ---------- boot ----------
    obLoadCtx();
    window.addEventListener('hashchange', route);
    route();
    obTimer = setInterval(() => { if (autoSyncActive) obRefreshCurrent(); }, 2500);
    const _origResetTestData = resetTestData;
    resetTestData = async function () { await _origResetTestData(); obRefreshCurrent(); };
  </script>
"""
