import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev: http://localhost:3000 proxies the orchestrator. Build: served by the orchestrator itself on :8000.
export default defineConfig({
  plugins: [react()],
  server: { port: 3000, proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: false } } },
  build: { outDir: "dist", emptyOutDir: true },
});
