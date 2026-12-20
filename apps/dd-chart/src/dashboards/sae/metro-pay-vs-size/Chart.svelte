<script lang="ts">
  // One dot per metro, in one of two views. "size": jobs on a log x, hourly pay on a log y, so the
  // trend is a straight line and a dot's height above or below it is the same percentage anywhere.
  // "trend": that percentage on x, one swarm per region, so the regions' offsets read side by side.
  import { chartFont } from "../../../font";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatChange, formatCompact, formatCount, formatDollars, formatHours } from "../format";
  import { swarm as pack } from "../stats";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { ROWS, paint, regionName, type Metro, type PayVsSize, type View } from "./model";

  let { data, view }: { data: PayVsSize; view: View } = $props();

  const FONT = 11;
  const R = 3.5;
  const SIZE_TICKS = [2e4, 5e4, 1e5, 2e5, 5e5, 1e6, 2e6, 5e6, 1e7];
  const PAY_TICKS = [15, 20, 25, 30, 40, 50];
  const GAP_TICKS = [-0.4, -0.2, 0, 0.2, 0.4];

  let width = $state(0);
  // The sm breakpoint less the page's padding, so the loading placeholder can match the height.
  const narrow = $derived(width < 608);
  const padding = $derived(
    view === "size"
      ? { left: 44, right: 12, top: 20, bottom: 36 }
      : { left: narrow ? 84 : 100, right: 12, top: 8, bottom: 36 },
  );
  const plotW = $derived(Math.max(0, width - padding.left - padding.right));
  const us = $derived(data.metros.filter((m) => m.region !== "Territory"));
  const trend = (jobs: number) => Math.exp(data.fit.intercept + data.fit.slope * Math.log(jobs));
  const span = $derived<[number, number]>([
    Math.min(...us.map((m) => m.jobs)),
    Math.max(...us.map((m) => m.jobs)),
  ]);

  // Size view scales.
  const sizeH = $derived(narrow ? 360 : 440);
  const xJobs = $derived(scaleLog().domain([1.2e4, 1.3e7]).range([0, plotW]));
  const yPay = $derived(scaleLog().domain([13.5, 58]).range([sizeH, 0]));

  // Trend view: x is ln(1 + gap), so +25% and −20% sit the same distance either side of the line.
  const xGap = $derived(
    scaleLinear()
      .domain([
        Math.log(Math.min(0.55, ...data.metros.map((m) => 1 + m.gap - 0.02))),
        Math.log(Math.max(1.55, ...data.metros.map((m) => 1 + m.gap + 0.02))),
      ])
      .range([0, plotW]),
  );
  /** Each region's swarm: dots packed outward from the row's centre line in order of x. */
  const swarm = $derived.by(() => {
    const rows = ROWS.map((region) => {
      const metros = data.metros
        .filter((m) => m.region === region)
        .toSorted((p, q) => p.gap - q.gap);
      const xs = metros.map((m) => xGap(Math.log1p(m.gap)));
      const dys = pack(xs, 2 * R + 1);
      const placed = metros.map((metro, i) => ({ metro, x: xs[i] ?? 0, dy: dys[i] ?? 0 }));
      const reach = Math.max(R, ...placed.map((p) => Math.abs(p.dy) + R));
      return { region, placed, reach };
    });
    let top = 0;
    return rows.map((row) => {
      const height = Math.max(44, 2 * row.reach + 12);
      const out = { ...row, top, mid: top + height / 2, height };
      top += height;
      return out;
    });
  });
  const trendH = $derived(swarm.reduce((s, row) => s + row.height, 0));
  const plotH = $derived(view === "size" ? sizeH : trendH);
  const height = $derived(plotH + padding.top + padding.bottom);

  /** Every metro's place in the current view, in plot pixels. */
  interface Point {
    readonly metro: Metro;
    readonly px: number;
    readonly py: number;
  }
  const points = $derived.by((): Point[] =>
    view === "size"
      ? // Grey under the two hues.
        data.metros
          .toSorted((p, q) => paint(p.region).order - paint(q.region).order)
          .map((metro) => ({ metro, px: xJobs(metro.jobs), py: yPay(metro.pay) }))
      : swarm.flatMap((row) =>
          row.placed.map((p) => ({ metro: p.metro, px: p.x, py: row.mid + p.dy })),
        ),
  );

  let measure: CanvasRenderingContext2D | null = null;
  function textWidth(text: string): number {
    measure ??= document.createElement("canvas").getContext("2d");
    if (measure === null) return text.length * FONT * 0.56;
    measure.font = `${String(FONT)}px ${chartFont()}`;
    return measure.measureText(text).width;
  }

  interface Label {
    readonly metro: Metro;
    readonly x: number;
    readonly y: number;
    readonly anchor: "start" | "end";
  }
  type Box = readonly [number, number, number, number];

  /** Whether a label box crosses the size view's trend line (or, in the trend view, the zero line). */
  function crossesTrend([x0, y0, x1, y1]: Box): boolean {
    if (view === "trend") return x0 <= xGap(0) && x1 >= xGap(0);
    const [from, to] = [Math.max(x0, xJobs(span[0])), Math.min(x1, xJobs(span[1]))];
    if (from > to) return false;
    const [ya, yb] = [from, to].map((x) => yPay(trend(xJobs.invert(x))));
    return ya !== undefined && yb !== undefined && Math.min(ya, yb) <= y1 && Math.max(ya, yb) >= y0;
  }

  // Size view: the two largest metros, San Juan, then the places furthest off the trend weighted to
  // the bigger ones a reader knows. Trend view: each region's two furthest above and below. Each
  // takes the spot beside its dot over the fewest other dots that overlaps no label or labelled dot
  // and stays in the plot, and is dropped if there is none.
  const labels = $derived.by((): Label[] => {
    if (plotW === 0) return [];
    const weight = (m: Metro) => Math.abs(Math.log1p(m.gap)) * (Math.log10(m.jobs) - 3.5);
    const candidates =
      view === "size"
        ? [
            ...data.metros.slice(0, 2),
            ...data.metros.filter((m) => m.region === "Territory").slice(0, 1),
            ...us.toSorted((p, q) => weight(q) - weight(p)).slice(0, 22),
          ]
        : swarm.flatMap((row) => {
            const byGap = row.placed.map((p) => p.metro);
            return row.region === "Territory"
              ? byGap.toSorted((p, q) => q.jobs - p.jobs).slice(0, 1)
              : [...byGap.slice(-2).reverse(), ...byGap.slice(0, 2)];
          });
    const unique = candidates.filter((m, i, all) => all.indexOf(m) === i);
    const at = new Map(points.map((p) => [p.metro, p]));
    const taken: { readonly box: Box; readonly metro: Metro | undefined }[] = unique.flatMap(
      (m) => {
        const p = at.get(m);
        return p ? [{ box: [p.px - R, p.py - R, p.px + R, p.py + R], metro: m }] : [];
      },
    );
    const placed: Label[] = [];
    for (const metro of unique) {
      const p = at.get(metro);
      if (p === undefined) continue;
      const w = textWidth(metro.short);
      const lean = view === "size" ? (metro.gap >= 0 ? -10 : 10) : -10;
      const right: Label[] = [
        { metro, x: p.px + R + 3, y: p.py, anchor: "start" },
        { metro, x: p.px + R, y: p.py + lean, anchor: "start" },
        { metro, x: p.px + R, y: p.py - lean, anchor: "start" },
      ];
      const left: Label[] = [
        { metro, x: p.px - R - 3, y: p.py, anchor: "end" },
        { metro, x: p.px - R, y: p.py + lean, anchor: "end" },
        { metro, x: p.px - R, y: p.py - lean, anchor: "end" },
      ];
      const spots = view === "trend" && metro.gap < 0 ? [...left, ...right] : [...right, ...left];
      const best = spots
        .map((s) => {
          const x0 = s.anchor === "start" ? s.x : s.x - w;
          const box: Box = [x0, s.y - 6, x0 + w, s.y + 6];
          return { label: s, box };
        })
        .filter(
          ({ box: [x0, y0, x1, y1] }) =>
            x0 >= 0 &&
            x1 <= plotW &&
            y0 >= 0 &&
            y1 <= plotH &&
            taken.every(
              ({ box: b, metro: m }) =>
                m === metro || x1 < b[0] || x0 > b[2] || y1 < b[1] || y0 > b[3],
            ),
        )
        .map((f) => ({
          ...f,
          covered:
            points.filter(
              (q) =>
                q.px >= f.box[0] - R &&
                q.px <= f.box[2] + R &&
                q.py >= f.box[1] - R &&
                q.py <= f.box[3] + R,
            ).length + (crossesTrend(f.box) ? 8 : 0),
        }))
        .reduce<{ label: Label; box: Box; covered: number } | undefined>(
          (b, f) => (b === undefined || f.covered < b.covered ? f : b),
          undefined,
        );
      // A label that would bury more than a few dots, or cross the line, is left to the tooltip.
      if (best !== undefined && best.covered <= 4) {
        placed.push(best.label);
        taken.push({ box: best.box, metro: undefined });
      }
    }
    return placed;
  });

  // The metro under the pointer, or stepped to from the keyboard, left to right.
  const steps = $derived(points.toSorted((p, q) => p.px - q.px || p.py - q.py));
  let active = $state.raw<Metro>();
  const hovered = $derived(points.find((p) => p.metro === active));

  function move(e: PointerEvent) {
    const box = e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : null;
    if (box === null) return;
    const [x, y] = [e.clientX - box.left - padding.left, e.clientY - box.top - padding.top];
    let best: { metro: Metro; d: number } | undefined;
    for (const p of points) {
      const d = Math.hypot(p.px - x, p.py - y);
      if (d < (best?.d ?? 24)) best = { metro: p.metro, d };
    }
    active = best?.metro;
  }
</script>

<div bind:clientWidth={width} style:height="{height}px" class="font-chart relative">
  {#if width > 0}
    <input
      class="sr-only"
      type="range"
      min="0"
      max={Math.max(0, steps.length - 1)}
      value={Math.max(
        0,
        steps.findIndex((p) => p.metro === active),
      )}
      aria-label="Metros, left to right: arrow keys step through them"
      aria-valuetext={active
        ? `${active.name}: ${formatDollars(active.pay)} an hour, ${formatChange(active.gap, 0)} against the trend, ${formatCount(active.jobs)} jobs`
        : ""}
      oninput={(e) => {
        active = steps[e.currentTarget.valueAsNumber]?.metro;
      }}
      onblur={() => (active = undefined)}
    />
    <svg
      {width}
      {height}
      role="img"
      aria-label="Average hourly earnings against total nonfarm jobs for {data.metros
        .length} metros"
      class="touch-none select-none"
      onpointermove={move}
      onpointerleave={() => (active = undefined)}
    >
      <g transform="translate({padding.left},{padding.top})">
        {#if view === "size"}
          {#each SIZE_TICKS as t (t)}
            <text
              x={xJobs(t)}
              y={plotH + 16}
              text-anchor="middle"
              font-size={FONT}
              fill={ink.secondary}>{formatCompact(t)}</text
            >
          {/each}
          <text x={plotW} y={plotH + 32} text-anchor="end" font-size={FONT} fill={ink.secondary}
            >Total nonfarm jobs (log scale) →</text
          >
          {#each PAY_TICKS as t (t)}
            <line x1={0} x2={plotW} y1={yPay(t)} y2={yPay(t)} stroke={ink.hairline} />
            <text
              x={-8}
              y={yPay(t)}
              dy="0.32em"
              text-anchor="end"
              font-size={FONT}
              fill={ink.secondary}>${t}</text
            >
          {/each}
          <text x={-padding.left} y={-8} font-size={FONT} fill={ink.secondary}
            >Average hourly earnings (log scale)</text
          >
          <line
            x1={xJobs(span[0])}
            x2={xJobs(span[1])}
            y1={yPay(trend(span[0]))}
            y2={yPay(trend(span[1]))}
            stroke={ink.primary}
            stroke-width="1.5"
          />
          {#if hovered && hovered.metro.region !== "Territory"}
            <line
              x1={hovered.px}
              x2={hovered.px}
              y1={hovered.py}
              y2={yPay(hovered.metro.expected)}
              stroke={ink.primary}
              stroke-width="1"
            />
          {/if}
        {:else}
          {#each GAP_TICKS as t (t)}
            {@const x = xGap(Math.log1p(t))}
            <line
              x1={x}
              x2={x}
              y1={0}
              y2={plotH}
              stroke={t === 0 ? ink.primary : ink.hairline}
              stroke-width={t === 0 ? 1.5 : 1}
            />
            <text {x} y={plotH + 16} text-anchor="middle" font-size={FONT} fill={ink.secondary}
              >{t === 0 ? "on trend" : formatChange(t, 0)}</text
            >
          {/each}
          <text x={plotW} y={plotH + 32} text-anchor="end" font-size={FONT} fill={ink.secondary}
            >Hourly pay against the trend for the metro's size →</text
          >
          {#each swarm as row (row.region)}
            {#if row.top > 0}
              <line x1={-padding.left} x2={plotW} y1={row.top} y2={row.top} stroke={ink.hairline} />
            {/if}
            <text x={-padding.left} y={row.mid} dy="0.32em" font-size={FONT + 1} fill={ink.primary}
              >{regionName(row.region)}</text
            >
            <text
              x={-padding.left}
              y={row.mid + 14}
              dy="0.32em"
              font-size={FONT}
              fill={ink.secondary}>{row.placed.length} metros</text
            >
          {/each}
        {/if}
        {#each points as p (p.metro.code)}
          <circle
            cx={p.px}
            cy={p.py}
            r={R}
            fill={paint(p.metro.region).fill}
            stroke={paint(p.metro.region).stroke}
            stroke-width="0.75"
          />
        {/each}
        {#if hovered}
          <circle
            cx={hovered.px}
            cy={hovered.py}
            r={R + 3}
            fill="none"
            stroke={ink.primary}
            stroke-width="2"
          />
        {/if}
        {#each labels as l (l.metro.code)}
          <text
            x={l.x}
            y={l.y}
            dy="0.32em"
            text-anchor={l.anchor}
            font-size={FONT}
            fill={ink.primary}
            paint-order="stroke"
            stroke={ink.surface}
            stroke-width="3"
            stroke-linejoin="round"
            pointer-events="none">{l.metro.short}</text
          >
        {/each}
      </g>
    </svg>
    {#if hovered}
      {@const m = hovered.metro}
      <Tip
        {...beside(padding.left + hovered.px, width)}
        top={padding.top + hovered.py + 12}
        title={m.name}
        facts={[
          { label: "Average hourly earnings", value: formatDollars(m.pay), strong: true },
          {
            label: "Trend for its size",
            value: `${formatDollars(m.expected)} (${formatChange(m.gap, 0)})`,
          },
          { label: "Jobs", value: formatCount(m.jobs) },
          { label: "Average weekly hours", value: formatHours(m.hours) },
        ]}
      />
    {/if}
  {/if}
</div>
