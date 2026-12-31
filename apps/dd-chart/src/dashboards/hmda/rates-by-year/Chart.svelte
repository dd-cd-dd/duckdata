<script lang="ts">
  // A ridgeline of spikes: one row per year, one spike per exact rate, its height the share of that
  // year's 30-year loans at it, all rows on one rate axis and one share scale. Under each row a bar
  // spans the middle half of the year's rates, with a dot at the median.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import type { YearOf } from "../data";
  import { formatCount, formatPercent, ordinal } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing } from "../ui";
  import { formatRate, HIGH, KIND, kindOf, LOW, type Kind, type Spread } from "./load";

  // `reading`: the years with no data yet are still on their way.
  let { years, reading }: { years: readonly YearOf<Spread>[]; reading: boolean } = $props();

  // Drawn under first, so the two named kinds sit on top of the residue.
  const ORDER: readonly Kind[] = ["other", "eighth", "under"];

  let width = $state(0);
  const narrow = $derived(width < 640);
  const pad = { left: 40, right: 16, top: 62, bottom: 56 };
  /** From one year's baseline to the next, and the tallest spike, which clears the bar above it. */
  const STEP = 72;
  const TALL = 58;
  /** The share the height key shows. */
  const SCALE = 0.1;
  const inner = $derived(Math.max(0, width - pad.left - pad.right));
  const height = $derived(pad.top + Math.max(0, years.length - 1) * STEP + pad.bottom);
  const x = $derived(scaleLinear().domain([LOW, HIGH]).range([0, inner]));
  const h = $derived(
    scaleLinear()
      .domain([0, Math.max(SCALE, ...years.map(({ data: s }) => (s ? s.mode.loans / s.loans : 0)))])
      .range([0, TALL]),
  );
  const base = (i: number): number => pad.top + i * STEP;
  /** Every whole point; narrow, every other. */
  const ticks = $derived(
    scaleLinear()
      .domain([LOW, HIGH])
      .ticks(narrow ? 5 : 10),
  );

  /** The spike under the pointer or the keys: a row and a rate, and where the pointer is. */
  let active = $state<{ readonly row: number; readonly milli: number; readonly y?: number }>();
  const shown = $derived.by(() => {
    if (active === undefined) return undefined;
    const s = years[active.row]?.data;
    if (s === undefined) return undefined;
    const { row, milli, y = base(row) - 20 } = active;
    const loans = s.counts.find((c) => c.milli === milli)?.loans ?? 0;
    const rank = s.counts.filter((c) => c.loans > loans).length + 1;
    const share = loans / s.loans;
    // Slivers under a tenth of a percent get three decimals.
    const percent = formatPercent(share, share < 0.001 ? 3 : 1);
    return { s, row, milli, y, loans, rank, share, percent };
  });

  /** The tallest spike within half an eighth of the pointer, in the row it is over. */
  function pick(px: number, py: number) {
    const row = Math.min(years.length - 1, Math.max(0, Math.ceil((py - pad.top - 12) / STEP)));
    const rate = x.invert(px - pad.left);
    const near = years[row]?.data?.counts.filter((c) => Math.abs(c.milli - rate) < 63) ?? [];
    const [top] = near.toSorted((a, b) => b.loans - a.loans);
    return top && { row, milli: top.milli, y: py };
  }

  function onkeydown(ev: KeyboardEvent) {
    const loaded = years.flatMap(({ data }, row) => (data ? [{ row, ...data }] : []));
    const now = loaded.find((s) => s.row === active?.row) ?? loaded.at(-1);
    if (now === undefined) return;
    const milli = active?.milli ?? now.mode.milli;
    const coloured = now.counts.filter(
      (c) => c.milli >= LOW && c.milli <= HIGH && kindOf(c.milli) !== "other",
    );
    const row = now.row;
    const moves: Partial<Record<string, { row: number; milli: number }>> = {
      ArrowLeft: { row, milli: coloured.findLast((c) => c.milli < milli)?.milli ?? milli },
      ArrowRight: { row, milli: coloured.find((c) => c.milli > milli)?.milli ?? milli },
      ArrowUp: { row: loaded.findLast((s) => s.row < row)?.row ?? row, milli },
      ArrowDown: { row: loaded.find((s) => s.row > row)?.row ?? row, milli },
    };
    const next = moves[ev.key];
    if (next === undefined) return;
    ev.preventDefault();
    active = next;
  }

  const readout = $derived(
    shown === undefined
      ? "No rate picked"
      : `${formatRate(shown.milli)} in ${String(shown.s.year)}: ${formatCount(shown.loans)} loans, ${shown.percent} of the year`,
  );
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      aria-roledescription="ridgeline chart"
      aria-valuemin={LOW / 1000}
      aria-valuemax={HIGH / 1000}
      aria-valuenow={(shown?.milli ?? LOW) / 1000}
      aria-valuetext={readout}
      tabindex="0"
      aria-label="Distribution of 30-year mortgage interest rates by year. Left and right arrows step through the coloured spikes, up and down change the year."
      class={FOCUS}
      {...pointing(
        () => (active = undefined),
        (ev) => {
          const r = ev.currentTarget.getBoundingClientRect();
          active = pick(ev.clientX - r.left, ev.clientY - r.top);
        },
      )}
      {onkeydown}
    >
      <!-- Whole-point gridlines through every row, labelled at the foot. -->
      <text x={pad.left + inner / 2} y={height - 6} text-anchor="middle" class="axis-title"
        >Interest rate</text
      >
      {#each ticks as t (t)}
        <line
          x1={pad.left + x(t)}
          x2={pad.left + x(t)}
          y1={pad.top - TALL}
          y2={height - pad.bottom + 4}
          stroke={ink.hairline}
        />
        <text x={pad.left + x(t)} y={height - pad.bottom + 25} text-anchor="middle" class="tick"
          >{t / 1000}%</text
        >
      {/each}
      {#if shown !== undefined}
        <line
          x1={pad.left + x(shown.milli)}
          x2={pad.left + x(shown.milli)}
          y1={pad.top - TALL}
          y2={height - pad.bottom + 4}
          stroke={ink.mixed}
          stroke-dasharray="2 3"
        />
      {/if}
      {#each years as { year, data: s }, i (year)}
        <g transform="translate({pad.left},{base(i)})">
          <text x={-8} y={0} text-anchor="end" class="tick">{year}</text>
          <line x1={0} x2={inner} y1={0.5} y2={0.5} stroke={ink.axis} />
          {#if s !== undefined}
            {#each ORDER as kind (kind)}
              <path
                d={s.counts
                  .filter((c) => c.milli >= LOW && c.milli <= HIGH && kindOf(c.milli) === kind)
                  .map((c) => `M${x(c.milli).toFixed(1)},0v${(-h(c.loans / s.loans)).toFixed(1)}`)
                  .join("")}
                stroke={KIND[kind].colour}
                stroke-width={narrow ? 1.25 : 2}
              />
            {/each}
            {#if shown?.row === i}
              <line
                x1={x(shown.milli)}
                x2={x(shown.milli)}
                y1={0}
                y2={-Math.max(3, h(shown.share))}
                stroke={ink.primary}
                stroke-width="2.5"
              />
            {/if}
            <!-- The middle half of the year's loans, and the median. -->
            <line
              x1={x(s.q1)}
              x2={x(s.q3)}
              y1={7}
              y2={7}
              stroke={ink.tinted}
              stroke-width="3"
              stroke-linecap="round"
            />
            <circle
              cx={x(s.median)}
              cy={7}
              r={3.5}
              fill={ink.hollow}
              stroke={ink.primary}
              stroke-width="1.5"
            />
          {:else if reading}
            <text x={inner / 2} y={-6} text-anchor="middle" class="tick">Reading {year}…</text>
          {/if}
        </g>
      {/each}
      <!-- The measure of a spike's height, in the empty corner above the first row's low rates. -->
      <g transform="translate({pad.left + 10},{pad.top})">
        <line y2={-h(SCALE)} stroke={ink.secondary} stroke-width="2" />
        <line x1={-3} x2={3} y1={-h(SCALE)} y2={-h(SCALE)} stroke={ink.secondary} />
        <text
          x={6}
          y={-h(SCALE) + 4}
          class="mark-label"
          fill={ink.primary}
          stroke={ink.surface}
          stroke-width="4"
          paint-order="stroke">{formatPercent(SCALE)} of loans</text
        >
      </g>
    </svg>
    {#if shown !== undefined}
      <Tip
        {...beside(pad.left + x(shown.milli), width)}
        top={Math.max(0, shown.y - 50)}
        title="{formatRate(shown.milli)} in {shown.s.year}"
        sub={KIND[kindOf(shown.milli)].label}
        facts={[
          { label: "Loans at this rate", value: formatCount(shown.loans) },
          { label: "Share of the year", value: shown.percent, strong: true },
          { label: "Rank in the year", value: shown.loans === 0 ? "none" : ordinal(shown.rank) },
          { label: "Year's median", value: formatRate(shown.s.median) },
        ]}
      />
    {/if}
  {/if}
</div>
