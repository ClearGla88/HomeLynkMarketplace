import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The FastAPI backend. Override with VITE_API_PROXY=http://host:port npm run dev
const API_TARGET = process.env.VITE_API_PROXY || "http://127.0.0.1:8000";

const proxy = {
  "/api": { target: API_TARGET, changeOrigin: true },
  "/uploads": { target: API_TARGET, changeOrigin: true },
};

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
});
