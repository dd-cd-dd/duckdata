<script lang="ts">
  import type { Snippet } from "svelte";
  import type { Fact } from "./ui";

  // The one tooltip card, placed by the chart in its container's pixels: a title, what it is, its
  // facts, then anything a chart adds.
  let {
    left,
    right,
    top,
    title,
    sub = "",
    facts = [],
    children,
  }: {
    left?: number;
    right?: number;
    top: number;
    title: string;
    sub?: string;
    facts?: readonly Fact[];
    children?: Snippet;
  } = $props();
</script>

<div
  role="status"
  class="font-chart pointer-events-none absolute z-10 w-max max-w-80 rounded border border-[#e7e7e7] bg-white px-2.5 py-1.5 text-xs text-[#191919] shadow-sm"
  style:left={left === undefined ? undefined : `${String(left)}px`}
  style:right={right === undefined ? undefined : `${String(right)}px`}
  style:top="{top}px"
>
  <p class="text-[13px] font-semibold">{title}</p>
  {#if sub !== ""}
    <p class="text-[#666]">{sub}</p>
  {/if}
  {#if facts.length > 0}
    <dl class="mt-1 grid grid-cols-[auto_auto] gap-x-3">
      {#each facts as fact (fact.label)}
        <dt class={fact.strong ? "font-semibold" : "text-[#666]"}>{fact.label}</dt>
        <dd class="text-right tabular-nums {fact.strong ? 'font-semibold' : ''}">{fact.value}</dd>
      {/each}
    </dl>
  {/if}
  {@render children?.()}
</div>
