/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The app is served by Django under /app/ (see crm/urls.py), so assets must use that base.
export default defineConfig({
  base: "/app/",
  plugins: [react(), tailwindcss()],
  server: {
    // Forward API calls to the Django dev server so the SPA needs no CORS setup.
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: true },
      // The live order feed (Django Channels).
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
  test: {
    environment: "jsdom",
  },
});
