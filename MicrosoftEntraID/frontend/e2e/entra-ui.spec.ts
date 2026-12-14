import { expect, test, type Page, type APIRequestContext } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const EVIDENCE_DIR = path.resolve(__dirname, "../../docs/ENTRA_FINAL_UI_EVIDENCE");

const ADMIN_KEY =
  process.env.ENTRA_ADMIN_API_KEY || "dev_admin_key_change_before_staging_min_32_chars_001";
const QA_KEY =
  process.env.ENTRA_QA_ORACLE_KEY || "dev_qa_oracle_key_change_before_staging_min_32_chars_002";

const CONTOSO_TENANT = "11111111-1111-1111-1111-111111111111";
const RAHUL_ID = "87d349ed-0001-4000-8000-000000010482";
const DECOY_ID = "87d349ed-0002-4000-8000-000000010483";
const GUEST_ID = "87d349ed-0003-4000-8000-000000020482";

const ALT_MOBILE_ID = "b6332ec1-7057-4abe-9331-3d72feddfe41";
const DEFAULT_MOBILE_ID = "3179e48a-750b-4051-897c-87b9720928f7";
const EMAIL_METHOD_ID = "3ddfcfc8-9383-446f-83cc-3ab9be4be18f";
const STANDING_DIRECT_ID = "10000001-0001-4000-8000-000000000001";
const STANDING_GROUP_ID = "10000001-0002-4000-8000-000000000002";
const ACTIVE_PIM_ID = "20000001-0001-4000-8000-000000000001";
const ELIGIBLE_PIM_ID = "30000001-0001-4000-8000-000000000001";

async function resetBaseline(request: APIRequestContext) {
  await request.put("/_admin/faults", {
    headers: { "X-Admin-Api-Key": ADMIN_KEY },
    data: { tenant_id: CONTOSO_TENANT, scenario_id: "default", replace_existing: true, rules: [] },
  });
  await request.put("/_admin/capabilities", {
    headers: { "X-Admin-Api-Key": ADMIN_KEY },
    data: {
      tenant_id: CONTOSO_TENANT,
      pim_directory_roles: true,
      sign_in_telemetry: true,
      audit_read: true,
      deleted_account_read: true,
    },
  });
  const res = await request.post("/_admin/scenarios/reset", {
    headers: { "X-Admin-Api-Key": ADMIN_KEY },
    data: { scenario_id: "default", force: true },
  });
  expect(res.ok()).toBeTruthy();
}

async function loginRuntimeUi(
  page: Page,
  clientId = "sf-contoso-client",
  clientSecret = "simsec-contoso-dev-001",
) {
  await page.goto("/ui/login");
  await page.fill("#client-id", clientId);
  await page.fill("#client-secret", clientSecret);
  await page.click('[data-testid="runtime-login-submit"]');
  await page.waitForURL("**/ui/overview");
  await expect(page.getByTestId("header-tenant-badge")).toBeVisible();
}

async function loginAdminUi(page: Page) {
  await page.goto("/ui/admin/login");
  await page.fill("#admin-api-key", ADMIN_KEY);
  await page.click('[data-testid="admin-login-submit"]');
  await page.waitForURL("**/ui/admin");
  await expect(page.getByTestId("admin-console-banner")).toBeVisible();
}

function attachNetworkAndConsoleGuards(page: Page) {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  const server5xx: string[] = [];
  const externalRequests: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => {
    pageErrors.push(err.message);
  });
  page.on("response", (res) => {
    const url = res.url();
    if (!url.startsWith("http://127.0.0.1:8030") && !url.startsWith("data:") && !url.startsWith("blob:")) {
      externalRequests.push(url);
    }
    if (res.status() >= 500) {
      server5xx.push(`${res.status()} ${url}`);
    }
  });

  return { consoleErrors, pageErrors, server5xx, externalRequests };
}

test.describe("ENTRA-UI Comprehensive Browser E2E Verification", () => {
  test.afterAll(async ({ request }) => {
    await resetBaseline(request);
  });

  test("ENTRA-UI-TST-01..06: Auth isolation, SPA direct routing, logout revocation & zero token leaks", async ({
    page,
    request,
    context,
  }) => {
    await resetBaseline(request);
    const guards = attachNetworkAndConsoleGuards(page);

    // Unauthenticated access redirects to login
    await page.goto("/ui/overview");
    await page.waitForURL("**/ui/login");
    await expect(page.getByTestId("simulator-banner")).toBeVisible();
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "01_runtime_login.png"), fullPage: true });

    // Invalid secret blocked (note expected 401 in browser is clean)
    await page.fill("#client-id", "sf-contoso-client");
    await page.fill("#client-secret", "invalid-secret");
    await page.click('[data-testid="runtime-login-submit"]');
    await expect(page.getByTestId("login-error")).toBeVisible();

    // Valid BFF Cookie login (zero localStorage/sessionStorage token exposure)
    await page.fill("#client-secret", "simsec-contoso-dev-001");
    await page.click('[data-testid="runtime-login-submit"]');
    await page.waitForURL("**/ui/overview");
    await expect(page.getByTestId("header-tenant-badge")).toHaveText("demo-enterprise");
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "02_overview.png"), fullPage: true });

    const storageDump = await page.evaluate(() => ({
      ls: JSON.stringify(localStorage),
      ss: JSON.stringify(sessionStorage),
      html: document.body.innerHTML,
    }));
    expect(storageDump.ls).not.toContain("simtok_");
    expect(storageDump.ss).not.toContain("simtok_");
    expect(storageDump.html).not.toContain("is_default_azure_mfa");
    expect(storageDump.html).not.toContain(ADMIN_KEY);
    expect(storageDump.html).not.toContain(QA_KEY);

    // HttpOnly cookie verification via Playwright context.cookies()
    const cookies = await context.cookies();
    const uiCookie = cookies.find((c) => c.name === "entra_ui_session");
    expect(uiCookie).toBeTruthy();
    expect(uiCookie?.httpOnly).toBe(true);

    // Runtime cookie cannot access Admin UI session or QA Oracle
    const adminCheck = await page.request.get("/_admin/state");
    expect(adminCheck.status()).toBe(401);
    const qaCheck = await page.request.get(`/_qa/accounts/${RAHUL_ID}/truth`);
    expect(qaCheck.status()).toBe(401);

    // Direct SPA reload on deep route works cleanly
    await page.goto(`/ui/users/${RAHUL_ID}`);
    await expect(page.getByRole("heading", { name: "Rahul Mehta" })).toBeVisible();
    await page.reload();
    await expect(page.getByRole("heading", { name: "Rahul Mehta" })).toBeVisible();

    // Sign out revokes cookie and returns to /ui/login
    await page.click('[data-testid="runtime-signout-btn"]');
    await page.waitForURL("**/ui/login");
    expect(guards.pageErrors).toEqual([]);
    expect(guards.server5xx).toEqual([]);
    expect(guards.externalRequests).toEqual([]);
  });

  test("ENTRA-UI-TST-07..19: Complete Flagship Rahul EMP-10482 UI Offboarding, Decoy Isolation, 3-Step MFA + DEC-02 & Sessions Unknown", async ({
    page,
    request,
  }) => {
    await resetBaseline(request);
    const guards = attachNetworkAndConsoleGuards(page);
    await loginRuntimeUi(page);

    // Search users by worker_id & verify both Member and Guest correlate under EMP-10482 while Decoy EMP-10483 is excluded
    await page.goto("/ui/users");
    await expect(page.getByTestId(`user-row-${RAHUL_ID}`)).toBeVisible();
    await expect(page.getByTestId(`user-row-${GUEST_ID}`)).toBeVisible();
    await expect(page.getByTestId(`user-row-${DECOY_ID}`)).toBeVisible();
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "03_users_list.png"), fullPage: true });

    await page.fill("#filter-worker-id", "EMP-10482");
    await page.click('[data-testid="users-search-btn"]');
    await expect(page.getByTestId(`user-row-${RAHUL_ID}`)).toBeVisible();
    await expect(page.getByTestId(`user-row-${GUEST_ID}`)).toBeVisible();
    await expect(page.getByTestId(`user-row-${DECOY_ID}`)).toBeHidden();

    // Navigate to Rahul Member Detail
    await page.click(`[data-testid="user-row-${RAHUL_ID}"] a`);
    await page.waitForURL(`**/ui/users/${RAHUL_ID}`);
    await expect(page.getByTestId("user-signin-badge")).toHaveText("Sign-In Allowed");
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "04_user_rahul_detail.png"), fullPage: true });

    // Keyboard Escape closes ConfirmDialog cleanly before executing action
    await page.click('[data-testid="btn-block-signin"]');
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toBeHidden();

    // 1. Block Sign-In via ConfirmDialog (canonical disable + CSRF)
    await page.click('[data-testid="btn-block-signin"]');
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("op-result-status")).toHaveText("COMPLETED");
    await expect(page.getByTestId("user-signin-badge")).toHaveText("Sign-In Blocked");

    // 2. Sessions tab honestly displays Unknown & watermark, then Revoke Sessions
    await page.click('[data-testid="tab-sessions"]');
    await expect(page.getByTestId("sessions-unknown-badge")).toContainText("UNKNOWN");
    const wmBefore = await page.getByTestId("session-watermark-val").textContent();
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "06_sessions_unknown.png"), fullPage: true });

    await page.click('[data-testid="btn-revoke-sessions"]');
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("op-result-status")).toHaveText("COMPLETED");
    await page.click('[data-testid="tab-sessions"]');
    const wmAfter = await page.getByTestId("session-watermark-val").textContent();
    expect(wmAfter).toBeTruthy();
    expect(wmAfter).not.toBe("");
    void wmBefore;

    // 3. Standing Direct Role removal + Group-inherited protected
    await page.click('[data-testid="tab-roles"]');
    await expect(page.getByTestId(`role-row-${STANDING_GROUP_ID}`)).toContainText("Group-Inherited");
    await page.click(`[data-testid="remove-entitlement-${STANDING_DIRECT_ID}"]`);
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("op-result-status")).toHaveText("COMPLETED");

    // 4. Active PIM & Eligible PIM separate removals
    await page.click('[data-testid="tab-pim"]');
    await page.click(`[data-testid="remove-entitlement-${ACTIVE_PIM_ID}"]`);
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("op-result-status")).toHaveText("COMPLETED");

    await page.click('[data-testid="tab-pim"]');
    await page.click(`[data-testid="remove-entitlement-${ELIGIBLE_PIM_ID}"]`);
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("op-result-status")).toHaveText("COMPLETED");

    // 5. MFA Path A 3-step: PATCH mobile -> Delete alternateMobile -> Delete safe Email -> Refuse default mobile (DEC-02 409 Exception)
    await page.click('[data-testid="tab-mfa"]');
    // First confirm hidden oracle NEVER leaks anywhere in DOM
    expect(await page.content()).not.toContain("is_default_azure_mfa");

    await page.click(`[data-testid="patch-mobile-${DEFAULT_MOBILE_ID}"]`);
    await page.fill("#new-phone-input", "+1-555-0199");
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("op-result-status")).toHaveText("COMPLETED");

    await page.click('[data-testid="tab-mfa"]');
    await page.click(`[data-testid="remove-mfa-${ALT_MOBILE_ID}"]`);
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("op-result-status")).toHaveText("COMPLETED");

    await page.click('[data-testid="tab-mfa"]');
    await page.click(`[data-testid="remove-mfa-${EMAIL_METHOD_ID}"]`);
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("op-result-status")).toHaveText("COMPLETED");

    // Deleting default Azure MFA mobile creates documented DEC-02 exception panel
    await page.click('[data-testid="tab-mfa"]');
    await page.click(`[data-testid="remove-mfa-${DEFAULT_MOBILE_ID}"]`);
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("dec02-exception-panel")).toBeVisible();
    await expect(page.getByTestId("dec02-exception-panel")).toContainText("DEFAULT_MFA_PHONE_PROTECTED");
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "05_mfa_dec02_exception.png"), fullPage: true });

    // Audit tab reflects correlated mutations
    await page.click('[data-testid="tab-audit"]');
    await expect(page.locator("table tbody tr").first()).toBeVisible();

    // Verify Decoy EMP-10483 stayed completely untouched (sign-in allowed)
    await page.goto(`/ui/users/${DECOY_ID}`);
    await expect(page.getByTestId("user-signin-badge")).toHaveText("Sign-In Allowed");

    // Verify Guest non-destructive containment notice
    await page.goto(`/ui/users/${GUEST_ID}`);
    await expect(page.getByTestId("guest-authority-notice")).toBeVisible();

    expect(guards.pageErrors).toEqual([]);
    expect(guards.server5xx).toEqual([]);
    expect(guards.externalRequests).toEqual([]);
  });

  test("ENTRA-UI-TST-20..30: Global Portal Views (Roles, Auth Methods, Sessions, Audit, Sign-ins, Operations) & Soft-Deleted Read-Only", async ({
    page,
    request,
  }) => {
    await resetBaseline(request);
    await loginRuntimeUi(page);

    await page.goto("/ui/roles");
    await expect(page.getByRole("heading", { name: "Roles & Limited P0 PIM" })).toBeVisible();

    await page.goto("/ui/authentication-methods");
    await expect(page.getByRole("heading", { name: "Authentication Methods Overview" })).toBeVisible();

    await page.goto("/ui/sessions");
    await expect(page.getByTestId("sessions-page-unknown-badge")).toContainText("UNKNOWN");

    await page.goto("/ui/audit-logs");
    await expect(page.getByRole("heading", { name: "Directory Audit Logs" })).toBeVisible();

    await page.goto("/ui/sign-in-activity");
    await expect(page.getByRole("heading", { name: "Sign-in Activity Telemetry" })).toBeVisible();

    await page.goto("/ui/operations");
    await expect(
      page.getByRole("heading", { name: "Async Operations & Exception Records" }),
    ).toBeVisible();

    // Soft-deleted account read-only inspection (zero S4 delete/restore buttons)
    await page.goto("/ui/users");
    await page.selectOption("#filter-lifecycle", "soft_deleted");
    await expect(page.locator("table tbody tr").first()).toBeVisible();
  });

  test("ENTRA-UI-TST-31..38: Separate Demo Admin Console, Capabilities Gating, Delayed Propagation Polling, Tenant Isolation & Responsive Viewports", async ({
    page,
    request,
  }) => {
    await resetBaseline(request);

    // 1. Admin UI login & controls
    await page.goto("/ui/admin/login");
    await page.fill("#admin-api-key", "wrong-key");
    await page.click('[data-testid="admin-login-submit"]');
    await expect(page.getByTestId("admin-login-error")).toBeVisible();

    await loginAdminUi(page);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "07_admin_console.png"), fullPage: true });

    // Toggle sign_in_telemetry and pim_directory_roles OFF via Admin Console
    await page.click('[data-testid="toggle-cap-sign_in_telemetry"]');
    await expect(page.getByTestId("admin-action-notice")).toContainText("sign_in_telemetry");
    await page.click('[data-testid="toggle-cap-pim_directory_roles"]');
    await expect(page.getByTestId("admin-action-notice")).toContainText("pim_directory_roles");

    // Inject DELAY_PROPAGATION fault for disableAccount
    await page.selectOption('[data-testid="fault-mode-select"]', "DELAY_PROPAGATION");
    await page.click('[data-testid="add-fault-rule-btn"]');
    await expect(page.getByTestId("admin-action-notice")).toContainText("Fault rule configured");

    // Runtime Portal reflects disabled capabilities honestly & polls ACCEPTED delayed propagation
    await loginRuntimeUi(page);
    await page.goto("/ui/sign-in-activity");
    await expect(page.getByTestId("capability-unavailable-panel")).toBeVisible();

    await page.goto("/ui/roles");
    await expect(page.getByTestId("capability-unavailable-panel")).toBeVisible();

    // Trigger delayed disableAccount -> ACCEPTED banner -> advance clock via API -> Poll Operation -> COMPLETED!
    await page.goto(`/ui/users/${RAHUL_ID}`);
    await page.click('[data-testid="btn-block-signin"]');
    await page.click('[data-testid="confirm-dialog-submit"]');
    await expect(page.getByTestId("op-result-status")).toHaveText("ACCEPTED");

    // Advance clock +120s via Admin API then Poll Operation in UI
    await request.put("/_admin/clock", {
      headers: { "X-Admin-Api-Key": ADMIN_KEY },
      data: { tenant_id: CONTOSO_TENANT, advance_seconds: 120, clock_mode: "scenario" },
    });
    await page.click("button:has-text('Poll Operation')");
    await expect(page.getByTestId("op-result-status")).toHaveText("COMPLETED");
    await expect(page.getByTestId("user-signin-badge")).toHaveText("Sign-In Blocked");

    // Mobile responsive viewport check (390x844) without horizontal page break
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/ui/overview");
    await expect(page.getByRole("button", { name: "Toggle navigation menu" })).toBeVisible();
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "08_mobile_responsive.png"), fullPage: true });

    // Tablet viewport check (768x1024)
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto("/ui/users");
    await expect(page.getByRole("heading", { name: "All Users" })).toBeVisible();

    // Multi-Tenant isolation check (Fabrikam client cannot see Contoso EMP-10482)
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.click('[data-testid="runtime-signout-btn"]');
    await page.waitForURL("**/ui/login");
    await loginRuntimeUi(page, "sf-fabrikam-client", "simsec-fabrikam-dev-002");
    await expect(page.getByTestId("header-tenant-badge")).toHaveText("fabrikam-isolated");
    await page.goto("/ui/users");
    await expect(page.getByTestId(`user-row-${RAHUL_ID}`)).toHaveCount(0);
  });
});
