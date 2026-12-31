<script lang="ts">
  // The query that gives a branch, closed until asked for, to copy and run where there is SPARQL.
  let { query, of }: { query: string; /** The branch, for a screen reader. */ of: string } =
    $props();
  let copied = $state("");
  $effect(() => {
    if (copied === "") return;
    const timer = setTimeout(() => {
      copied = "";
    }, 2500);
    return () => {
      clearTimeout(timer);
    };
  });
</script>

<details class="text-xs">
  <summary class="w-max cursor-pointer text-secondary select-none"
    >SPARQL<span class="sr-only"> of {of}</span></summary
  >
  <div class="mt-1 mb-2 rounded border border-hairline bg-wash">
    <div class="flex flex-wrap items-center gap-x-3 gap-y-1 px-2.5 pt-2">
      <button
        type="button"
        class="cursor-pointer rounded border border-axis px-2 py-0.5 hover:border-ink"
        onclick={async () => {
          try {
            await navigator.clipboard.writeText(query);
            copied = "Copied";
          } catch {
            copied = "The browser did not let the page copy: select the text";
          }
        }}>Copy</button
      >
      <span role="status">{copied}</span>
      <span class="text-secondary"
        >The page reads the same rows by SQL, as DuckDB in a browser has no SPARQL. <a
          class="underline"
          href="https://docs.mallard.fish/knowledge-base/gleif/golden_copy/rdf/#set-up"
          >Where to run this</a
        ></span
      >
    </div>
    <!-- A box that scrolls takes focus, so that the arrow keys can scroll it. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <pre
      class="overflow-x-auto p-2.5 font-mono text-[11px] leading-snug"
      tabindex="0"
      role="region"
      aria-label="SPARQL of {of}">{query}</pre>
  </div>
</details>
