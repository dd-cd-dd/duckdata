<script lang="ts">
  // One panel: a line per state (and DC) through every May, on a log wage scale, with the nation in
  // bold. Both panels share the same span of the log scale, so the same vertical gap is the same
  // ratio between two states in either panel. The pointer picks the state nearest it in the year
  // under it; the pick is shared, so the other panel draws the same state.
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatChange, formatTimes } from "../format";
  import Tip from "../Tip.svelte";
  import {
    at,
    formatTick,
    formatHourly,
    type Floor,
    type Measure,
    type Place,
    type Pointed,
  } from "./load";

  let {
    floor,
    measure,
    title,
    domain,
    edges,
    pointed = $bindable(),
  }: {
    floor: Floor;
    measure: Measure;
    title: string;
    /** The log scale's wage range: the same ratio from bottom to top in both panels. */
    domain: readonly [number, number];
    /** States drawn in colour and named at the right end: fips → colour. */
    edges: ReadonlyMap<string, string>;
    pointed: Pointed | undefined;
  } = $props();

  const FONT = 11;
  const LINE = 13;
  const TICKS: Readonly<Record<Measure, readonly number[]>> = {
    p10: [8, 10, 12, 15, 18],
    median: [12, 15, 20, 25, 30],
  };

  let width = $state(0);
  const height = $derived(width < 420 ? 300 : 360);
  const padding = $derived({ left: 40, right: width < 420 ? 92 : 140, top: 10, bottom: 26 });
  const plotW = $derived(Math.max(0, width - padding.left - padding.right));
  const plotH = $derived(height - padding.top - padding.bottom);

  const xs = $derived(scaleLinear().domain([floor.from, floor.to]).range([0, plotW]));
  const ys = $derived(scaleLog().domain(domain).range([plotH, 0]));
  const years = $derived(floor.nation.points.map((p) => p.year));
  const yearTicks = $derived(
    years.filter((y) => y === floor.from || y === floor.to || y % (plotW < 300 ? 5 : 2) === 1),
  );

  const path = (place: Place): string =>
    place.points
      .map((p, i) => `${i === 0 ? "M" : "L"}${xs(p.year).toFixed(1)},${ys(p[measure]).toFixed(1)}`)
      .join("");

  // The band every state's line stays inside: its top edge left to right, then its bottom edge back.
  const edge = $derived(
    years.flatMap((year) => {
      const values = floor.states.flatMap((s) => at(s, year)?.[measure] ?? []);
      return values.length === 0
        ? []
        : [{ year, lo: Math.min(...values), hi: Math.max(...values) }];
    }),
  );
  const envelope = $derived.by(() => {
    const top = edge.map((e) => `${xs(e.year).toFixed(1)},${ys(e.hi).toFixed(1)}`);
    const bottom = edge.toReversed().map((e) => `${xs(e.year).toFixed(1)},${ys(e.lo).toFixed(1)}`);
    return `M${[...top, ...bottom].join("L")}Z`;
  });
  /** The band's width at either end, as the highest state's multiple of the lowest: "1.23×". */
  const widths = $derived(
    [edge[0], edge.at(-1)].flatMap((e) =>
      e ? [{ year: e.year, ratio: formatTimes(e.hi / e.lo, 2) }] : [],
    ),
  );

  const quiet = $derived(floor.states.filter((s) => !edges.has(s.fips)));
  const loud = $derived(floor.states.filter((s) => edges.has(s.fips)));
  const picked = $derived(floor.states.find((s) => s.fips === pointed?.fips));

  // End labels: the coloured states and the nation at the last May, nudged apart top-down to a
  // line's height, then pulled back up if the stack runs off the bottom.
  const labels = $derived.by(() => {
    const named = [...loud, floor.nation, ...(picked && !edges.has(picked.fips) ? [picked] : [])];
    const sorted = named
      .flatMap((place) => {
        const p = at(place, floor.to);
        return p ? [{ place, value: p[measure], y: ys(p[measure]) }] : [];
      })
      .toSorted((a, b) => a.y - b.y);
    const ys2: number[] = [];
    for (const [i, l] of sorted.entries())
      ys2.push(Math.max(l.y, (ys2[i - 1] ?? -Infinity) + LINE));
    const over = Math.max(0, (ys2.at(-1) ?? 0) - plotH - 4);
    return sorted.map((l, i) => ({ ...l, ly: (ys2[i] ?? l.y) - over }));
  });

  function onpointermove(e: PointerEvent) {
    const svg = e.currentTarget;
    if (!(svg instanceof SVGSVGElement)) return;
    const box = svg.getBoundingClientRect();
    const [px, py] = [e.clientX - box.left - padding.left, e.clientY - box.top - padding.top];
    const year = Math.round(xs.invert(Math.min(plotW, Math.max(0, px))));
    let best: Place | undefined;
    let gap = Infinity;
    for (const s of floor.states) {
      const p = at(s, year);
      const d = p ? Math.abs(ys(p[measure]) - py) : Infinity;
      if (d < gap) [best, gap] = [s, d];
    }
    pointed = best && gap <= 16 ? { fips: best.fips, year, measure } : undefined;
  }

  const tipPoint = $derived(
    picked && pointed?.measure === measure ? at(picked, pointed.year) : undefined,
  );
  const first = $derived(picked ? at(picked, floor.from) : undefined);
  const rank = $derived.by(() => {
    const [p, year] = [tipPoint, pointed?.year];
    if (p === undefined || year === undefined) return 0;
    return (
      floor.states.filter((s) => (at(s, year)?.[measure] ?? -Infinity) > p[measure]).length + 1
    );
  });
  /** "Highest", "3rd highest", "2nd lowest": counted from the nearer end. */
  const standing = (r: number, n: number): string => {
    const [k, end] = r <= (n + 1) / 2 ? [r, "highest"] : [n - r + 1, "lowest"];
    const suffix =
      k % 100 >= 11 && k % 100 <= 13 ? "th" : (["th", "st", "nd", "rd"][k % 10] ?? "th");
    return k === 1
      ? `${end.charAt(0).toUpperCase()}${end.slice(1)}`
      : `${String(k)}${suffix} ${end}`;
  };
  const nationAt = $derived(pointed ? at(floor.nation, pointed.year) : undefined);
</script>

<figure class="min-w-0 space-y-1">
  <figcaption class="text-sm">
    <p class="font-medium">{title}</p>
    <p class="text-secondary">
      Highest state ÷ lowest: {widths.map((w) => `${w.ratio} in ${String(w.year)}`).join(", ")}
    </p>
  </figcaption>
  <div bind:clientWidth={width} style:height="{height}px" class="relative">
    {#if width > 0}
      <svg
        {width}
        {height}
        role="img"
        aria-label="{title}: a line per state, {floor.from} to {floor.to}"
        {onpointermove}
        onpointerdown={onpointermove}
        onpointerleave={() => (pointed = undefined)}
        class="block touch-pan-y"
      >
        <g transform="translate({padding.left},{padding.top})">
          {#each TICKS[measure].filter((t) => t >= domain[0] && t <= domain[1]) as t (t)}
            <line x1={0} x2={plotW} y1={ys(t)} y2={ys(t)} stroke={ink.hairline} />
            <text
              x={-8}
              y={ys(t)}
              dy="0.32em"
              text-anchor="end"
              font-size={FONT}
              fill={ink.secondary}>{formatTick(t)}</text
            >
          {/each}
          {#each yearTicks as y (y)}
            <text
              x={xs(y)}
              y={plotH + 18}
              text-anchor="middle"
              font-size={FONT}
              fill={ink.secondary}>{y}</text
            >
          {/each}
          <line x1={0} x2={plotW} y1={plotH} y2={plotH} stroke={ink.axis} />
          <path d={envelope} fill={ink.track} />
          {#each quiet as s (s.fips)}
            <path d={path(s)} fill="none" stroke={ink.axis} stroke-width="1" />
          {/each}
          {#each loud as s (s.fips)}
            <path d={path(s)} fill="none" stroke={edges.get(s.fips)} stroke-width="1.5" />
          {/each}
          <path d={path(floor.nation)} fill="none" stroke={ink.surface} stroke-width="5" />
          <path d={path(floor.nation)} fill="none" stroke={ink.primary} stroke-width="2.5" />
          {#if picked}
            <path d={path(picked)} fill="none" stroke={ink.surface} stroke-width="5" />
            <path
              d={path(picked)}
              fill="none"
              stroke={edges.get(picked.fips) ?? ink.tinted}
              stroke-width="2.5"
            />
            {@const p = pointed && at(picked, pointed.year)}
            {#if pointed && p}
              <line
                x1={xs(pointed.year)}
                x2={xs(pointed.year)}
                y1={0}
                y2={plotH}
                stroke={ink.axis}
                stroke-dasharray="2 2"
              />
              <circle
                cx={xs(pointed.year)}
                cy={ys(p[measure])}
                r="4"
                fill={edges.get(picked.fips) ?? ink.tinted}
                stroke={ink.surface}
                stroke-width="2"
              />
            {/if}
          {/if}
          {#each labels as l (l.place.fips)}
            <line x1={plotW + 2} x2={plotW + 8} y1={l.y} y2={l.ly} stroke={ink.axis} />
            <text
              x={plotW + 10}
              y={l.ly}
              dy="0.32em"
              font-size={FONT}
              font-weight={l.place.fips === "00" || l.place.fips === picked?.fips ? 600 : 400}
              fill={ink.primary}
              >{l.place.fips === "00" ? "US" : l.place.name}
              {#if width >= 420}<tspan fill={ink.secondary} font-weight="400"
                  >{formatHourly(l.value)}</tspan
                >{/if}</text
            >
          {/each}
        </g>
      </svg>
      {#if picked && pointed && tipPoint}
        {@const left = padding.left + xs(pointed.year)}
        <Tip
          width={240}
          top={Math.min(padding.top + ys(tipPoint[measure]) + 14, height - 110)}
          left={left > width / 2 ? undefined : left + 12}
          right={left > width / 2 ? width - left + 12 : undefined}
        >
          <p class="font-semibold">{picked.name}, May {pointed.year}</p>
          <table class="mt-1 w-full tabular-nums">
            <thead>
              <tr class="text-secondary">
                <th></th>
                <th class="text-right font-normal">State</th>
                <th class="pl-3 text-right font-normal">US</th>
              </tr>
            </thead>
            <tbody>
              {#each [["p10", "10th percentile"], ["median", "Median"]] as const as [m, label] (m)}
                <tr class={["whitespace-nowrap", m === measure && "font-semibold"]}>
                  <td>{label}</td>
                  <td class="pl-3 text-right">{formatHourly(tipPoint[m])}</td>
                  <td class="pl-3 text-right text-secondary"
                    >{nationAt ? formatHourly(nationAt[m]) : "–"}</td
                  >
                </tr>
              {/each}
            </tbody>
          </table>
          <p class="mt-1 text-secondary">
            {standing(rank, floor.states.length)}
            {measure === "p10" ? "floor" : "median"} of {floor.states.length} states
          </p>
          {#if first && pointed.year !== floor.from}
            <p class="mt-1 text-secondary">
              Since {floor.from}: floor {formatChange(tipPoint.p10 / first.p10)}, median
              {formatChange(tipPoint.median / first.median)}
            </p>
          {/if}
        </Tip>
      {/if}
    {/if}
  </div>
</figure>
