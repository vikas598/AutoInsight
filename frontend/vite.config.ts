import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        // AUTOINSIGHT_API points the dev server at another backend (e.g. an isolated test instance)
        target: process.env.AUTOINSIGHT_API ?? "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
