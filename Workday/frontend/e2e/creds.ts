import { readFileSync } from "node:fs";
import type { Page } from "@playwright/test";

type Creds = Record<string, { console_users: { username: string; password: string }[] }>;

export function password(username: string): string {
  const file = process.env.WD_E2E_CREDENTIALS_FILE;
  if (!file) throw new Error("WD_E2E_CREDENTIALS_FILE is not set (run scripts/e2e.sh)");
  const data = JSON.parse(readFileSync(file, "utf-8")) as Creds;
  for (const t of Object.values(data)) {
    const u = [...t.console_users].reverse().find((x) => x.username === username);
    if (u) return u.password;
  }
  throw new Error(`no credential for ${username}`);
}

export async function login(page: Page, username: string) {
  await page.goto("/");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password(username));
  await page.getByTestId("sign-in").click();
  await page.getByRole("button", { name: "Sign out" }).waitFor();
}
