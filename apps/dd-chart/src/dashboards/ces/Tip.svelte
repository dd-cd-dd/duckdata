<script module lang="ts">
  /** One row of a tooltip: "Fall" · "−6.3% · 8.70M". */
  export interface Fact {
    readonly label: string;
    readonly value: string;
    readonly strong?: boolean;
    readonly swatch?: string;
  }

  /** The `classes` of a LayerChart Tooltip.Root holding a Tip, so its box matches the others. */
  export const ROOT = { container: "on-white bg-page! text-ink text-xs" } as const;
</script>

<script lang="ts">
  import type { Snippet } from "svelte";

  // The one tooltip body, white on any background: a title, what it is, its facts, then a note. Given
  // `at`, it is its own box placed in the chart's relative container; without, it fills a LayerChart
  // Tooltip.Root.
  let {
    title,
    swatch,
    sub,
    facts = [],
    note,
    at,
    width = "w-64",
    children,
  }: {
    title: string;
    swatch?: string;
    sub?: string | undefined;
    facts?: readonly Fact[];
    note?: string | undefined;
    at?: {
      readonly left?: number;
      readonly right?: number;
      readonly top?: number;
      readonly bottom?: number;
    };
    width?: string;
    children?: Snippet;
  } = $props();
</script>

{#snippet body()}
  <p class="flex items-center gap-1.5 text-[13px] font-semibold">
    {#if swatch}<span
        class="size-2.5 shrink-0 rounded-[2px] border border-ink"
        style:background-color={swatch}
      ></span>{/if}{title}
  </p>
  {#if sub}<p class="text-secondary">{sub}</p>{/if}
  {#if facts.length > 0}
    <dl class="mt-1 grid grid-cols-[1fr_auto] gap-x-3 gap-y-0.5 tabular-nums">
      {#each facts as fact (fact.label)}
        <dt class={["flex items-center gap-1.5", fact.strong ? "font-semibold" : "text-secondary"]}>
          {#if fact.swatch}<span
              class="size-2 shrink-0 rounded-full border border-ink"
              style:background-color={fact.swatch}
            ></span>{/if}{fact.label}
        </dt>
        <dd class={["text-right", fact.strong && "font-semibold"]}>{fact.value}</dd>
      {/each}
    </dl>
  {/if}
  {@render children?.()}
  {#if note}<p class="mt-1 whitespace-normal text-secondary">{note}</p>{/if}
{/snippet}

{#if at}
  <div
    class={[
      "on-white pointer-events-none absolute z-10 rounded border border-hairline px-2.5 py-2 text-xs shadow-sm",
      width,
    ]}
    style:left={at.left === undefined ? undefined : `${String(at.left)}px`}
    style:right={at.right === undefined ? undefined : `${String(at.right)}px`}
    style:top={at.top === undefined ? undefined : `${String(at.top)}px`}
    style:bottom={at.bottom === undefined ? undefined : `${String(at.bottom)}px`}
  >
    {@render body()}
  </div>
{:else}
  <div class={["whitespace-normal", width]}>{@render body()}</div>
{/if}
