import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  base: "/ui/",
  plugins: [react()],
  server: {
    port: 3030,
    proxy: {
      "/_ui-auth": "http://127.0.0.1:8030",
      "/_admin-ui-auth": "http://127.0.0.1:8030",
      "/_ui": "http://127.0.0.1:8030",
      "/_admin": "http://127.0.0.1:8030",
      "/v1": "http://127.0.0.1:8030",
      "/health": "http://127.0.0.1:8030",
      "/ready": "http://127.0.0.1:8030",
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.ts",
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
