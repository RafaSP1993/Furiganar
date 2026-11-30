// El build es UN solo HTML con todo dentro (ADR-24): src/furiedit/ui/editor_nuevo.html.
// emptyOutDir: false, porque la carpeta de salida es la de la app (si no, Vite la vaciaría).
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

export default defineConfig(({ mode }) => ({
  plugins: [viteSingleFile()],
  build: {
    outDir: "../src/furiedit/ui",
    emptyOutDir: false,
    minify: mode !== "development",
    sourcemap: false,
    rolldownOptions: { input: "editor_nuevo.html" },
  },
}));
