import { svelte } from "@sveltejs/vite-plugin-svelte";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite-plus";

// No svelte.config.js: Svelte 5 strips <script lang="ts"> types itself, so nothing is preprocessed.
export default defineConfig({
  plugins: [tailwindcss(), svelte({ configFile: false })],
  build: { target: "es2023" },
});
