import js from "@eslint/js";
import svelte from "eslint-plugin-svelte";
import globals from "globals";
import tseslint from "typescript-eslint";
import { defineConfig } from "eslint/config";

// The workspace's one ESLint config: `eslint .` in an app finds it here (ESLint looks up from each
// file), so the rules are the same in every app. Kept over Vite+'s oxlint, which reads only the
// <script> of a .svelte file and runs neither eslint-plugin-svelte nor type-aware rules there.
export default defineConfig(
  {
    ignores: [
      "**/dist",
      "**/.astro",
      "**/.lake",
      "**/.wrangler",
      "**/test-results",
      "**/*.config.js",
    ],
  },
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  ...tseslint.configs.stylisticTypeChecked,
  ...svelte.configs.recommended,
  {
    languageOptions: {
      globals: { ...globals.browser },
      parserOptions: { projectService: true, extraFileExtensions: [".svelte"] },
    },
    linterOptions: { noInlineConfig: true },
    rules: {
      "@typescript-eslint/consistent-type-assertions": ["error", { assertionStyle: "never" }],
      "@typescript-eslint/ban-ts-comment": ["error", { "ts-expect-error": true }],
      "no-restricted-syntax": ["error", "TSEnumDeclaration"],
      "@typescript-eslint/switch-exhaustiveness-check": "error",
    },
  },
  {
    // build_chart links a chart's compiled code to the view's own Svelte runtime, and that code
    // imports svelte/internal/* itself (the compiler's output contract), so this file names them.
    files: ["apps/dd-mcp/src/tools/build-chart/modules.ts"],
    rules: { "svelte/no-svelte-internal": "off" },
  },
  {
    files: ["**/*.svelte", "**/*.svelte.ts"],
    languageOptions: { parserOptions: { parser: tseslint.parser } },
  },
);
