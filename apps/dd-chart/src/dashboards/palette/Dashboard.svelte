<script lang="ts">
  import Builder from "./builder/Section.svelte";
  import { lightness } from "./colour";
  import Comparisons from "./comparisons/Section.svelte";
  import Distributions from "./distributions/Section.svelte";
  import { palette } from "./palette.svelte";
  import StatesWeekdays from "./states-weekdays/Section.svelte";

  // The two page colours as CSS, on the root so the whole page and LayerChart's tooltips, which are
  // moved out to the body, take them: LayerChart reads the --color-* ones. Gone with the dashboard.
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
  $effect(() => {
    history.scrollRestoration = "manual";
    return () => (history.scrollRestoration = "auto");
  });
</script>

<main class="mx-auto max-w-7xl space-y-14 px-4 pt-4 pb-16">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Categorical palette</h1>
    <p class="max-w-4xl text-sm">
      Build a palette of seven colours and see it at work: first the colours against each other,
      then on the kinds of charts that compare categories. Every chart follows the palette, its
      order and the two page colours.
    </p>
  </header>
  <Builder />
  <Comparisons />
  <StatesWeekdays />
  <Distributions />
</main>
