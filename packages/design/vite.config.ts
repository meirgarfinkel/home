// SPDX-License-Identifier: Apache-2.0
// Serves and builds the style page.
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  root: "style-page",
  plugins: [react()],
  build: { outDir: "../dist/style-page", emptyOutDir: true },
  server: { port: 4317, strictPort: true },
  preview: { port: 4317, strictPort: true },
});
