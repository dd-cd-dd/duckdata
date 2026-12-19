/**
 * The `classes` of every chart's tooltip: solid, in the two page colours. LayerChart's own background
 * is 90% opaque at best, and none at all in the production build, which rewrites its light-dark().
 */
export const TIP = { container: "bg-(--page)! text-(--ink) border border-(--rule)" } as const;
