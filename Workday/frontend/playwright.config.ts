import { defineConfig } from "@playwright/test";

// Runs against the Docker Compose stack (frontend :3040). Credentials come from WD_E2E_CREDENTIALS_FILE (copied from the private
// secrets volume by scripts/e2e.sh); they are never committed or printed.
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  reporter: [["list"], ["json", { outputFile: "test-results/playwright-results.json" }]],
  globalSetup: "./e2e/global-setup.ts",
  use: { baseURL: process.env.WD_E2E_BASE_URL ?? "http://localhost:3040", trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [
    { name: "desktop-1440", use: { browserName: "chromium", viewport: { width: 1440, height: 900 } } },
    { name: "tablet-768", use: { browserName: "chromium", viewport: { width: 768, height: 1024 } } },
    { name: "mobile-390", use: { browserName: "chromium", viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
});
