<script lang="ts">
  import { ink, plotly } from "../../../palette";
  import { MEASURES, formatR, pairKey, type Pair } from "./model";

  // Every pair of measures as a row, strongest correlation first: a bar out from zero, left for a
  // negative r and right for a positive one. A row is a radio button; choosing one redraws the plot.
  let {
    pairs,
    selected = $bindable(),
  }: {
    pairs: readonly Pair[];
    selected: string;
  } = $props();

  const NEGATIVE = plotly.diverging[1];
  const POSITIVE = plotly.diverging[9];
  const name = $props.id();
  const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
</script>

<fieldset class="font-chart text-[13px] sm:columns-2 sm:gap-x-6 lg:columns-1">
  <legend class="mb-1 text-sm text-[#666]">Pick a pair to plot · r weighted by jobs</legend>
  {#each pairs as pair (pairKey(pair))}
    {@const key = pairKey(pair)}
    {@const on = key === selected}
    <label
      class={[
        "grid break-inside-avoid cursor-pointer grid-cols-[1fr_4.5rem_2.75rem] items-center gap-x-2 rounded px-1 py-[3px] has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-[#191919]",
        on ? "bg-[#efefef] font-semibold" : "hover:bg-[#f5f5f5]",
      ]}
    >
      <input type="radio" class="sr-only" {name} value={key} bind:group={selected} />
      <span class="truncate">
        {capital(MEASURES[pair.y].short)} <span class="text-[#666]">×</span>
        {MEASURES[pair.x].short}
      </span>
      <svg width="100%" height="10" viewBox="-50 0 100 10" preserveAspectRatio="none">
        <line x1="0" x2="0" y1="0" y2="10" stroke={ink.axis} stroke-width="1" />
        <rect
          x={Math.min(0, pair.r * 50)}
          y="1"
          width={Math.abs(pair.r * 50)}
          height="8"
          rx="1.5"
          fill={pair.r < 0 ? NEGATIVE : POSITIVE}
          opacity={on ? 1 : 0.8}
        />
      </svg>
      <span class="text-right tabular-nums">{formatR(pair.r)}</span>
    </label>
  {/each}
</fieldset>
