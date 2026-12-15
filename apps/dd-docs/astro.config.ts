import { satteri } from "@astrojs/markdown-satteri";
import { defineConfig } from "astro/config";
import { docLinks } from "./src/links.ts";

export default defineConfig({
  markdown: { processor: satteri({ mdastPlugins: [docLinks] }) },
  // VITE_* variables come from the repo root's .env, as every other tool's settings do.
  vite: { envDir: "../.." },
});
