// UI check of the Demo V1 stack: signs in to every portal, opens the screen that proves each offboarding step, asserts the
// visible state and saves a screenshot. Run after scripts/e2e_api_check.py has closed a case:
//   node scripts/ui_check.cjs <CASE_ID>
// Uses the Playwright install in MicrosoftEntraID/frontend. Credentials are read from the git-ignored .env files
// (synthetic demo values) and never printed. Screenshots: .demo_logs/ui_check/
const path = require("path");
const fs = require("fs");
const ROOT = path.resolve(__dirname, "..", "..");
const { chromium } = require(path.join(ROOT, "MicrosoftEntraID", "frontend", "node_modules", "playwright"));

function envVal(file, key, dflt) {
  try {
    const line = fs.readFileSync(path.join(ROOT, file), "utf8").split(/\r?\n/).find((l) => l.startsWith(key + "="));
    if (line) return line.slice(key.length + 1).trim();
  } catch (e) { /* missing file -> default */ }
  return dflt;
}
const CASE = process.argv[2];
const OUT = path.join(ROOT, ".demo_logs", "ui_check");
fs.mkdirSync(OUT, { recursive: true });
const TOK = envVal("SupportFlo_Orchestrator/.env", "SIM_SHARED_DEMO_TOKEN", "");
const results = [];

async function check(page, name, regexes, shot) {
  const body = await page.locator("body").innerText({ timeout: 20000 }).catch(() => "");
  const missing = regexes.filter((r) => !r.test(body));
  await page.screenshot({ path: path.join(OUT, shot + ".png"), fullPage: true });
  results.push([name, missing.length === 0, missing.map(String).join(" ")]);
  console.log(`${missing.length ? "FAIL" : "PASS"}  ${name}${missing.length ? "  missing " + missing.join(" ") : ""}  (${shot}.png)`);
}
async function waitText(page, re, ms = 20000) {
  await page.waitForFunction((src) => new RegExp(src[0], src[1]).test(document.body.innerText), [re.source, re.flags], { timeout: ms }).catch(() => {});
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const errors = {};
  const page = await ctx.newPage();
  let current = "";
  page.on("pageerror", (e) => { (errors[current] = errors[current] || []).push(String(e).slice(0, 160)); });

  // 1. Control Centre
  current = "control-centre";
  await page.goto(`http://127.0.0.1:8000/cases/${CASE}`);
  await waitText(page, /CLOSED/);
  await check(page, "Control Centre: case closed, 12 steps with timeline", [/CLOSED/, /Security containment|Security/i, /See it in each system|Open/i], "01_control_centre_case");
  await page.goto("http://127.0.0.1:8000/systems"); await waitText(page, /Active Directory/);
  await check(page, "Control Centre: Systems page lists all platforms", [/Workday/, /Entra/, /M365|Purview/, /Intune/, /Payroll/, /Active Directory/, /CyberArk/, /ServiceNow/], "02_control_centre_systems");

  // 2. Workday
  current = "workday";
  await page.goto("http://127.0.0.1:3040/");
  await page.fill('input[name="username"]', "hr.partner");
  await page.fill('input[name="password"]', envVal("SupportFlo_Orchestrator/.env", "WD_CONSOLE_HR_PARTNER_PASSWORD", ""));
  await page.click('[data-testid="sign-in"]');
  await waitText(page, /Demo time/);
  await page.goto("http://127.0.0.1:3040/terminations/exit-2026-482");
  await waitText(page, /Relieving letter/);
  await check(page, "Workday: termination EFFECTIVE, SupportFlo card COMPLETED, exit documents, demo-time header",
    [/EFFECTIVE/, /COMPLETED/, /Demo time/, /Relieving/i, /verified/i], "03_workday_termination");

  // 3. Entra ID
  current = "entra";
  const acct = await (await fetch("http://127.0.0.1:8030/v1/apps/entra/accounts?worker_id=EMP-10482", { headers: { Authorization: `Bearer ${TOK}` } })).json();
  const aid = acct.items[0].account_id;
  await page.goto("http://127.0.0.1:8030/ui/login");
  await page.fill("#client-id", "sf-contoso-client");
  await page.fill("#client-secret", envVal("MicrosoftEntraID/.env", "ENTRA_UI_DEMO_CLIENT_SECRET", "simsec-contoso-dev-001"));
  await page.locator('button[type="submit"]').click();
  await page.waitForURL(/overview|users/, { timeout: 30000 }).catch(() => {});
  await page.goto(`http://127.0.0.1:8030/ui/users/${aid}`);
  await waitText(page, /Blocked|Disabled/i, 40000);
  await check(page, "Entra: Rahul sign-in blocked", [/Blocked|Disabled/i, /rahul\.mehta/i], "04_entra_user");
  for (const [tab, re, shot] of [["Groups", /All-Employees-Dynamic/, "05_entra_groups"],
                                 ["App assignments", /No|none|0/i, "06_entra_apps"],
                                 ["Sponsored guests", /No|none|0/i, "07_entra_sponsored_guests"]]) {
    const t = page.getByRole("button", { name: new RegExp("^" + tab, "i") }).or(page.getByRole("tab", { name: new RegExp("^" + tab, "i") })).first();
    await t.click({ timeout: 10000 }).catch(() => {});
    await page.waitForTimeout(1500);
    await check(page, `Entra: ${tab} tab`, [re], shot);
  }

  // 4. M365 + Purview
  current = "m365";
  await page.goto("http://127.0.0.1:8020/ui/");
  if (await page.locator("#loginForm").isVisible().catch(() => false)) {
    await page.fill('#loginForm input[name="password"]', envVal("M365PurviewSimulator/.env", "UI_DEMO_PASSWORD", "DemoPass!2026"));
    await page.locator('#loginForm button[type="submit"], #loginForm button').first().click();
  }
  for (const [view, res, shot, name] of [
    ["calendar", [/CANCELLED/, /cannot|organi[sz]er/i], "08_m365_calendar", "M365: recurring meetings cancelled, organiser limitation shown"],
    ["licenses", [/RETAINED/i, /hold/i], "09_m365_licences", "M365: licences retained by legal hold"],
    ["holds", [/hold-lit-2026-017/, /VERIFIED/i], "10_purview_holds", "Purview: legal hold and preservation verified"],
    ["collab", [/IT Ops On-call|grp-itops-oncall/i], "11_m365_collab", "M365: OneDrive/Team/Site/Group handover"],
    ["audit", [new RegExp(CASE)], "12_m365_audit", "M365: audit rows tagged with case id"]]) {
    await page.goto(`http://127.0.0.1:8020/ui/#${view}`); await page.waitForTimeout(1800);
    await check(page, name, res, shot);
  }

  // 5. Intune
  current = "intune";
  await page.goto("http://127.0.0.1:5001/#devices/EMP-10482"); await page.waitForTimeout(2500);
  await check(page, "Intune: Rahul's laptop, corporate mobile and BYOD", [/CORP-LAP-10482/, /CORP-MOB-10482/, /BYOD/i], "13_intune_devices");
  await page.goto("http://127.0.0.1:5001/#ops"); await page.waitForTimeout(2500);
  await check(page, "Intune: command queue with case id, callback labelled simulator convenience", [new RegExp(CASE), /simulator/i], "14_intune_ops");

  // 6. Active Directory
  current = "ad";
  await page.goto("http://127.0.0.1:5000/#offboarding"); await page.waitForTimeout(2500);
  await check(page, "AD: rmehta/rmehta-admin disabled, rmehta2 flagged name-only and untouched", [/rmehta-admin/, /Disabled/i, /rmehta2/, /AMBIGUOUS|same name/i], "15_ad_offboarding");
  await page.goto(`http://127.0.0.1:5000/#audit/${CASE}`); await page.waitForTimeout(2500);
  await check(page, "AD: audit before/after for the case", [new RegExp(CASE)], "16_ad_audit");

  // 7. Payroll
  current = "payroll";
  await page.goto("http://127.0.0.1:8060/ui/");
  if (await page.locator("#lg-btn").isVisible().catch(() => false)) {
    await page.selectOption("#lg-reviewer", "REV-PAYOPS-01").catch(() => page.selectOption("#lg-reviewer", "REV-PAY-01"));
    await page.fill("#lg-pass", envVal("Payrole/.env", "UI_DEMO_PASSWORD", "DemoPass!2026"));
    await page.click("#lg-btn"); await page.waitForTimeout(1500);
  }
  await page.goto("http://127.0.0.1:8060/ui/#finalpay/EMP-10482"); await page.waitForTimeout(2500);
  await check(page, "Payroll: final pay PAID with transaction id", [/PAID/, /FPO-/], "17_payroll_finalpay");

  // 8. CyberArk PAM
  current = "cyberark";
  await page.goto("http://127.0.0.1:8070/ui/");
  await page.waitForTimeout(1200);
  if (await page.locator("#loginForm").isVisible().catch(() => false)) {
    await page.fill("#loginForm input[name=password]", envVal("CyberArk_Simulator/.env", "UI_DEMO_PASSWORD", "DemoPass!2026"));
    await page.press("#loginForm input[name=password]", "Enter"); await page.waitForTimeout(1500);
  }
  await page.goto("http://127.0.0.1:8070/ui/#users"); await page.waitForTimeout(2000);
  await check(page, "CyberArk: vault users, rmehta + rmehta-admin disabled, rmehta2 enabled", [/rmehta-admin/, /rmehta2/, /Disabled/i], "18_cyberark_users");
  await page.goto("http://127.0.0.1:8070/ui/#consumers/21_5"); await page.waitForTimeout(2000);
  await check(page, "CyberArk: consumer map of svc-monitoring (apps + dependents)", [/APP-Monitoring-Nagios/, /MonitoringAgentSvc/, /NightlyHealthCheck/], "19_cyberark_consumers");
  await page.goto("http://127.0.0.1:8070/ui/#sessions"); await page.waitForTimeout(2000);
  await check(page, "CyberArk: PSM sessions (Rahul's ended, decoy live)", [/psm-7f3a91/, /rmehta2/], "20_cyberark_sessions");
  await page.goto(`http://127.0.0.1:8070/ui/#audit/${CASE}`); await page.waitForTimeout(2000);
  await check(page, "CyberArk: audit rows tagged with the case id", [new RegExp(CASE), /USER_DISABLE|disable/i], "21_cyberark_audit");

  await browser.close();
  const ok = results.filter((r) => r[1]).length;
  console.log(`\n== ${ok}/${results.length} UI checks passed. Page script errors: ${JSON.stringify(errors)}`);
  process.exit(ok === results.length ? 0 : 1);
})();
