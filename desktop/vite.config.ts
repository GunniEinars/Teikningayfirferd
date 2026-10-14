import { defineConfig } from "vite";

// Tauri 2 expects a fixed dev server port and no auto-clearing of the screen,
// so the Rust side can watch its own logs.
export default defineConfig({
  clearScreen: false,
  server: {
    port: 1420,
    strictPort: true,
    host: "127.0.0.1",
    watch: {
      ignored: ["**/src-tauri/**"],
    },
  },
  build: {
    target: "es2021",
    outDir: "dist",
    emptyOutDir: true,
    sourcemap: false,
    chunkSizeWarningLimit: 4096,
  },
  // pdfjs-dist ships a worker as an .mjs asset; let Vite treat it as a real
  // module worker resolved relative to the bundle (never a CDN).
  worker: {
    format: "es",
  },
});
