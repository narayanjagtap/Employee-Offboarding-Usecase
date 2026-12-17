import { expect, test } from "@playwright/test";
import { login } from "./creds";

async function noHorizontalOverflow(page: import("@playwright/test").Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(1);
}

async function openNav(page: import("@playwright/test").Page) {
  const toggle = page.getByRole("button", { name: "Toggle navigation" });
  if (await toggle.isVisible()) await toggle.click();
}

test("login page renders responsively and rejects bad credentials", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Workday Simulator" })).toBeVisible();
  await noHorizontalOverflow(page);
  await page.getByLabel("Username").fill("viewer");
  await page.getByLabel("Password").fill("definitely-wrong");
  await page.getByTestId("sign-in").click();
  await expect(page.getByRole("alert")).toContainText(/invalid|sign in/i);
});

test("viewer: read-only navigation, worker list and detail", async ({ page }) => {
  await login(page, "viewer");
  await noHorizontalOverflow(page);
  await openNav(page);
  const nav = page.getByRole("navigation", { name: "Main" });
  await expect(nav).toContainText("Workers");
  await expect(nav).not.toContainText("Audit log");
  await expect(nav).not.toContainText("Clients & ISUs");
  await nav.getByRole("link", { name: "Workers" }).click();
  await page.getByLabel("Search workers").fill("EMP-10482");
  await page.getByRole("link", { name: "EMP-10482" }).click();
  await expect(page.getByRole("heading", { name: /Rahul Mehta \(EMP-10482\)/ })).toBeVisible();
  await expect(page.getByTestId("start-termination")).toHaveCount(0);
  await noHorizontalOverflow(page);
});

test("Rahul: HR partner initiates, manager and HR approve, exit becomes APPROVED", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop-1440", "state-changing flow runs once (desktop); layout is covered at every viewport");
  await login(page, "hr.partner");
  await page.goto("/workers");
  await page.getByLabel("Search workers").fill("EMP-10482");
  await page.getByRole("link", { name: "EMP-10482" }).click();
  await page.getByTestId("start-termination").click();
  await page.getByLabel("Termination date (worker-local date)").fill("2026-12-11");
  await page.getByLabel("Last day of work").fill("2026-12-11");
  await page.getByLabel("Primary reason").selectOption("TERM_VOLUNTARY_RESIGNATION");
  await page.getByTestId("submit-termination").click();
  await expect(page.getByRole("heading", { name: /exit-2026-482 · Rahul Mehta/ })).toBeVisible();
  await expect(page.getByText("PENDING APPROVAL").first()).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await login(page, "manager.anita");
  await page.goto("/tasks");
  await page.getByTestId("approve-EMP-10482").click();
  await page.getByTestId("confirm-action").click();
  await expect(page.getByTestId("approve-EMP-10482")).toHaveCount(0);

  await page.getByRole("button", { name: "Sign out" }).click();
  await login(page, "hr.partner");
  for (let i = 0; i < 2; i++) {
    await page.goto("/tasks");
    await page.getByTestId("approve-EMP-10482").click();
    await page.getByTestId("confirm-action").click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
  }
  await page.goto("/terminations/exit-2026-482");
  await expect(page.getByText("APPROVED", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("SUCCESSFULLY COMPLETED").first()).toBeVisible();
  await expect(page.getByText("EXIT_APPROVED")).toBeVisible();
});

test("security admin: creating an OAuth client shows the secret exactly once", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop-1440", "state-changing flow runs once");
  await login(page, "security.admin");
  await page.goto("/admin/access");
  const id = `e2e-${Date.now()}`;
  await page.getByLabel("Client ID").fill(id);
  await page.getByLabel("ISU", { exact: true }).selectOption("ISU_SupportFlo_AE");
  await page.getByRole("button", { name: "Create client" }).click();
  const secret = page.getByTestId("secret-value");
  await expect(secret).toContainText("•");
  await page.getByRole("button", { name: "Reveal" }).click();
  const value = (await secret.textContent()) ?? "";
  expect(value.length).toBeGreaterThan(20);
  await page.getByRole("button", { name: "I have stored it" }).click();
  await expect(page.getByTestId("clients-table")).toContainText(id);
  await expect(page.locator("body")).not.toContainText(value);
});

test("auditor: hash chain verified", async ({ page }) => {
  await login(page, "auditor");
  await page.goto("/audit");
  await expect(page.getByTestId("chain-status")).toContainText("verified");
  await noHorizontalOverflow(page);
});

test("scenario admin: clock advances and dashboard is responsive", async ({ page }) => {
  await login(page, "scenario.admin");
  await page.goto("/admin/scenario");
  const before = await page.getByTestId("logical-now").textContent();
  await page.getByTestId("advance-clock").click();
  await expect(page.getByTestId("logical-now")).not.toHaveText(before ?? "");
  await page.goto("/");
  await expect(page.getByText("Active workers")).toBeVisible();
  await noHorizontalOverflow(page);
});
