<script lang="ts">
  import type { Snippet } from "svelte";
  import type { Fact } from "./ui";

  // The one tooltip card, placed by its chart in the chart's pixels: a title, what it is, its
  // facts, then any rows of the chart's own.
  let {
    left,
    right,
    top,
    bottom,
    title,
    sub = "",
    facts = [],
    children,
  }: {
    left?: number | undefined;
    right?: number | undefined;
    top?: number | undefined;
    bottom?: number | undefined;
    title: string;
    sub?: string;
    facts?: readonly Fact[];
    children?: Snippet;
  } = $props();
</script>

<div
  class="font-chart on-white pointer-events-none absolute z-10 w-max rounded border border-hairline px-2.5 py-2 text-xs whitespace-nowrap shadow-sm"
  style:left={left === undefined ? undefined : `${String(left)}px`}
  style:right={right === undefined ? undefined : `${String(right)}px`}
  style:top={top === undefined ? undefined : `${String(top)}px`}
  style:bottom={bottom === undefined ? undefined : `${String(bottom)}px`}
>
  <p class="text-[13px] font-semibold">{title}</p>
  {#if sub !== ""}
    <p class="text-secondary">{sub}</p>
  {/if}
  {#if facts.length > 0}
    <dl class="mt-1 grid grid-cols-[auto_auto] gap-x-3 tabular-nums">
      {#each facts as fact (fact.label)}
        <dt class={fact.strong ? "font-semibold" : ""}>{fact.label}</dt>
        <dd class="text-right {fact.strong ? 'font-semibold' : ''}">{fact.value}</dd>
      {/each}
    </dl>
  {/if}
  {#if children}
    <div class="mt-1 tabular-nums">{@render children()}</div>
  {/if}
</div>
