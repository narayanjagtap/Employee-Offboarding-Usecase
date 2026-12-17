/// <reference types="vitest" />
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Dev server on 3040 proxies ONLY the console API (/api/console -> backend /console); runtime, QA and docs are not proxied.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3040,
    strictPort: true,
    proxy: {
      "/api/console": { target: process.env.WD_SIM_BACKEND ?? "http://127.0.0.1:8040", rewrite: (p) => p.replace(/^\/api/, "") },
    },
  },
  build: { sourcemap: false, outDir: "dist" },
  test: { environment: "jsdom", setupFiles: ["./src/test/setup.ts"], include: ["src/**/*.test.tsx", "src/**/*.test.ts"] },
});
