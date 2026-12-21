import { svelte } from "@sveltejs/vite-plugin-svelte";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite-plus";

// No svelte.config.js: Svelte 5 strips <script lang="ts"> types itself, so nothing is preprocessed.
export default defineConfig({
  plugins: [tailwindcss(), svelte({ configFile: false })],
  // VITE_* variables come from the repo root's .env, as every other tool's settings do.
  envDir: "../..",
  // Relative asset URLs: the same build works at a host's root and under a sub-path.
  base: "./",
  build: { target: "es2023" },
});
