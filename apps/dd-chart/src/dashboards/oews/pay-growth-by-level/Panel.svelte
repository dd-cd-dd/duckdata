<script lang="ts">
  // One panel: every occupation at its median pay in the period's first year (log x) against the
  // change in one measure to its last year (log ratio y, so +100% and −50% sit the same distance
  // from zero). Dot area is last-year jobs. The black steps are each tenth's figure; the dashed line
  // is all occupations together. Both axes and the dot scale hold across periods, so switching
  // period moves the dots and nothing else.
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { familyOf } from "../data";
  import { formatChange, formatDollars, formatJobs, formatK, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import {
    tenthName,
    type Measure,
    type Occupation,
    type Period,
    type Pointed,
    type Tenth,
  } from "./model";

  let {
    periods,
    period,
    measure,
    title,
    pointed = $bindable(),
  }: {
    /** Every period, for axes that hold still across them. */
    periods: readonly Period[];
    period: Period;
    measure: Measure;
    title: string;
    /** The occupation under the pointer (or the keyboard), and the panel it was found in. */
    pointed: Pointed | undefined;
  } = $props();

  // Named on the chart where there is room: the biggest occupations and some that ran far from
  // their tenth, in short.
  const NAMED: Readonly<Record<string, string>> = {
    "35-3031": "Waiters",
    "41-2011": "Cashiers",
    "41-2031": "Retail salespersons",
    "53-2011": "Airline pilots",
    "11-1021": "General managers",
    "29-1141": "Registered nurses",
    "25-2021": "Elementary teachers",
    "43-5052": "Mail carriers",
    "29-1051": "Pharmacists",
  };

  const FONT = 11;
  const X_TICKS = [20e3, 30e3, 50e3, 70e3, 100e3, 150e3];
  const Y_TICKS: Readonly<Record<Measure, readonly number[]>> = {
    pay: [1, 1.25, 1.5, 2, 2.5],
    jobs: [0.25, 0.5, 1, 2, 4],
  };
  const padding = { left: 50, right: 12, top: 8, bottom: 36 };

  let width = $state(0);
  const height = $derived(width < 520 ? 340 : 400);
  const plotW = $derived(Math.max(0, width - padding.left - padding.right));
  const plotH = $derived(height - padding.top - padding.bottom);

  const ratio = (o: Occupation): number => (measure === "pay" ? o.payRatio : o.jobsRatio);
  const everyone = $derived(periods.flatMap((p) => p.occupations));
  const pay0 = $derived(everyone.map((o) => o.pay0));
  const ratios = $derived(everyone.map(ratio));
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
      .map((o) => ({ o, x: xs(o.pay0), y: ys(ratio(o)), r: radius(o.jobs1) }))
      .toSorted((a, b) => b.r - a.r),
  );
  const all = $derived(measure === "pay" ? period.all.payRatio : period.all.jobsRatio);
  const value = (t: Tenth): number => (measure === "pay" ? t.payRatio : t.jobsRatio);
  // Each tenth's step spans its occupations and meets the next one halfway between them (in log pay).
  const segments = $derived(
    period.tenths.map((t, i) => {
      const [before, after] = [period.tenths[i - 1], period.tenths[i + 1]];
      return {
        tenth: t,
        x0: xs(before === undefined ? t.lo : Math.sqrt(t.lo * before.hi)),
        x1: xs(after === undefined ? t.hi : Math.sqrt(t.hi * after.lo)),
        y: ys(value(t)),
      };
    }),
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
    readonly kind: "step" | "all" | "name";
  }
  // Labels go in order: the end values of the steps, the all-occupations line, then the named
  // occupations, largest first. Each takes the spot among its candidates that stays in the plot and
  // clear of the step line and every label already placed, preferring the one over the fewest dots;
  // a name with no such spot goes unnamed, the others take their least crowded spot regardless.
  const labels = $derived.by((): Label[] => {
    if (plotW === 0) return [];
    const placed: Box[] = [];
    const line: Box[] = segments.flatMap((s, i) => {
      const next = segments[i + 1];
      return [
        [s.x0, s.y - 2, s.x1, s.y + 2],
        ...(next === undefined
          ? []
          : [[s.x1 - 2, Math.min(s.y, next.y), s.x1 + 2, Math.max(s.y, next.y)] as const]),
      ];
    });
    const clear = ([x0, y0, x1, y1]: Box, boxes: readonly Box[]) =>
      boxes.every(([a0, b0, a1, b1]) => x1 < a0 || x0 > a1 || y1 < b0 || y0 > b1);
    const covered = ([x0, y0, x1, y1]: Box) =>
      dots.filter((c) => c.x + c.r >= x0 && c.x - c.r <= x1 && c.y + c.r >= y0 && c.y - c.r <= y1)
        .length;
    const out: Label[] = [];
    const place = (spots: readonly Label[], must: boolean) => {
      const fits = spots
        .map((label) => {
          const w = textWidth(label.text, FONT, label.kind === "name" ? 400 : 600);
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
    const [head, tail] = [segments[0], segments.at(-1)];
    if (head && tail)
      for (const [s, x, anchor] of [
        [head, head.x0, "start"],
        [tail, tail.x1, "end"],
      ] as const) {
        const text = formatChange(value(s.tenth));
        place(
          [-10, 10].map((dy) => ({
            key: `step-${anchor}`,
            text,
            x,
            y: s.y + dy,
            anchor,
            kind: "step",
          })),
          true,
        );
      }
    const allText = `${measure === "pay" ? "median job" : "all jobs"} ${formatChange(all)}`;
    place(
      [plotW, 0].flatMap((x) =>
        [-9, 9].map((dy) => ({
          key: "all",
          text: allText,
          x,
          y: ys(all) + dy,
          anchor: x === 0 ? "start" : "end",
          kind: "all",
        })),
      ),
      true,
    );
    for (const d of dots.toSorted((a, b) => b.o.jobs1 - a.o.jobs1)) {
      const text = NAMED[d.o.code];
      if (text === undefined) continue;
      const [g, h] = [d.r + 3, d.r * 0.7];
      const key = d.o.code;
      place(
        [
          { key, text, x: d.x + g, y: d.y, anchor: "start", kind: "name" },
          { key, text, x: d.x - g, y: d.y, anchor: "end", kind: "name" },
          { key, text, x: d.x + h, y: d.y - g - 5, anchor: "start", kind: "name" },
          { key, text, x: d.x - h, y: d.y - g - 5, anchor: "end", kind: "name" },
          { key, text, x: d.x + h, y: d.y + g + 5, anchor: "start", kind: "name" },
          { key, text, x: d.x - h, y: d.y + g + 5, anchor: "end", kind: "name" },
        ],
        false,
      );
    }
    return out;
  });

  const hovered = $derived(dots.find((d) => d.o.code === pointed?.code));
  const own = $derived(pointed?.measure === measure ? hovered : undefined);

  function onpointermove(e: PointerEvent) {
    const svg = e.currentTarget;
    if (!(svg instanceof SVGSVGElement)) return;
    const box = svg.getBoundingClientRect();
    const [px, py] = [e.clientX - box.left - padding.left, e.clientY - box.top - padding.top];
    let best: (typeof dots)[number] | undefined;
    let bestGap = Infinity;
    for (const d of dots) {
      const gap = Math.hypot(d.x - px, d.y - py) - d.r;
      if (gap < bestGap) [best, bestGap] = [d, gap];
    }
    pointed = best && bestGap <= 12 ? { code: best.o.code, measure } : undefined;
  }
</script>

<figure class="min-w-0 space-y-1">
  <figcaption class="text-sm font-medium">{title}</figcaption>
  <div bind:clientWidth={width} style:height="{height}px" class="relative">
    {#if width > 0}
      <svg
        {width}
        {height}
        role="img"
        aria-label="{title}: one dot per occupation"
        {onpointermove}
        onpointerleave={() => (pointed = undefined)}
        class="block touch-none"
      >
        <g transform="translate({padding.left},{padding.top})">
          {#each X_TICKS as t (t)}
            <line x1={xs(t)} x2={xs(t)} y1={0} y2={plotH} stroke={ink.hairline} />
            <text
              x={xs(t)}
              y={plotH + 16}
              text-anchor="middle"
              font-size={FONT}
              fill={ink.secondary}>{formatK(t)}</text
            >
          {/each}
          <text x={plotW} y={plotH + 32} text-anchor="end" font-size={FONT} fill={ink.secondary}
            >Median annual pay in {period.from} (log scale) →</text
          >
          {#each yTicks as t (t)}
            <line
              x1={0}
              x2={plotW}
              y1={ys(t)}
              y2={ys(t)}
              stroke={t === 1 ? ink.axis : ink.hairline}
            />
            <text
              x={-8}
              y={ys(t)}
              dy="0.32em"
              text-anchor="end"
              font-size={FONT}
              fill={ink.secondary}>{formatChange(t)}</text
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
              fill-opacity={NAMED[d.o.code] === undefined ? 0.45 : 0.85}
              stroke={ink.surface}
              stroke-width="1"
            />
          {/each}
          <path
            d={path}
            fill="none"
            stroke={ink.surface}
            stroke-width="5"
            stroke-linejoin="round"
          />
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
              font-size={FONT}
              font-weight={l.kind === "step" ? 600 : 400}
              fill={l.kind === "all" ? ink.secondary : ink.primary}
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
        {@const left = padding.left + own.x}
        <Tip
          width={288}
          top={Math.min(padding.top + own.y + 12, height - 120)}
          left={left > width / 2 ? undefined : left + 12}
          right={left > width / 2 ? width - left + 12 : undefined}
        >
          <p class="font-semibold">{o.name}</p>
          <table class="mt-1 w-full tabular-nums">
            <tbody>
              <tr>
                <td class="text-secondary">Median pay</td>
                <td class="text-right">{formatDollars(o.pay0)} → {formatDollars(o.pay1)}</td>
                <td class={["pl-2 text-right", measure === "pay" && "font-semibold"]}
                  >{formatChange(o.payRatio)}</td
                >
              </tr>
              <tr>
                <td class="text-secondary">Jobs</td>
                <td class="text-right">{formatJobs(o.jobs0)} → {formatJobs(o.jobs1)}</td>
                <td class={["pl-2 text-right", measure === "jobs" && "font-semibold"]}
                  >{formatChange(o.jobsRatio)}</td
                >
              </tr>
            </tbody>
          </table>
          <p class="mt-1 text-secondary">
            {period.from}–{period.to} · {tenthName(o.tenth)} tenth by {period.from} pay
          </p>
        </Tip>
      {/if}
    {/if}
  </div>
</figure>
