<script lang="ts">
  import type { Snippet } from "svelte";
  import { formatPercent } from "../format";
  import { pointing } from "../pointer";
  import Tip from "../Tip.svelte";
  import { GROUPS, yearLabel, type Year } from "./load";

  // What both charts share: a drawing the pointer or the arrow keys pick a year in, and its tooltip.
  let {
    years,
    active = $bindable(),
    width = $bindable(),
    height,
    label,
    nearest,
    tip,
    children,
  }: {
    years: readonly Year[];
    active: Year | undefined;
    width: number;
    height: number;
    label: string;
    /** The year at a point of the drawing, if one is near. */
    nearest: (x: number, y: number) => Year | undefined;
    /** Where the tooltip of a year hangs. */
    tip: (d: Year) => readonly [number, number];
    children: Snippet;
  } = $props();

  // The tooltip shows only on the chart the year was picked in, though both mark it.
  let picked = $state.raw<Year>();
  const current = $derived(active ?? years.at(-1));

  function pick(d: Year | undefined) {
    picked = d;
    active = d;
  }
  function key(e: KeyboardEvent) {
    if (e.key === "Escape") pick(undefined);
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (step === 0) return;
    e.preventDefault();
    const from = active === undefined ? years.length : years.indexOf(active);
    pick(years[Math.max(0, Math.min(years.length - 1, from + step))]);
  }
</script>

<div bind:clientWidth={width} class="font-chart relative">
  <svg
    {width}
    {height}
    role="slider"
    aria-valuemin={years[0]?.year}
    aria-valuemax={years.at(-1)?.year}
    aria-valuenow={current?.year}
    aria-valuetext={current && yearLabel(current)}
    aria-label="{label}; left and right arrow keys step through the years"
    class="block touch-pan-y focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
    tabindex="0"
    onkeydown={key}
    {...pointing(
      (x, y) => {
        pick(nearest(x, y));
      },
      () => {
        pick(undefined);
      },
    )}
  >
    {@render children()}
  </svg>
  {#if active !== undefined && active === picked}
    {@const [x, y] = tip(active)}
    <Tip {x} {y} {width} {height}>
      <p class="font-semibold">{yearLabel(active)}</p>
      <table class="mt-1 tabular-nums">
        <thead>
          <tr class="text-secondary">
            <th></th>
            <th class="pl-3 text-right font-normal">Delinquent</th>
            <th class="pl-3 text-right font-normal">Charged off</th>
          </tr>
        </thead>
        <tbody>
          {#each GROUPS as g (g.key)}
            <tr>
              <td class="whitespace-nowrap"
                ><span
                  class="mr-1.5 inline-block size-2.5 rounded-full align-middle"
                  style:background={g.color}
                ></span>{g.name}</td
              >
              <td class="pl-3 text-right">{formatPercent(active[g.key].delinquency)}</td>
              <td class="pl-3 text-right">{formatPercent(active[g.key].chargeOff)}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </Tip>
  {/if}
</div>
