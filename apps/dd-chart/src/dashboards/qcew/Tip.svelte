<script module lang="ts">
  /** One row of a tooltip: "Jobs" · "1,234,500". */
  export interface Fact {
    readonly label: string;
    readonly value: string;
    readonly strong?: boolean;
  }
</script>

<script lang="ts">
  import type { Snippet } from "svelte";

  // The one tooltip: a box placed in its chart's relative container, holding a title, what it
  // is, its facts, then a note.
  let {
    title,
    swatch,
    sub,
    facts = [],
    note,
    left,
    right,
    top,
    bottom,
    width = "w-64",
    children,
  }: {
    title: string;
    swatch?: string | undefined;
    sub?: string | undefined;
    facts?: readonly Fact[];
    note?: string | undefined;
    left?: number | undefined;
    right?: number | undefined;
    top?: number | undefined;
    bottom?: number | undefined;
    width?: string;
    children?: Snippet;
  } = $props();
  const px = (v: number | undefined) => (v === undefined ? undefined : `${String(v)}px`);
</script>

<div
  class={[
    "font-chart",
    "on-white pointer-events-none absolute z-10 rounded border border-hairline px-2.5 py-2 text-xs whitespace-normal shadow-sm",
    width,
  ]}
  style:left={px(left)}
  style:right={px(right)}
  style:top={px(top)}
  style:bottom={px(bottom)}
>
  <p class="flex items-baseline gap-1.5 text-[13px] font-semibold">
    {#if swatch}<span
        class="size-2.5 shrink-0 rounded-[2px] border border-ink"
        style:background-color={swatch}
      ></span>{/if}{title}
  </p>
  {#if sub}<p class="text-secondary">{sub}</p>{/if}
  {#if facts.length > 0}
    <dl class="mt-1 grid grid-cols-[1fr_auto] gap-x-3 gap-y-0.5 tabular-nums">
      {#each facts as fact (fact.label)}
        <dt class={fact.strong ? "font-semibold" : "text-secondary"}>{fact.label}</dt>
        <dd class={["text-right", fact.strong && "font-semibold"]}>{fact.value}</dd>
      {/each}
    </dl>
  {/if}
  {@render children?.()}
  {#if note}<p class="mt-1 text-secondary">{note}</p>{/if}
</div>
