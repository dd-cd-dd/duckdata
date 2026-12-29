import { MediaQuery } from "svelte/reactivity";

/**
 * Whether the reader's system asks for dark, reactive where it is read. For what a CSS variable cannot
 * reach: a canvas, and the palette the builder opens on. The rest follows app.css by itself.
 */
export const dark = new MediaQuery("prefers-color-scheme: dark");
