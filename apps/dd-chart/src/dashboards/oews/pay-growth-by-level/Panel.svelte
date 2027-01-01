<script lang="ts">
  // One panel: every occupation at its median pay in the period's first year (log x) against the
  // change in one measure to its last year (log ratio y, so +100% and −50% sit the same distance
  // from zero). Dot area is last-year jobs. Both axes and the dot scale hold across periods, so
  // switching period moves the dots and nothing else.
  import { scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { familyOf } from "../data";
  import { formatChange, formatDollars, formatJobs, formatK, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import type { Measure, Period, Periods, Pointed } from "./model";

  let {
    periods,
    period,
    measure,
    title,
    pointed = $bindable(),
  }: {
    periods: Periods;
    period: Period;
    measure: Measure;
    title: string;
    pointed: Pointed | undefined;
  } = $props();

  // Named on the chart where there is room, in short: four of the biggest occupations and one that
  // ran far from its tenth.
  const NAMED: Readonly<Record<string, string>> = {
    "35-3031": "Waiters",
    "41-2031": "Retail salespersons",
    "53-2011": "Airline pilots",
    "11-1021": "General managers",
    "29-1141": "Registered nurses",
  };

  const X_TICKS = [20e3, 40e3, 80e3, 160e3];
  const Y_TICKS: Readonly<Record<Measure, readonly number[]>> = {
    pay: [0.75, 1, 1.5, 2, 2.5, 3],
    jobs: [0.1, 0.25, 0.5, 1, 2, 4, 8],
  };
  const padding = { left: 50, right: 12, top: 8, bottom: 44 };

  let width = $state(0);
  const height = $derived(width < 520 ? 340 : 400);
  const plotW = $derived(Math.max(0, width - padding.left - padding.right));
  const plotH = $derived(height - padding.top - padding.bottom);

  const everyone = $derived(periods.flatMap((p) => p.occupations));
  const pay0 = $derived(everyone.map((o) => o.pay0));
  const ratios = $derived(everyone.map((o) => o.change[measure]));
  const xs = $derived(
    scaleLog()
      .domain([Math.min(...pay0) / 1.06, Math.max(...pay0) * 1.06])
      .range([0, plotW]),
  );
  const yDomain = $derived<[number, number]>([
    Math.min(...ratios, 1) / 1.06,
    Math.max(...ratios) * 1.06,
  ]);
  const ys = $derived(scaleLog().domain(yDomain).range([plotH, 0]));
  const yTicks = $derived(Y_TICKS[measure].filter((t) => t >= yDomain[0] && t <= yDomain[1]));
  const maxJobs = $derived(Math.max(...everyone.map((o) => o.jobs1)));
  const radius = (jobs: number): number =>
    Math.max(1.75, (width < 520 ? 11 : 15) * Math.sqrt(jobs / maxJobs));

  // Largest first, so the small ones stay on top and hoverable.
  const dots = $derived(
    period.occupations
      .map((o) => ({ o, x: xs(o.pay0), y: ys(o.change[measure]), r: radius(o.jobs1) }))
      .toSorted((a, b) => b.r - a.r),
  );
  const all = $derived(period.all[measure]);
  // Each tenth's step spans its occupations and meets the next one halfway between them (in log pay).
  const segments = $derived(
    period.tenths.map((t, i) => ({
      x0: xs(Math.sqrt(t.lo * (period.tenths[i - 1]?.hi ?? t.lo))),
      x1: xs(Math.sqrt(t.hi * (period.tenths[i + 1]?.lo ?? t.hi))),
      y: ys(t.change[measure]),
    })),
  );
  const path = $derived(
    segments
      .map((s, i) => `${i === 0 ? "M" : "L"}${String(s.x0)},${String(s.y)}H${String(s.x1)}`)
      .join(""),
  );

  type Box = readonly [number, number, number, number];
  interface Label {
    readonly key: string;
    readonly text: string;
    /** The text's anchor point; y is its middle. */
    readonly x: number;
    readonly y: number;
    readonly anchor: "start" | "end";
  }
  // The all-occupations line's label, then the named occupations', largest first. Each takes the
  // spot in the plot, clear of the steps and the labels before it, that covers the fewest dots; a
  // name with no such spot is left out, the line takes its least crowded spot regardless.
  const labels = $derived.by((): Label[] => {
    const placed: Box[] = [];
    const line: Box[] = segments.flatMap((s, i) => {
      const next = segments[i + 1] ?? s;
      return [
        [s.x0, s.y - 2, s.x1, s.y + 2],
        [s.x1 - 2, Math.min(s.y, next.y), s.x1 + 2, Math.max(s.y, next.y)],
      ];
    });
    const clear = ([x0, y0, x1, y1]: Box, boxes: readonly Box[]) =>
      boxes.every(([a0, b0, a1, b1]) => x1 + 4 < a0 || x0 - 4 > a1 || y1 < b0 || y0 > b1);
    const covered = ([x0, y0, x1, y1]: Box) =>
      dots.filter((c) => c.x + c.r >= x0 && c.x - c.r <= x1 && c.y + c.r >= y0 && c.y - c.r <= y1)
        .length;
    const out: Label[] = [];
    const place = (spots: readonly Label[], must: boolean) => {
      const fits = spots
        .map((label) => {
          const w = textWidth(label.text, TEXT.markLabel);
          const x0 = label.anchor === "start" ? label.x : label.x - w;
          const box: Box = [x0, label.y - 6, x0 + w, label.y + 6];
          return { label, box, covered: covered(box) };
        })
        .filter(({ box: [x0, y0, x1, y1] }) => x0 >= 0 && x1 <= plotW && y0 >= 0 && y1 <= plotH);
      const open = fits.filter((f) => clear(f.box, [...placed, ...line]));
      const best = (open.length > 0 || !must ? open : fits).toSorted(
        (p, q) => p.covered - q.covered,
      )[0];
      if (best === undefined) return;
      placed.push(best.box);
      out.push(best.label);
    };
    const text = `${measure === "pay" ? "Median job" : "All jobs"} ${formatChange(all)}`;
    place(
      [plotW, 0].flatMap((x) =>
        [-9, 9].map((dy) => ({
          key: "all",
          text,
          x,
          y: ys(all) + dy,
          anchor: x === 0 ? "start" : "end",
        })),
      ),
      true,
    );
    for (const { o, x, y, r } of dots) {
      const text = NAMED[o.code];
      if (text === undefined) continue;
      const spots = [
        [r + 3, 0],
        [r * 0.7, -r - 8],
        [r * 0.7, r + 8],
      ] as const;
      place(
        spots.flatMap(([dx, dy]) => [
          { key: o.code, text, x: x + dx, y: y + dy, anchor: "start" },
          { key: o.code, text, x: x - dx, y: y + dy, anchor: "end" },
        ]),
        false,
      );
    }
    return out;
  });

  const hovered = $derived(dots.find((d) => d.o.code === pointed?.code));
  const own = $derived(pointed?.measure === measure ? hovered : undefined);

  function point(e: PointerEvent) {
    const svg = e.currentTarget;
    if (!(svg instanceof SVGSVGElement)) return;
    const box = svg.getBoundingClientRect();
    const [px, py] = [e.clientX - box.left - padding.left, e.clientY - box.top - padding.top];
    // The dot whose edge is nearest, within 12px.
    let best: (typeof dots)[number] | undefined;
    let bestGap = 12;
    for (const d of dots) {
      const gap = Math.hypot(d.x - px, d.y - py) - d.r;
      if (gap <= bestGap) [best, bestGap] = [d, gap];
    }
    pointed = best && { code: best.o.code, measure };
  }
</script>

<figure class="min-w-0 space-y-1">
  <figcaption class="axis-title">{title}, {period.from}–{period.to} (log scale)</figcaption>
  <div bind:clientWidth={width} style:height="{height}px" class="relative">
    {#if width > 0}
      <svg
        {width}
        {height}
        role="img"
        aria-label="{title}: one dot per occupation"
        onpointerdown={point}
        onpointermove={point}
        onpointerleave={(e) => {
          if (e.pointerType === "mouse") pointed = undefined;
        }}
        class="block touch-pan-y"
      >
        <g transform="translate({padding.left},{padding.top})">
          {#each X_TICKS as t (t)}
            <line x1={xs(t)} x2={xs(t)} y1={0} y2={plotH} stroke={ink.hairline} />
            <text x={xs(t)} y={plotH + 16} text-anchor="middle" class="tick">{formatK(t)}</text>
          {/each}
          <text x={plotW / 2} y={plotH + 38} text-anchor="middle" class="axis-title"
            >Median annual pay in {period.from} (log scale)</text
          >
          {#each yTicks as t (t)}
            <line
              x1={0}
              x2={plotW}
              y1={ys(t)}
              y2={ys(t)}
              stroke={t === 1 ? ink.axis : ink.hairline}
            />
            <text x={-8} y={ys(t)} dy="0.32em" text-anchor="end" class="tick"
              >{formatChange(t)}</text
            >
          {/each}
          <line
            x1={0}
            x2={plotW}
            y1={ys(all)}
            y2={ys(all)}
            stroke={ink.mixed}
            stroke-dasharray="4 3"
          />
          {#each dots as d (d.o.code)}
            <circle
              cx={d.x}
              cy={d.y}
              r={d.r}
              fill={familyOf(d.o.code).color}
              stroke={ink.surface}
              stroke-width={d.r < 2.5 ? 0.5 : 0.75}
            />
          {/each}
          <path
            d={path}
            fill="none"
            stroke={ink.primary}
            stroke-width="2"
            stroke-linejoin="round"
          />
          {#if hovered}
            <circle
              cx={hovered.x}
              cy={hovered.y}
              r={hovered.r + 3}
              fill="none"
              stroke={ink.primary}
              stroke-width="2"
            />
          {/if}
          {#each labels as l (l.key)}
            <text
              x={l.x}
              y={l.y}
              dy="0.32em"
              text-anchor={l.anchor}
              class="mark-label"
              fill={l.key === "all" ? ink.secondary : ink.primary}
              paint-order="stroke"
              stroke={ink.surface}
              stroke-width="3"
              stroke-linejoin="round"
              pointer-events="none">{l.text}</text
            >
          {/each}
        </g>
      </svg>
      {#if own}
        {@const o = own.o}
        {@const tenth = period.tenths[o.tenth]}
        {@const left = padding.left + own.x}
        <Tip
          width={288}
          top={Math.min(padding.top + own.y + 12, height - 120)}
          left={left > width / 2 ? left - 300 : left + 12}
        >
          <p class="font-semibold">{o.name}</p>
          <table class="mt-1 w-full tabular-nums">
            <tbody>
              <tr>
                <td class="text-secondary">Median pay</td>
                <td class="text-right">{formatDollars(o.pay0)} → {formatDollars(o.pay1)}</td>
                <td class={["pl-2 text-right", measure === "pay" && "font-semibold"]}
                  >{formatChange(o.change.pay)}</td
                >
              </tr>
              <tr>
                <td class="text-secondary">Jobs</td>
                <td class="text-right">{formatJobs(o.jobs0)} → {formatJobs(o.jobs1)}</td>
                <td class={["pl-2 text-right", measure === "jobs" && "font-semibold"]}
                  >{formatChange(o.change.jobs)}</td
                >
              </tr>
            </tbody>
          </table>
          {#if tenth}
            <p class="mt-1 text-secondary">
              In the {tenth.name} tenth by {period.from} pay: pay {formatChange(tenth.change.pay)},
              jobs {formatChange(tenth.change.jobs)}
            </p>
          {/if}
        </Tip>
      {/if}
    {/if}
  </div>
</figure>
