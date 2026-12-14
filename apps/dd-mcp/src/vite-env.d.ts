/// <reference types="vite-plus/client" />
/// <reference types="svelte" />

// With this key present, import.meta.env has only Vite's own variables and the ones declared
// below, each with its real type; without it every other name reads as `any`.
interface ViteTypeOptions {
  strictImportMetaEnv: unknown;
}

interface ImportMetaEnv {
  /**
   * Where this build is served, an http(s) URL ending in /. Unset, it is SITE_URL (src/site.ts).
   * The build bakes it in as Vite's `base`, so every script, worker, wasm and doc the view loads
   * comes from there; the tests build with their own server's address.
   */
  readonly VITE_SITE_URL?: string;
}
