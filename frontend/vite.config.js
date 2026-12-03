import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The FastAPI backend. Override with VITE_API_PROXY=http://host:port npm run dev
const API_TARGET = process.env.VITE_API_PROXY || "http://127.0.0.1:8000";
const BASE_PATH = normalizeBasePath(process.env.VITE_BASE_PATH);

const proxy = {
  "/api": { target: API_TARGET, changeOrigin: true },
  "/uploads": { target: API_TARGET, changeOrigin: true },
};

function normalizeBasePath(path) {
  if (!path) return "/";
  const withLeadingSlash = path.startsWith("/") ? path : `/${path}`;
  return withLeadingSlash.endsWith("/") ? withLeadingSlash : `${withLeadingSlash}/`;
}

export default defineConfig({
  base: BASE_PATH,
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
});
