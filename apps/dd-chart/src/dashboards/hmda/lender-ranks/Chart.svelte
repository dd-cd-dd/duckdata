<script lang="ts">
  import { chartFont } from "../../../font";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { AGENCIES, LENDER_KINDS } from "../data";
  import { formatCount, ordinal } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { formatShare, type Filing, type Lender, type Ranks } from "./load";

  let { ranks }: { ranks: Ranks } = $props();

  let width = $state(0);
  const narrow = $derived(width < 560);
  const height = $derived(narrow ? 400 : 470);
  const LABEL = { size: 12, gap: 13 };

  const first = $derived(ranks.years[0]?.year ?? 0);
  const last = $derived(ranks.years.at(-1)?.year ?? 1);
  const deepest = $derived(Math.max(...ranks.lenders.flatMap((l) => l.filings.map((f) => f.rank))));

  // Right-hand labels need their measured width; the plot takes what is left.
  const canvas = document.createElement("canvas").getContext("2d");
  const labelWidth = $derived.by(() => {
    if (canvas) canvas.font = `${String(LABEL.size)}px ${chartFont()}`;
    return Math.max(
      ...ranks.lenders.map((l) => canvas?.measureText(l.label).width ?? l.label.length * 7),
    );
  });
  const pad = $derived({ top: 22, right: labelWidth + 18, bottom: 26, left: 30 });

  const x = $derived(
    scaleLinear()
      .domain([first, last])
      .range([pad.left + 6, Math.max(pad.left + 7, width - pad.right)]),
  );
  // Log rank: the climb from 10th to 1st gets the room it matters for, and a fall to the 30s or
  // 100th still fits.
  const y = $derived(
    scaleLog()
      .domain([0.85, deepest * 1.12])
      .range([pad.top, height - pad.bottom]),
  );
  const yTicks = $derived([1, 2, 3, 5, 10, 20, 50, 100].filter((t) => t <= deepest * 1.12));
  const years = $derived(ranks.years.map((yr) => yr.year));

  /** A lender's line, broken at any year it did not file. */
  function path(lender: Lender): string {
    let d = "";
    let prev: Filing | undefined;
    for (const f of lender.filings) {
      d += `${prev?.year === f.year - 1 ? "L" : "M"}${x(f.year).toFixed(1)},${y(f.rank).toFixed(1)}`;
      prev = f;
    }
    return d;
  }

  // Each line's name at its last point, nudged apart where ranks crowd: pushed down to a gap, then
  // back up from the bottom.
  const labels = $derived.by(() => {
    const placed = ranks.lenders
      .map((lender) => ({ lender, x: x(lender.latest.year) + 9, at: y(lender.latest.rank), y: 0 }))
      .toSorted((a, b) => a.at - b.at);
    const bottom = height - pad.bottom + 10;
    // Labels share a column only when they end in the same year.
    for (const column of new Set(placed.map((p) => p.lender.latest.year))) {
      const group = placed.filter((p) => p.lender.latest.year === column);
      let floor = -Infinity;
      for (const p of group) floor = p.y = Math.max(p.at, floor + LABEL.gap);
      let ceiling = bottom + LABEL.gap;
      for (const p of group.toReversed()) ceiling = p.y = Math.min(p.y, ceiling - LABEL.gap);
    }
    return placed;
  });

  // The lender and year the pointer or keyboard is on.
  let pick = $state<{ readonly lei: string; readonly year: number }>();
  const picked = $derived(pick && ranks.lenders.find((l) => l.lei === pick?.lei));
  const pickedFiling = $derived(picked?.filings.find((f) => f.year === pick?.year));

  function nearest(px: number, py: number) {
    // Over the labels: the label nearest in height.
    if (px > x(last) + 4) {
      const label = labels.reduce((best, l) =>
        Math.abs(l.y - py) < Math.abs(best.y - py) ? l : best,
      );
      return { lei: label.lender.lei, year: label.lender.latest.year };
    }
    let best = { lei: "", year: 0, d: Infinity };
    for (const lender of ranks.lenders)
      for (const f of lender.filings) {
        const d = ((x(f.year) - px) / 3) ** 2 + (y(f.rank) - py) ** 2;
        if (d < best.d) best = { lei: lender.lei, year: f.year, d };
      }
    return best.d === Infinity ? undefined : { lei: best.lei, year: best.year };
  }

  function onkeydown(e: KeyboardEvent) {
    const now = pick ?? { lei: ranks.lenders[0]?.lei ?? "", year: last };
    const lender = ranks.lenders.find((l) => l.lei === now.lei);
    if (lender === undefined) return;
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      const step = e.key === "ArrowLeft" ? -1 : 1;
      const i = lender.filings.findIndex((f) => f.year === now.year);
      const next = lender.filings[Math.max(0, Math.min(lender.filings.length - 1, i + step))];
      if (next) pick = { lei: lender.lei, year: next.year };
    } else if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      // The lender next above or below in that year's ranking, among those drawn.
      const here = lender.filings.find((f) => f.year === now.year)?.rank ?? 0;
      const that = ranks.lenders
        .flatMap((l) => l.filings.filter((f) => f.year === now.year).map((f) => ({ l, f })))
        .filter(({ f }) => (e.key === "ArrowUp" ? f.rank < here : f.rank > here))
        .toSorted((a, b) => (e.key === "ArrowUp" ? b.f.rank - a.f.rank : a.f.rank - b.f.rank))[0];
      if (that) pick = { lei: that.l.lei, year: now.year };
    } else return;
    e.preventDefault();
  }

  const stroke = (lender: Lender): string =>
    lender.lead ? LENDER_KINDS[lender.kind].fill : ink.axis;
  const said = $derived(
    picked && pickedFiling
      ? `${picked.label}, ${String(pickedFiling.year)}: ${ordinal(pickedFiling.rank)}, ${formatCount(pickedFiling.records)} records`
      : "",
  );
  /** The names a lender filed under, with their years, where they differ from the latest. */
  function aliases(lender: Lender): string[] {
    const runs: { name: string; from: number; to: number }[] = [];
    for (const f of lender.filings) {
      const run = runs.at(-1);
      if (run?.name.toLowerCase() === f.name.toLowerCase()) run.to = f.year;
      else runs.push({ name: f.name, from: f.year, to: f.year });
    }
    return runs.length <= 1
      ? []
      : runs.map(
          (r) =>
            `${r.name} (${r.from === r.to ? String(r.from) : `${String(r.from)}–${String(r.to)}`})`,
        );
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
      aria-label="Rank by records filed, {String(first)} to {String(
        last,
      )}, of every lender ever in a year's top ten. Arrow keys move between years and lenders."
      class="{FOCUS} touch-pan-y"
      onpointermove={(e) => (pick = nearest(e.offsetX, e.offsetY))}
      onpointerleave={() => (pick = undefined)}
      onfocus={() => (pick ??= { lei: ranks.lenders[0]?.lei ?? "", year: last })}
      onblur={() => (pick = undefined)}
      {onkeydown}
    >
      <text x={4} y={10} class="fill-secondary text-[11px]">Rank</text>
      {#each yTicks as t (t)}
        <line x1={pad.left} x2={x(last)} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        <text
          x={pad.left - 6}
          y={y(t)}
          dy="0.32em"
          text-anchor="end"
          class="fill-secondary text-[11px] tabular-nums">{t}</text
        >
      {/each}
      {#each years as yr (yr)}
        <text
          x={x(yr)}
          y={height - pad.bottom + 18}
          text-anchor="middle"
          class="fill-secondary text-[11px] tabular-nums"
          >{narrow && yr !== first && yr !== last ? `’${String(yr).slice(2)}` : yr}</text
        >
      {/each}
      <!-- Context lines first, in grey; the first and last years' top five over them, in colour
           with a black edge, as the banks' is nearly as light as the page. -->
      {#each ranks.lenders.toSorted((a, b) => Number(a.lead) - Number(b.lead)) as lender (lender.lei)}
        {@const dim = picked !== undefined && picked !== lender}
        <g opacity={dim ? 0.18 : 1}>
          {#if lender.lead}
            <path
              d={path(lender)}
              fill="none"
              stroke={ink.primary}
              stroke-width="3.5"
              stroke-linejoin="round"
              stroke-linecap="round"
            />
          {/if}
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
            stroke={lender.lead ? ink.primary : "none"}
          />
        </g>
      {/each}
      {#each labels as label (label.lender.lei)}
        <text
          x={label.x}
          y={label.y}
          dy="0.32em"
          class={[
            "text-[12px]",
            picked === label.lender
              ? "fill-ink font-semibold"
              : label.lender.lead
                ? "fill-ink"
                : "fill-secondary",
          ]}
          opacity={picked === undefined || picked === label.lender ? 1 : 0.35}
          >{label.lender.label}</text
        >
      {/each}
      {#if picked}
        <!-- The picked lender on top, a dot and rank at every year it filed. -->
        <path
          d={path(picked)}
          fill="none"
          stroke={ink.primary}
          stroke-width="5"
          stroke-linejoin="round"
          stroke-linecap="round"
        />
        <path
          d={path(picked)}
          fill="none"
          stroke={LENDER_KINDS[picked.kind].fill}
          stroke-width="3"
          stroke-linejoin="round"
          stroke-linecap="round"
        />
        {#each picked.filings as f (f.year)}
          <circle
            cx={x(f.year)}
            cy={y(f.rank)}
            r={f.year === pick?.year ? 5.5 : 4}
            fill={LENDER_KINDS[picked.kind].fill}
            stroke={ink.primary}
          />
          <text
            x={x(f.year)}
            y={y(f.rank) - 10}
            text-anchor="middle"
            class="fill-ink text-[11px] font-semibold tabular-nums"
            stroke={ink.surface}
            stroke-width="3"
            paint-order="stroke">{f.rank}</text
          >
        {/each}
      {/if}
    </svg>
  {/if}
  <p class="sr-only" aria-live="polite">{said}</p>
  {#if picked && pickedFiling}
    {@const others = aliases(picked)}
    {@const py = y(pickedFiling.rank)}
    <Tip
      {...beside(x(pickedFiling.year), width)}
      top={py < height / 2 ? py + 16 : undefined}
      bottom={py < height / 2 ? undefined : height - py + 16}
      title={picked.label}
      sub="{LENDER_KINDS[picked.kind].label} · supervised by {AGENCIES[pickedFiling.agency]}"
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
            {@const f = picked.filings.find((g) => g.year === yr.year)}
            <tr class={yr.year === pickedFiling.year ? "font-semibold" : ""}>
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
      {#if others.length > 0}
        <p class="mt-1.5 max-w-72 whitespace-normal text-secondary">Filed as {others.join(", ")}</p>
      {/if}
    </Tip>
  {/if}
</div>
