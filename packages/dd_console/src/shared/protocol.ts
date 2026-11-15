// The contract between the UI and the query worker. Shared code may only use APIs that both the
// dom and webworker libs provide: crypto.subtle, TextEncoder and JSON.

export const FORMAT_VERSION = 1 as const;
