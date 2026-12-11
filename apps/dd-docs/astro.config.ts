import { satteri } from "@astrojs/markdown-satteri";
import { defineConfig } from "astro/config";
import { docLinks } from "./src/links.ts";

export default defineConfig({
  markdown: { processor: satteri({ mdastPlugins: [docLinks] }) },
});
