import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API runs on port 8000; the proxy avoids CORS and keeps requests same-origin.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": "http://localhost:8000" } },
});
