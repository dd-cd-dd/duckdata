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
    left?: number;
    right?: number;
    top?: number | undefined;
    bottom?: number | undefined;
    title: string;
    sub?: string;
    facts?: readonly Fact[];
    children?: Snippet;
  } = $props();
</script>

<!-- The gap before the card shrinks where the card would not fit after it, so it stays in the chart. -->
<div
  class="pointer-events-none absolute inset-x-0 z-10 flex {right === undefined
    ? ''
    : 'flex-row-reverse'}"
  style:top={top === undefined ? undefined : `${String(top)}px`}
  style:bottom={bottom === undefined ? undefined : `${String(bottom)}px`}
>
  <div style:flex-basis="{left ?? right ?? 0}px"></div>
  <div
    class="font-chart on-white max-w-full shrink-0 rounded border border-hairline px-2.5 py-2 text-xs tabular-nums shadow-sm"
  >
    <p class="text-[13px] font-semibold">{title}</p>
    {#if sub !== ""}
      <p class="max-w-72 text-secondary">{sub}</p>
    {/if}
    {#if facts.length > 0}
      <table class="mt-1">
        <tbody>
          {#each facts as fact (fact.label)}
            <tr class={fact.strong ? "font-semibold" : ""}>
              <td class="pr-3">
                {#if fact.colour !== undefined}
                  <span
                    class="on-figure mr-1.5 inline-block size-2.5 rounded-[2px] align-[-1px]"
                    style:background-color={fact.colour}
                  ></span>
                {/if}{fact.label}
              </td>
              <td class="text-right whitespace-nowrap">{fact.value}</td>
              {#if fact.aside !== undefined}
                <td class="pl-2 text-right whitespace-nowrap text-secondary">{fact.aside}</td>
              {/if}
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
    {#if children}
      <div class="mt-1 whitespace-nowrap">{@render children()}</div>
    {/if}
  </div>
</div>
