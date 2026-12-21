<script lang="ts">
  import type { Snippet } from "svelte";
  import { addressOf, palette, type Route } from "./palette.svelte";

  // What the builder and the examples share: the chosen colours set for their charts, and the way
  // across.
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

  // The chosen background is that of the page's figures while it is open, and the chosen ink its own: the variables of
  // main.ts, which get its values back when it closes.
  $effect(() => {
    const { style } = document.documentElement;
    const chosen = { "--figure-background": palette.page, "--palette-ink": palette.ink };
    const before = Object.keys(chosen).map((name) => [name, style.getPropertyValue(name)] as const);
    for (const [name, value] of Object.entries(chosen)) style.setProperty(name, value);
    return () => {
      for (const [name, value] of before) style.setProperty(name, value);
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
