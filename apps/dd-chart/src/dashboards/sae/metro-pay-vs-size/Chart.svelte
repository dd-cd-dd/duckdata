<script lang="ts">
  // One dot per metro, in one of two views. "size": jobs on a log x, hourly pay on a log y, so the
  // trend is a straight line and a dot's height above or below it is the same percentage anywhere.
  // "trend": that percentage on x, one swarm per region, so the regions' offsets read side by side.
  import { scaleLinear, scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { regionColour } from "../areas";
  import { formatChange, formatCompact, formatCount, formatDollars, formatHours } from "../format";
  import { swarm } from "../stats";
  import Tip from "../Tip.svelte";
  import { along, pointing, stepping } from "../ui";
  import { ROWS, regionName, type Metro, type PayVsSize, type View } from "./model";

  let { data, view, picked }: { data: PayVsSize; view: View; picked: string } = $props();

  const R = 3.5;
  const SIZE_TICKS = [1e4, 3e4, 1e5, 3e5, 1e6, 3e6, 1e7, 3e7];
  const PAY_TICKS = [10, 15, 20, 30, 40, 50, 60, 80];
  const GAP_TICKS = [-0.4, -0.2, 0, 0.2, 0.4];

  let width = $state(0);
  const padding = $derived(
    view === "size"
      ? { left: 34, right: 12, top: 26, bottom: 44 }
      : { left: 76, right: 12, top: 8, bottom: 44 },
  );
  const plotW = $derived(Math.max(0, width - padding.left - padding.right));

  /** A metro's place in the current view, in plot pixels. */
  interface Point {
    readonly metro: Metro;
    readonly px: number;
    readonly py: number;
  }

  // Size view. The sm breakpoint less the page's padding, so the loading placeholder can match.
  const sizeH = $derived(width < 608 ? 360 : 440);
  const jobs = $derived(data.metros.map((m) => m.jobs));
  const pays = $derived(data.metros.map((m) => m.pay));
  const xJobs = $derived(
    scaleLog()
      .domain([Math.min(...jobs) * 0.8, Math.max(...jobs) * 1.3])
      .range([0, plotW]),
  );
  const yPay = $derived(
    scaleLog()
      .domain([Math.min(...pays) * 0.93, Math.max(...pays) * 1.07])
      .range([sizeH, 0]),
  );
  /** The trend at an x inside the plot, held at its ends beyond the smallest and largest metros. */
  const trend = $derived.by(() => {
    const us = data.metros.filter((m) => m.region !== "Territory");
    const ends = [us.at(-1), us[0]].flatMap((m) => m ?? []);
    return scaleLinear()
      .domain(ends.map((m) => xJobs(m.jobs)))
      .range(ends.map((m) => yPay(m.expected)))
      .clamp(true);
  });

  // Trend view: 1 + gap on a log x, so +25% and −20% sit the same distance either side of the line.
  const xGap = $derived(
    scaleLog()
      .domain([
        Math.min(0.55, ...data.metros.map((m) => 0.98 + m.gap)),
        Math.max(1.55, ...data.metros.map((m) => 1.02 + m.gap)),
      ])
      .range([0, plotW]),
  );
  /** Each region's swarm: dots packed outward from the row's centre line in order of x. */
  const rows = $derived.by(() => {
    let bottom = 0;
    return ROWS.map((region) => {
      const metros = data.metros
        .filter((m) => m.region === region)
        .toSorted((p, q) => p.gap - q.gap);
      const xs = metros.map((m) => xGap(1 + m.gap));
      const dys = swarm(xs, 2 * R + 1);
      const top = bottom;
      bottom += Math.max(44, 2 * (Math.max(...dys.map(Math.abs)) + R) + 12);
      const mid = (top + bottom) / 2;
      const points = metros.map((metro, i): Point => ({
        metro,
        px: xs[i] ?? 0,
        py: mid + (dys[i] ?? 0),
      }));
      return { region, top, mid, bottom, points };
    });
  });
  const plotH = $derived(view === "size" ? sizeH : (rows.at(-1)?.bottom ?? 0));
  const height = $derived(plotH + padding.top + padding.bottom);

  const points = $derived(
    view === "size"
      ? data.metros.map((metro): Point => ({ metro, px: xJobs(metro.jobs), py: yPay(metro.pay) }))
      : rows.flatMap((row) => row.points),
  );
  const inside = (ticks: readonly number[], [low = 0, high = 0]: readonly number[]) =>
    ticks.filter((t) => t >= low && t <= high);
  const out = (region: string) => picked !== "" && region !== picked;
  const shown = $derived(points.filter((p) => !out(p.metro.region)));

  // Size view: the two largest metros, then the places furthest off the trend weighted to the bigger
  // ones a reader knows. Trend view: each mainland region's furthest above and below. Each takes the
  // spot beside its dot over the fewest other dots that overlaps no label, labelled dot or trend
  // line, and is left to the tooltip if every spot would bury more than a few.
  const labels = $derived.by(() => {
    const weight = ({ metro: m }: Point) =>
      Math.abs(Math.log1p(m.gap)) * (Math.log10(m.jobs) - 3.5);
    const us = shown.filter((p) => p.metro.region !== "Territory");
    const candidates =
      view === "size"
        ? [...shown.slice(0, 2), ...us.toSorted((p, q) => weight(q) - weight(p)).slice(0, 4)]
        : ROWS.flatMap((region) => {
            const own = us.filter((p) => p.metro.region === region);
            return [...own.slice(-1), ...own.slice(0, 1)];
          });
    const named = [...new Set(candidates)];
    const taken = named.map(({ px, py }) => [px - R, py - R, px + R, py + R] as const);
    return named.flatMap(({ metro, px, py }) => {
      // Near enough for keeping labels apart, and a little wide.
      const w = metro.short.length * TEXT.markLabel * 0.5;
      const lean = view === "size" && metro.gap < 0 ? 10 : -10;
      const sides = view === "trend" && metro.gap < 0 ? [-1, 1] : [1, -1];
      const best = sides
        .flatMap((side) =>
          (
            [
              [R + 3, 0],
              [R, lean],
              [R, -lean],
            ] as const
          ).map(([dx, dy]) => {
            const [x, y] = [px + side * dx, py + dy];
            const [x0, x1] = side > 0 ? [x, x + w] : [x - w, x];
            const covered = shown.filter(
              (q) => q.px >= x0 - R && q.px <= x1 + R && Math.abs(q.py - y) <= 6 + R,
            ).length;
            return { metro, side, x, y, covered, box: [x0, y - 6, x1, y + 6] as const };
          }),
        )
        .filter(({ covered, box: [x0, y0, x1, y1] }) => {
          const crosses =
            view === "size"
              ? Math.min(trend(x0), trend(x1)) <= y1 && Math.max(trend(x0), trend(x1)) >= y0
              : x0 <= xGap(1) && x1 >= xGap(1);
          return (
            covered <= 4 &&
            !crosses &&
            x0 >= 0 &&
            x1 <= plotW &&
            y0 >= 0 &&
            y1 <= plotH &&
            taken.every((b) => x1 <= b[0] || x0 >= b[2] || y1 <= b[1] || y0 >= b[3])
          );
        })
        .toSorted((p, q) => p.covered - q.covered)[0];
      if (best === undefined) return [];
      taken.push(best.box);
      return [best];
    });
  });

  // The metro under the pointer, or stepped to from the keyboard, left to right.
  const steps = $derived(shown.toSorted((p, q) => p.px - q.px || p.py - q.py));
  let active = $state.raw<Metro>();
  const at = $derived(steps.findIndex((p) => p.metro === active));
  const hovered = $derived(steps[at]);

  function move(px: number, py: number) {
    const far = (p: Point) => Math.hypot(p.px - px + padding.left, p.py - py + padding.top);
    active = steps
      .filter((p) => far(p) < 24)
      .reduce<Point | undefined>((b, p) => (b && far(b) <= far(p) ? b : p), undefined)?.metro;
  }
</script>

<div bind:clientWidth={width} style:height="{height}px" class="font-chart relative">
  {#if width > 0}
    <input
      class="peer sr-only"
      type="range"
      min="0"
      max={Math.max(0, steps.length - 1)}
      value={Math.max(0, at)}
      aria-label="Metros, left to right: arrow keys step through them, Esc leaves"
      aria-valuetext={active
        ? `${active.name}: ${formatDollars(active.pay)} an hour, ${formatChange(active.gap, 0)} against the trend, ${formatCount(active.jobs)} jobs`
        : ""}
      oninput={(e) => {
        active = steps[e.currentTarget.valueAsNumber]?.metro;
      }}
      onfocus={() => (active = steps[0]?.metro)}
      {...stepping(
        () => hovered,
        (x, y) => along(steps, hovered, x || -y),
        (to) => (active = to?.metro),
      )}
    />
    <svg
      {width}
      {height}
      role="img"
      aria-label="Average hourly earnings against total nonfarm jobs for {data.metros
        .length} metros"
      class="touch-pan-y select-none peer-focus-visible:ring-2 peer-focus-visible:ring-ink/30"
      {...pointing(move, () => (active = undefined))}
    >
      <g transform="translate({padding.left},{padding.top})">
        {#if view === "size"}
          {#each inside(SIZE_TICKS, xJobs.domain()) as t (t)}
            <text x={xJobs(t)} y={plotH + 16} text-anchor="middle" class="tick"
              >{formatCompact(t)}</text
            >
          {/each}
          <text x={plotW / 2} y={plotH + 40} text-anchor="middle" class="axis-title"
            >Nonfarm jobs</text
          >
          {#each inside(PAY_TICKS, yPay.domain()) as t (t)}
            <line x1={0} x2={plotW} y1={yPay(t)} y2={yPay(t)} stroke={ink.hairline} />
            <text x={-8} y={yPay(t)} dy="0.32em" text-anchor="end" class="tick">${t}</text>
          {/each}
          <text x={-padding.left} y={12 - padding.top} class="axis-title"
            >Private-sector hourly pay</text
          >
          <line
            x1={trend.domain()[0]}
            x2={trend.domain()[1]}
            y1={trend.range()[0]}
            y2={trend.range()[1]}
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
            {@const x = xGap(1 + t)}
            <line
              x1={x}
              x2={x}
              y1={0}
              y2={plotH}
              stroke={t === 0 ? ink.primary : ink.hairline}
              stroke-width={t === 0 ? 1.5 : 1}
            />
            <text {x} y={plotH + 16} text-anchor="middle" class="tick">{formatChange(t, 0)}</text>
          {/each}
          <text x={plotW / 2} y={plotH + 40} text-anchor="middle" class="axis-title"
            >Hourly pay against the trend</text
          >
          {#each rows as row (row.region)}
            {#if row.top > 0}
              <line x1={-padding.left} x2={plotW} y1={row.top} y2={row.top} stroke={ink.hairline} />
            {/if}
            <text x={-padding.left} y={row.mid} dy="0.32em" class="mark-label" fill={ink.primary}
              >{regionName(row.region)}</text
            >
          {/each}
        {/if}
        {#each points as p (p.metro.code)}
          <circle
            cx={p.px}
            cy={p.py}
            r={R}
            fill={regionColour(p.metro.region)}
            opacity={out(p.metro.region) ? 0.15 : 1}
            stroke={ink.surface}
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
            text-anchor={l.side > 0 ? "start" : "end"}
            class="mark-label"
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
        x={padding.left + hovered.px}
        top={padding.top + hovered.py + 12}
        title={m.name}
        sub={regionName(m.region)}
        facts={[
          { label: "Hourly pay", value: formatDollars(m.pay), strong: true },
          {
            label: "Trend for its size",
            value: `${formatDollars(m.expected)} (${formatChange(m.gap, 0)})`,
          },
          { label: "Jobs", value: formatCount(m.jobs) },
          { label: "Weekly hours", value: formatHours(m.hours) },
        ]}
      />
    {/if}
  {/if}
</div>
