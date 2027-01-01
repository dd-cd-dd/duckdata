<script lang="ts">
  import type { Snippet } from "svelte";
  import type { Fact } from "./ui";

  // The one tooltip card: a title, what it is, its facts, then anything a chart adds. It sits `gap`
  // right of `x`, or left of it where the right has no room, and is kept inside the chart: the
  // nearest .font-chart around it, which may be wider than the panel that places it.
  let {
    x,
    gap = 12,
    top,
    title,
    sub = "",
    facts = [],
    children,
  }: {
    /** The mark's place and the card's top, in pixels of the element the card is in. */
    x: number;
    gap?: number;
    top: number;
    title: string;
    sub?: string;
    facts?: readonly Fact[];
    children?: Snippet;
  } = $props();

  let card = $state<HTMLElement>();
  let width = $state(0);
  let height = $state(0);
  const place = $derived.by(() => {
    const own = card?.offsetParent?.getBoundingClientRect();
    const chart = card?.parentElement?.closest(".font-chart")?.getBoundingClientRect();
    if (own === undefined || chart === undefined) return { left: x + gap, top };
    const fits = own.left + x + gap + width <= chart.right;
    return {
      left: fits ? x + gap : Math.max(chart.left - own.left, x - gap - width),
      top: Math.max(chart.top - own.top, Math.min(top, chart.bottom - own.top - height)),
    };
  });
</script>

<div
  bind:this={card}
  bind:offsetWidth={width}
  bind:offsetHeight={height}
  role="status"
  class="font-chart on-white pointer-events-none absolute z-10 w-max max-w-80 rounded border border-hairline px-2.5 py-1.5 text-xs shadow-sm"
  style:left="{place.left}px"
  style:top="{place.top}px"
>
  <p class="max-w-52 text-[13px] font-semibold">{title}</p>
  {#if sub !== ""}
    <p class="text-secondary">{sub}</p>
  {/if}
  {#if facts.length > 0}
    <dl class="mt-1 grid grid-cols-[auto_auto] gap-x-3">
      {#each facts as fact (fact.label)}
        <dt class={fact.strong ? "font-semibold" : "text-secondary"}>{fact.label}</dt>
        <dd class="text-right tabular-nums {fact.strong ? 'font-semibold' : ''}">{fact.value}</dd>
      {/each}
    </dl>
  {/if}
  {@render children?.()}
</div>
