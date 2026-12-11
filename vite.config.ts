import { defineConfig } from "vite-plus";

// The workspace's shared Vite+ config, as pyproject.toml is uv's: `vp fmt` (oxfmt) reads this
// block from any app's directory. An app's own vite.config.ts holds only its build and tests.
export default defineConfig({
  fmt: {
    svelte: true,
    // Only the JS apps: from the root, `vp fmt` would otherwise rewrite the Python side's Markdown,
    // TOML and YAML, and the two static apps' files, which are deployed as they are written.
    ignorePatterns: ["/*", "!/apps/", "/apps/jupyterlite/", "/apps/lake-site/"],
  },
});
