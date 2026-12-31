<script lang="ts" module>
  // One observer for every section. It starts them in page order, so of the sections on screen
  // together the top one asks for its bytes first; an observer per section is called back in no
  // fixed order.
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
        starts.get(target)?.();
      }
    },
    { rootMargin: "200px" },
  );
</script>

<script lang="ts" generics="T">
  import type { Snippet } from "svelte";
  import Pending from "./Pending.svelte";

  // Every section's frame: its title, a deck saying what data it shows, its controls and key, its
  // chart, and the same data as a table, closed until asked for. `load` is called once, when the
  // section comes within 200px of the screen.
  let {
    title,
    deck,
    what,
    load,
    height,
    controls,
    children,
    summary,
    table,
  }: {
    title: string;
    /** A string, or one made from the data, which is undefined until it is read. */
    deck: string | ((data?: T) => string);
    /** What `load` reads, as in "Reading the loans…". */
    what: string;
    /** Resolves to the data; a long read may first `show` what it has so far. */
    load: (show: (data: T) => void) => Promise<T>;
    /** The chart's height as classes, held while nothing is read so that nothing below jumps. */
    height: string;
    /** What stands above the chart and needs no data. */
    controls?: Snippet;
    /** The chart, and whether more of its data is on its way. */
    children: Snippet<[data: T, reading: boolean]>;
    /** What the table's rows are: "8 years". */
    summary: (data: T) => string;
    table: Snippet<[data: T]>;
  } = $props();

  let data = $state.raw<T>();
  let reading = $state(true);
  let failed = $state("");
  async function start() {
    try {
      data = await load((partial) => (data = partial));
    } catch (error: unknown) {
      failed = `Could not read ${what}: ${String(error)}`;
    } finally {
      reading = false;
    }
  }
</script>

<section
  class="figure space-y-3"
  {@attach (section: HTMLElement) => {
    starts.set(section, () => void start());
    observer.observe(section);
    return () => {
      observer.unobserve(section);
    };
  }}
>
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="text-sm text-secondary">{typeof deck === "string" ? deck : deck(data)}</p>
  </header>
  {@render controls?.()}
  {#if data === undefined || failed !== ""}
    <Pending height={data === undefined ? height : "py-2"} label="Reading {what}…" error={failed} />
  {/if}
  {#if data !== undefined}
    {@render children(data, reading)}
    {#if reading}
      <p class="text-sm text-secondary">Reading {what}…</p>
    {:else}
      <details class="text-sm">
        <summary class="cursor-pointer select-none">Table view ({summary(data)})</summary>
        <div class="mt-2 overflow-x-auto">
          <table class="w-full border-collapse text-[13px] whitespace-nowrap">
            {@render table(data)}
          </table>
        </div>
      </details>
    {/if}
  {/if}
</section>
