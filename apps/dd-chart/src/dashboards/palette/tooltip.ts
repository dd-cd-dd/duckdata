/**
 * The `classes` of every chart's tooltip: solid, white with black ink. LayerChart's own background
 * is 90% opaque at best, and none at all in the production build, which rewrites its light-dark().
 */
export const TIP = { container: "on-white bg-surface! text-ink border border-hairline" } as const;
