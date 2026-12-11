/// <reference types="vite-plus/client" />
/// <reference types="svelte" />

// With this key present, import.meta.env has only Vite's own variables and the ones declared
// below, each with its real type; without it every other name reads as `any`.
interface ViteTypeOptions {
  strictImportMetaEnv: unknown;
}

interface ImportMetaEnv {
  /**
   * The published lake this build reads, an http(s) URL ending in /. Set in the environment of
   * `vite build` (scripts/publish-console.sh sets https://lake.mallard.fish/); unset, or empty,
   * the console reads the lake beside its own page, as dev and the tests do.
   */
  readonly VITE_LAKE_URL?: string;
}
