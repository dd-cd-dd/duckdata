<script lang="ts">
  import type { Snippet } from "svelte";

  // Every section's frame: its title and a deck saying how to read it. Every chart shares one
  // connection, so nothing is read until the section comes within 200px of the screen, when
  // `start` is called, once.
  let {
    title,
    deck,
    start,
    children,
  }: { title: string; deck: string; start: () => void; children: Snippet } = $props();

  let section = $state.raw<HTMLElement>();
  $effect(() => {
    if (section === undefined) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((e) => e.isIntersecting)) return;
        observer.disconnect();
        start();
      },
      { rootMargin: "200px" },
    );
    observer.observe(section);
    return () => {
      observer.disconnect();
    };
  });
</script>

<section class="space-y-3" bind:this={section}>
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="text-sm text-[#666]">{deck}</p>
  </header>
  {@render children()}
</section>
