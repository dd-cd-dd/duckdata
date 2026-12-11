import { defineConfig } from "vite-plus";

// The workspace's shared Vite+ config, as pyproject.toml is uv's: `vp fmt` (oxfmt) reads this
// block from any app's directory. An app's own vite.config.ts holds only its build and tests.
export default defineConfig({
  fmt: {
    printWidth: 100,
    svelte: true,
    // Only the apps: from the root, `vp fmt` would otherwise rewrite the Python side's Markdown,
    // TOML and YAML.
    ignorePatterns: ["/*", "!/apps/"],
  },
});
