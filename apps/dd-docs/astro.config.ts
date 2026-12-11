import { satteri } from "@astrojs/markdown-satteri";
import { defineConfig } from "astro/config";
import { docLinks } from "./src/links.ts";

export default defineConfig({
  // Every page is a directory's index.html, so every URL ends in a slash.
  trailingSlash: "always",
  markdown: { processor: satteri({ mdastPlugins: [docLinks] }) },
});
