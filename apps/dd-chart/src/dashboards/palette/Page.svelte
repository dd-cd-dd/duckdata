<script lang="ts">
  import type { Snippet } from "svelte";
  import { lightness } from "./colour";
  import { addressOf, palette, type Route } from "./palette.svelte";

  // What the builder and the examples share: the page in the palette's colours, and the way across.
  let {
    title,
    intro,
    other,
    children,
  }: {
    title: string;
    intro: string;
    /** The other page, which the link takes the palette to. */
    other: { readonly route: Route; readonly link: string };
    children: Snippet;
  } = $props();

  // The two page colours as CSS, on the root so the whole page and LayerChart's tooltips, which are
  // moved out to the body, take them: LayerChart reads the --color-* ones. Gone with the page.
  $effect(() => {
    const mix = (percent: number) =>
      `color-mix(in oklab, var(--ink) ${String(percent)}%, var(--page))`;
    const styles = {
      "--ink": palette.ink,
      "--page": palette.page,
      "--rule": mix(18),
      "--color-surface-content": "var(--ink)",
      "--color-primary": "var(--ink)",
      "--color-surface-100": "var(--page)",
      "--color-surface-200": mix(8),
      "--color-surface-300": mix(18),
      color: "var(--ink)",
      background: "var(--page)",
      "color-scheme": lightness(palette.page) < 50 ? "dark" : "light",
    };
    const { style } = document.documentElement;
    for (const [name, value] of Object.entries(styles)) style.setProperty(name, value);
    return () => {
      for (const name of Object.keys(styles)) style.removeProperty(name);
    };
  });

  // Back through the colours leaves the page where it is, so a chart can be watched as it changes.
  // Each page opens at its top, which Back from the other one would not do by itself then.
  $effect(() => {
    history.scrollRestoration = "manual";
    scrollTo(0, 0);
    return () => (history.scrollRestoration = "auto");
  });
</script>

<main class="mx-auto max-w-7xl space-y-14 px-4 pt-4 pb-16">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">{title}</h1>
    <p class="max-w-4xl text-sm">
      {intro}
      <a class="underline underline-offset-2" href={addressOf(other.route)}>{other.link}</a>
    </p>
  </header>
  {@render children()}
</main>
