<script lang="ts">
  import type { Component } from "svelte";

  // Candidate mode: every sub-directory with a Section.svelte is a section, and nothing else needs
  // to know it exists. "#/orcl" shows them all in the order of their names, "#/orcl/<slug>" one.
  const sections = import.meta.glob<{ default: Component }>("./*/Section.svelte");
  const slugs = Object.keys(sections)
    .map((path) => path.split("/")[1] ?? path)
    .toSorted();

  let hash = $state(location.hash);
  /** The one section asked for, or "" for all. */
  const only = $derived(decodeURIComponent(hash.slice(2).split("/")[1] ?? ""));
  const shown = $derived(only === "" ? slugs : slugs.filter((slug) => slug === only));
</script>

<svelte:window onhashchange={() => (hash = location.hash)} />

{#snippet broken(slug: string, error: unknown)}
  <section class="figure space-y-2" data-slug={slug} data-broken>
    <h2 class="font-mono text-sm font-semibold">{slug}</h2>
    <p
      class="on-white max-h-48 overflow-auto rounded px-2 py-1 font-mono text-xs whitespace-pre-wrap text-red-700"
    >
      {error instanceof Error ? (error.stack ?? error.message) : String(error)}
    </p>
  </section>
{/snippet}

<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-ink">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">
      Who lobbies for whom: the UK register of consultant lobbyists
    </h1>
    <p class="max-w-4xl text-sm">
      Firms paid to lobby UK ministers and permanent secretaries for someone else must name their
      clients every quarter: what they have declared since 2015, as the register shows it today.
    </p>
    <nav class="flex flex-wrap gap-x-3 gap-y-1 pt-1 font-mono text-xs" aria-label="Sections">
      <a href="#/orcl" class={["underline", only === "" && "font-semibold"]}>all</a>
      {#each slugs as slug (slug)}
        <a href="#/orcl/{slug}" class={["underline", only === slug && "font-semibold"]}>{slug}</a>
      {/each}
    </nav>
  </header>
  {#each shown as slug (slug)}
    {@const load = sections[`./${slug}/Section.svelte`]}
    {#if load}
      <!-- Each on its own: a section that fails to import, or throws as it draws, leaves the rest. -->
      <div class="space-y-1" data-slug={slug}>
        {#if only === ""}
          <a href="#/orcl/{slug}" class="font-mono text-xs text-secondary underline">{slug}</a>
        {/if}
        {#await load()}
          <section class="figure text-sm text-secondary">Loading {slug}…</section>
        {:then { default: Section }}
          <svelte:boundary>
            <Section />
            {#snippet failed(error)}
              {@render broken(slug, error)}
            {/snippet}
          </svelte:boundary>
        {:catch error}
          {@render broken(slug, error)}
        {/await}
      </div>
    {/if}
  {:else}
    <p class="on-white rounded px-2 py-1 text-sm text-red-700">
      No section <span class="font-mono">{only}</span>: the directory needs a Section.svelte.
    </p>
  {/each}
</main>
