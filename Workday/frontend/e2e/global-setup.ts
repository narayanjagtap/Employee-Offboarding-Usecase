import { request } from "@playwright/test";
import { password } from "./creds";

// Resets the demo tenant to planned-manager-v1 through the console API (scenario.admin, two-step confirmation) so every run starts
// from the same synthetic state. Fails loudly instead of running against unknown data.
export default async function globalSetup() {
  const base = process.env.WD_E2E_BASE_URL ?? "http://localhost:3040";
  const ctx = await request.newContext({ baseURL: base });
  const login = await ctx.post("/api/console/v1/auth/login", { data: { username: "scenario.admin", password: password("scenario.admin") } });
  if (!login.ok()) throw new Error(`scenario.admin login failed: ${login.status()}`);
  const csrf = (await login.json()).csrf_token;
  const h = (k: string) => ({ "X-CSRF-Token": csrf, "Idempotency-Key": `e2e-${k}-${Date.now()}` });
  const ask = await ctx.post("/api/console/v1/admin/reset", { data: {}, headers: h("ask") });
  const token = (await ask.json()).confirm_token;
  const reset = await ctx.post("/api/console/v1/admin/reset", { data: { confirm_token: token, fixture_id: "planned-manager-v1" }, headers: h("reset") });
  if (!reset.ok()) throw new Error(`reset failed: ${reset.status()} ${await reset.text()}`);
  await ctx.dispose();
}
