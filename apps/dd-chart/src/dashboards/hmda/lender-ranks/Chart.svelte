<script lang="ts">
  import { chartFont, TEXT } from "../../../font";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { AGENCIES, LENDER_KINDS } from "../data";
  import { formatCount, ordinal } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing } from "../ui";
  import { formatShare, TOP, type Filing, type Lender, type Ranks } from "./load";

  let { ranks }: { ranks: Ranks } = $props();

  let width = $state(0);
  const narrow = $derived(width < 560);
  const height = $derived(narrow ? 400 : 470);
  /** The least distance between two names' baselines. */
  const GAP = 14;

  const first = $derived(ranks.years[0]?.year ?? 0);
  const last = $derived(ranks.years.at(-1)?.year ?? 1);
  /** Every point drawn, the latest year's first lender foremost. */
  const points = $derived(
    ranks.lenders.flatMap((lender) => lender.filings.map((filing) => ({ lender, filing }))),
  );
  const deepest = $derived(Math.max(...points.map((p) => p.filing.rank)) * 1.12);

  /** The lenders named: those in colour and, where there is room, the rest of the latest top ten. */
  const named = $derived(
    ranks.lenders.filter(
      (l) => l.lead || (!narrow && l.latest.year === last && l.latest.rank <= TOP),
    ),
  );

  // Right-hand labels need their measured width; the plot takes what is left.
  const canvas = document.createElement("canvas").getContext("2d");
  const labelWidth = $derived.by(() => {
    if (canvas) canvas.font = `${String(TEXT.markLabel)}px ${chartFont()}`;
    return Math.max(
      ...named.map(({ latest: { name } }) => canvas?.measureText(name).width ?? name.length * 7),
    );
  });
  const pad = $derived({ top: 26, right: labelWidth + 18, bottom: 26, left: 30 });

  const x = $derived(
    scaleLinear()
      .domain([first, last])
      .range([pad.left + 6, Math.max(pad.left + 7, width - pad.right)]),
  );
  // Log rank: the climb from 10th to 1st gets the room it matters for, and a fall to the 30s or
  // 100th still fits.
  const y = $derived(
    scaleLog()
      .domain([0.85, deepest])
      .range([pad.top, height - pad.bottom]),
  );
  const yTicks = $derived(
    [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000].filter((t) => t <= deepest),
  );

  /** A lender's line, broken at any year it did not file. */
  const path = ({ filings }: Lender): string =>
    filings
      .map((f, i) => {
        const joined = filings[i - 1]?.year === f.year - 1;
        return `${joined ? "L" : "M"}${x(f.year).toFixed(1)},${y(f.rank).toFixed(1)}`;
      })
      .join("");

  // Each name at its line's last point, nudged apart where ranks crowd: halfway between pushing all
  // of them down to a gap and pushing all of them up.
  const labels = $derived.by(() => {
    const placed = named
      .map((lender) => ({ lender, filing: lender.latest, y: 0 }))
      .toSorted((a, b) => a.filing.rank - b.filing.rank);
    let [floor, ceiling] = [-Infinity, Infinity];
    for (const p of placed) p.y = floor = Math.max(y(p.filing.rank), floor + GAP);
    for (const p of placed.toReversed()) {
      ceiling = Math.min(y(p.filing.rank), ceiling - GAP);
      p.y = (p.y + ceiling) / 2;
    }
    return placed;
  });

  /** The lender and year the pointer or keyboard is on. */
  let pick = $state.raw<{ readonly lender: Lender; readonly filing: Filing }>();

  /** Over the names, the one nearest in height; else the nearest point, height counting for more. */
  function nearest({ offsetX, offsetY }: PointerEvent) {
    if (offsetX > x(last) + 4)
      return labels.reduce((best, l) =>
        Math.abs(l.y - offsetY) < Math.abs(best.y - offsetY) ? l : best,
      );
    const far = ({ filing }: { filing: Filing }) =>
      Math.hypot((x(filing.year) - offsetX) / 3, y(filing.rank) - offsetY);
    return points.reduce((best, p) => (far(p) < far(best) ? p : best));
  }

  const STEPS: Readonly<Record<string, number>> = {
    ArrowLeft: -1,
    ArrowRight: 1,
    ArrowUp: -1,
    ArrowDown: 1,
  };
  const start = $derived(points.find((p) => p.filing === p.lender.latest));
  /** Left and right move along the lender's years, up and down through the year's ranking. */
  function onkeydown(e: KeyboardEvent) {
    const step = STEPS[e.key];
    const now = pick ?? start;
    if (step === undefined || now === undefined) return;
    e.preventDefault();
    const line =
      e.key === "ArrowLeft" || e.key === "ArrowRight"
        ? points.filter((p) => p.lender === now.lender)
        : points
            .filter((p) => p.filing.year === now.filing.year)
            .toSorted((a, b) => a.filing.rank - b.filing.rank);
    pick = line[line.findIndex((p) => p.filing === now.filing) + step] ?? now;
  }

  const stroke = (lender: Lender): string =>
    lender.lead ? LENDER_KINDS[lender.latest.kind].fill : ink.axis;

  /** The names a lender filed under, with their years, where it has had more than one. */
  function aliases({ filings }: Lender): string {
    const runs: { name: string; from: number; to: number }[] = [];
    for (const { name, year } of filings) {
      const run = runs.at(-1);
      if (run?.name.toLowerCase() === name.toLowerCase()) run.to = year;
      else runs.push({ name, from: year, to: year });
    }
    return runs.length < 2
      ? ""
      : runs
          .map(
            ({ name, from, to }) =>
              `${name} (${from === to ? "" : `${String(from)}–`}${String(to)})`,
          )
          .join(", ");
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="grid"
      aria-roledescription="bump chart"
      tabindex="0"
      aria-label="Rank by records filed, {first} to {last}, of every lender ever in a year's top {TOP}. Arrow keys move between years and lenders."
      class="{FOCUS} touch-pan-y"
      {...pointing(
        () => (pick = undefined),
        (e) => (pick = nearest(e)),
      )}
      onfocus={() => (pick ??= start)}
      {onkeydown}
    >
      <text x="0" y="12" class="axis-title">Rank by records filed (log scale)</text>
      {#each yTicks as t (t)}
        <line x1={pad.left} x2={x(last)} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick">{t}</text>
      {/each}
      {#each x.ticks(Math.min(ranks.years.length, (x(last) - x(first)) / 18)) as year (year)}
        <text x={x(year)} y={height - pad.bottom + 18} text-anchor="middle" class="tick"
          >{narrow ? `’${String(year).slice(2)}` : year}</text
        >
      {/each}
      <!-- Context lines first, in grey; the first and last years' top five over them, in colour. -->
      {#each ranks.lenders.toSorted((a, b) => Number(a.lead) - Number(b.lead)) as lender (lender.lei)}
        <g opacity={pick && pick.lender !== lender ? 0.18 : 1}>
          <path
            d={path(lender)}
            fill="none"
            stroke={stroke(lender)}
            stroke-width={lender.lead ? 2 : 1.5}
            stroke-linejoin="round"
            stroke-linecap="round"
          />
          <circle
            cx={x(lender.latest.year)}
            cy={y(lender.latest.rank)}
            r={lender.lead ? 4 : 3}
            fill={stroke(lender)}
          />
        </g>
      {/each}
      {#each labels as { lender, filing, y: at } (lender.lei)}
        <text
          x={x(filing.year) + 9}
          y={at}
          dy="0.32em"
          class={[
            "mark-label",
            lender.lead || pick?.lender === lender ? "fill-ink" : "fill-secondary",
            pick?.lender === lender && "font-semibold",
          ]}
          opacity={pick && pick.lender !== lender ? 0.35 : 1}>{filing.name}</text
        >
      {/each}
      {#if pick}
        {@const { fill } = LENDER_KINDS[pick.lender.latest.kind]}
        <!-- The picked lender on top, a dot and rank at every year it filed. -->
        <path
          d={path(pick.lender)}
          fill="none"
          stroke={fill}
          stroke-width="3"
          stroke-linejoin="round"
          stroke-linecap="round"
        />
        {#each pick.lender.filings as f (f.year)}
          <circle cx={x(f.year)} cy={y(f.rank)} r={f === pick.filing ? 5.5 : 4} {fill} />
          <!-- The last year's rank ends at its dot, clear of the names. -->
          <text
            x={x(f.year) + (f.year === last ? 4 : 0)}
            y={y(f.rank) - 10}
            text-anchor={f.year === last ? "end" : "middle"}
            class="mark-label fill-ink font-semibold tabular-nums"
            stroke={ink.surface}
            stroke-width="3"
            paint-order="stroke">{f.rank}</text
          >
        {/each}
      {/if}
    </svg>
  {/if}
  <p class="sr-only" aria-live="polite">
    {#if pick}
      {pick.lender.latest.name}, {pick.filing.year}: {ordinal(pick.filing.rank)},
      {formatCount(pick.filing.records)} records
    {/if}
  </p>
  {#if pick}
    {@const { lender, filing } = pick}
    {@const { name, kind } = lender.latest}
    {@const others = aliases(lender)}
    {@const upper = y(filing.rank) < height / 2}
    <!-- Clear of the picked line: at the plot's far edge, or below the plot on a phone. -->
    <Tip
      {...beside(x(filing.year), width)}
      top={narrow ? height : upper ? undefined : 0}
      bottom={!narrow && upper ? pad.bottom : undefined}
      title={name}
      sub="{LENDER_KINDS[kind].label} · supervised by {AGENCIES[filing.agency]}"
    >
      <table>
        <thead class="text-secondary">
          <tr>
            <th class="pr-3 text-left font-normal">Year</th>
            <th class="pr-3 text-right font-normal">Rank</th>
            <th class="pr-3 text-right font-normal">Records</th>
            <th class="text-right font-normal">Of all</th>
          </tr>
        </thead>
        <tbody>
          {#each ranks.years as yr (yr.year)}
            {@const f = lender.filings.find((g) => g.year === yr.year)}
            <tr class={f === filing ? "font-semibold" : ""}>
              <td class="pr-3">{yr.year}</td>
              {#if f}
                <td class="pr-3 text-right">{ordinal(f.rank)}</td>
                <td class="pr-3 text-right">{formatCount(f.records)}</td>
                <td class="text-right">{formatShare(f.records / yr.records)}</td>
              {:else}
                <td class="text-right text-secondary" colspan="3">did not file</td>
              {/if}
            </tr>
          {/each}
        </tbody>
      </table>
      {#if others !== ""}
        <p class="mt-1.5 max-w-72 whitespace-normal text-secondary">Filed as {others}</p>
      {/if}
    </Tip>
  {/if}
</div>
