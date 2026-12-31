/// <reference types="vite-plus/client" />
/// <reference types="svelte" />

interface ImportMetaEnv {
  /** Where the lake is served, ending in "/": the published one unless set. */
  readonly VITE_LAKE_URL?: string;
}
