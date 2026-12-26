import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: {
    // The default files of this package are CommonJS, whose default export Vite does not unwrap
    alias: [{ find: /^@mui\/icons-material\/(?!esm\/)(.+)$/, replacement: "@mui/icons-material/esm/$1" }],
  },
  server: {
    // Same origin as in production, so the session cookie needs no CORS
    proxy: { "/api": process.env.API_PROXY ?? "http://localhost:8000" },
  },
  build: { chunkSizeWarningLimit: 650 }, // ApexCharts, loaded only by pages with charts
  test: {
    environment: "jsdom",
    environmentOptions: { jsdom: { url: "http://localhost" } },
    setupFiles: "./src/test/setup.ts",
    css: false,
    server: { deps: { inline: [/@mui\/icons-material/] } },
    testTimeout: 15000,
  },
});
