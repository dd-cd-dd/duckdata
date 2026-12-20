<script lang="ts" module>
  // One observer for every section. Its entries are started in page order, so of the sections on
  // screen together the top one asks for its bytes first; an observer per section is called back
  // in no fixed order, and which chart drew first changed from load to load.
  const starts = new WeakMap<Element, () => void>();
  const observer = new IntersectionObserver(
    (entries) => {
      const seen = entries
        .filter((e) => e.isIntersecting)
        .map((e) => e.target)
        .toSorted((a, b) =>
          a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1,
        );
      for (const target of seen) {
        observer.unobserve(target);
        const start = starts.get(target);
        starts.delete(target);
        start?.();
      }
    },
    { rootMargin: "200px" },
  );
</script>

<script lang="ts">
  import type { Snippet } from "svelte";

  // Every section's frame: on the chart's ground its title, a deck saying how to read it and its
  // chart with its controls and key; below it, on the page, the reading notes and the table. Nothing
  // is read until the section comes within 200px of the screen, when `start` is called, once.
  let {
    title,
    deck,
    start,
    children,
    notes,
  }: {
    title: string;
    deck: string;
    start: () => void;
    children: Snippet;
    notes?: Snippet;
  } = $props();

  let section = $state.raw<HTMLElement>();
  $effect(() => {
    const element = section;
    if (element === undefined) return;
    starts.set(element, start);
    observer.observe(element);
    return () => {
      starts.delete(element);
      observer.unobserve(element);
    };
  });
</script>

<section class="space-y-3" bind:this={section}>
  <div class="chart-ground space-y-3">
    <header>
      <h2 class="text-lg font-semibold">{title}</h2>
      <p class="text-sm text-secondary">{deck}</p>
    </header>
    {@render children()}
  </div>
  {@render notes?.()}
</section>
