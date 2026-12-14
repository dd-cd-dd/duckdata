// Svelte publishes no types for the runtime modules its compiled output imports. Only a chart's
// compiled code uses their exports, which reach it as a Namespace (modules.ts), so they are
// declared here as modules with nothing typed in them, not as `any`.
declare module "svelte/internal/client" {}
declare module "svelte/internal/disclose-version" {}
declare module "svelte/internal/init-operations" {}
