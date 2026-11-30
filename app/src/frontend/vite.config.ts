import { defineConfig } from "vite";

// We rely on Vite's built-in esbuild for the automatic React JSX transform (no @vitejs/plugin-react)
// to keep the dependency tree minimal and build-portable. Output goes to ../static so FastAPI
// (backend/main.py) serves it; `static` is not gitignored, so built assets ship with the DAB sync.
export default defineConfig({
  base: "/",
  esbuild: {
    jsx: "automatic",
    jsxImportSource: "react",
  },
  build: {
    outDir: "../static",
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
});
