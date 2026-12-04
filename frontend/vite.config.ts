// El build es UN solo HTML con todo dentro (ADR-24): src/furiganar/ui/editor.html.
// emptyOutDir: false, porque la carpeta de salida es la de la app (si no, Vite la vaciaría).
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

export default defineConfig(({ mode }) => ({
  plugins: [viteSingleFile()],
  build: {
    outDir: "../src/furiganar/ui",
    emptyOutDir: false,
    minify: mode !== "development",
    sourcemap: false,
    rolldownOptions: { input: "editor.html" },
  },
}));
