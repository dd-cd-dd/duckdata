<script lang="ts">
  import type { Snippet } from "svelte";

  // The one tooltip: a box placed in its chart's relative container, holding a title, what it
  // is, its facts, then a note. It never leaves the container sideways, wherever `left` asks for.
  let {
    title,
    swatch,
    sub,
    facts = [],
    note,
    left,
    top,
    bottom,
    width = 256,
    children,
  }: {
    title: string;
    swatch?: string | undefined;
    sub?: string | undefined;
    /** "Jobs" · "1,234,500". */
    facts?: readonly {
      readonly label: string;
      readonly value: string;
      readonly strong?: boolean;
    }[];
    note?: string | undefined;
    left: number;
    top?: number | undefined;
    bottom?: number | undefined;
    width?: number;
    children?: Snippet;
  } = $props();
  const px = (v: number | undefined) => (v === undefined ? undefined : `${String(v)}px`);
</script>

<div
  class="on-white pointer-events-none absolute z-10 max-w-full rounded border border-hairline px-2.5 py-2 font-chart text-xs whitespace-normal shadow-sm"
  style:width={px(width)}
  style:left="clamp(0px, {left}px, 100% - {width}px)"
  style:top={px(top)}
  style:bottom={px(bottom)}
>
  <p class="flex items-baseline gap-1.5 text-[13px] font-semibold">
    {#if swatch}<span class="size-2.5 shrink-0 rounded-[2px]" style:background-color={swatch}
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
