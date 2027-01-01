<script lang="ts">
  import { ink } from "../../../palette";
  import { MEASURES, type Pair } from "./model";

  // Every pair of measures as a row, strongest correlation first: a bar out from zero, left for a
  // negative r and right for a positive one, in ink as the plot's colours are sectors. Choosing a
  // row redraws the plot; on a phone the rows scroll, to keep the plot in sight.
  let {
    pairs,
    selected = $bindable(),
  }: {
    pairs: readonly Pair[];
    selected: Pair["key"];
  } = $props();

  const name = $props.id();
</script>

<fieldset
  class="font-chart text-[13px] max-md:max-h-64 max-md:overflow-y-auto md:columns-2 md:gap-x-6 lg:columns-1"
>
  <legend class="mb-1 text-sm text-secondary">
    Correlation (−1 to +1, weighted by jobs): pick a pair
  </legend>
  {#each pairs as { key, x, y, r } (key)}
    {@const on = key === selected}
    <label
      class={[
        "grid break-inside-avoid cursor-pointer grid-cols-[1fr_3.5rem_2.5rem] items-center gap-x-2 rounded px-1 py-[3px] has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink",
        on ? "bg-track font-semibold" : "hover:bg-wash",
      ]}
    >
      <input type="radio" class="sr-only" {name} value={key} bind:group={selected} />
      <span class="truncate">
        {MEASURES[y].label} <span class="text-secondary">×</span>
        {MEASURES[x].label.toLowerCase()}
      </span>
      <svg width="100%" height="10" viewBox="-50 0 100 10" preserveAspectRatio="none">
        <line x1="0" x2="0" y1="0" y2="10" stroke={ink.axis} stroke-width="1" />
        <rect
          x={Math.min(0, r * 50)}
          y="1"
          width={Math.abs(r * 50)}
          height="8"
          rx="1.5"
          fill={on ? ink.primary : ink.mixed}
        />
      </svg>
      <span class="text-right tabular-nums">{r < 0 ? "−" : "+"}{Math.abs(r).toFixed(2)}</span>
    </label>
  {/each}
</fieldset>
