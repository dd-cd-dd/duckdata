<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, labelInk, palette } from "../../../palette";
  import { formatMonth, formatPoints } from "../format";
  import Tip from "../Tip.svelte";
  import { pct, yearOf, type Measure, type Month, type Rate, type Survey } from "./model";

  let { survey }: { survey: Survey } = $props();

  /** The closings in order, as steps of one ramp: what the first print rests on is darkest,
   *  and light enough for the black line over it. */
  const STEP: Readonly<Record<"c1" | "c2" | "c3", string>> = {
    c1: palette.sequential.discrete(4),
    c2: palette.sequential.discrete(2),
    c3: palette.sequential.discrete(1),
  };

  let width = $state(0);
  const pad = { left: 40, right: 44, top: 12 };
  /** Pixels per percentage point in both panels, so their slopes compare. */
  const PX = 2.6;
  const top = { y0: pad.top, y1: pad.top + 100 * PX };
  const months = $derived(survey.months);
  const first = $derived(months[0]?.index ?? 0);
  const last = $derived(months.at(-1)?.index ?? 0);
  // Each month is drawn as a step one month wide, so a single missing month leaves a visible gap.
  const x = $derived(
    scaleLinear()
      .domain([first, last + 1])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const yTop = scaleLinear().domain([0, 100]).range([top.y1, top.y0]);

  // The response panel: its own range, rounded out to tens, at the same pixels per point.
  const responses = $derived(
    months.flatMap((m) => (typeof m.rates.rr === "number" ? [m.rates.rr] : [])),
  );
  const rLo = $derived(Math.floor(Math.min(...responses) / 10) * 10);
  const rHi = $derived(Math.ceil(Math.max(...responses) / 10) * 10);
  const bottom = $derived({ y0: top.y1 + 44, y1: top.y1 + 44 + (rHi - rLo) * PX });
  const yBottom = $derived(scaleLinear().domain([rLo, rHi]).range([bottom.y1, bottom.y0]));
  const height = $derived(bottom.y1 + 8);
  const rStart = $derived(months.find((m) => typeof m.rates.rr === "number")?.index ?? first);

  const num = (r: Rate): number | undefined => (typeof r === "number" ? r : undefined);
  const f = (n: number) => n.toFixed(1);

  /** Closed step paths from 0 up to `value`, one per run of months that have one. */
  function area(value: (m: Month) => number | undefined) {
    const paths: string[] = [];
    let run: string[] = [];
    const close = () => {
      const [a, b] = [run[0]?.split(",")[0], run.at(-1)?.split(",")[0]];
      if (a !== undefined && b !== undefined)
        paths.push(`M${a},${f(yTop(0))}L${run.join("L")}L${b},${f(yTop(0))}Z`);
      run = [];
    };
    for (const m of months) {
      const v = value(m);
      if (v === undefined) close();
      else run.push(`${f(x(m.index))},${f(yTop(v))}`, `${f(x(m.index + 1))},${f(yTop(v))}`);
    }
    close();
    return paths.join("");
  }

  /** A polyline through month centres, broken wherever `value` has none. */
  function line(value: (m: Month) => number | undefined, y: (v: number) => number) {
    let d = "";
    let open = false;
    for (const m of months) {
      const v = value(m);
      if (v === undefined) {
        open = false;
        continue;
      }
      d += `${open ? "L" : "M"}${f(x(m.index + 0.5))},${f(y(v))}`;
      open = true;
    }
    return d;
  }

  // The areas are 12-month averages, the widest drawn first; the month-to-month first print is
  // the thin line over them.
  const areas = $derived(
    (["c3", "c2", "c1"] as const).map((key) => ({ key, d: area((m) => m.smooth[key]) })),
  );
  const monthly = $derived(line((m) => num(m.rates.c1), yTop));
  const response = $derived(
    line(
      (m) => num(m.rates.rr),
      (v) => yBottom(v),
    ),
  );

  // Band labels sit in the survey's early years, at the middle of each band's average there.
  const early = $derived(months.slice(24, 96));
  const avg = (key: Measure) => {
    const vs = early.flatMap((m) => (typeof m.rates[key] === "number" ? [m.rates[key]] : []));
    return vs.reduce((a, b) => a + b, 0) / Math.max(1, vs.length);
  };
  const labels = $derived([
    { text: "In hand at the first print", y: avg("c1") / 2, on: STEP.c1 },
    { text: "+ by the first revision", y: (avg("c1") + avg("c2")) / 2, on: STEP.c2 },
    { text: "+ by the second revision", y: (avg("c2") + avg("c3")) / 2, on: STEP.c3 },
  ]);
  const yearTicks = $derived.by(() => {
    const step = width < 760 ? 10 : 5;
    const out: number[] = [];
    for (let y = Math.ceil(yearOf(first) / step) * step; y * 12 <= last; y += step) out.push(y);
    return out;
  });

  // Pointer and keyboard both move one month cursor.
  let at = $state<number | undefined>(undefined);
  const hovered = $derived(at === undefined ? undefined : months.find((m) => m.index === at));
  function point(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : null
    )?.getBoundingClientRect();
    if (box === undefined) return;
    const i = Math.floor(x.invert(e.clientX - box.left));
    at = Math.min(last, Math.max(first, i));
  }
  function onkeydown(e: KeyboardEvent) {
    const step: Readonly<Record<string, number>> = {
      ArrowLeft: -1,
      ArrowDown: -1,
      ArrowRight: 1,
      ArrowUp: 1,
      PageDown: -12,
      PageUp: 12,
    };
    const by = step[e.key];
    const to =
      e.key === "Home"
        ? first
        : e.key === "End"
          ? last
          : by === undefined
            ? undefined
            : (at ?? last) + by;
    if (to === undefined) return;
    e.preventDefault();
    at = Math.min(last, Math.max(first, to));
  }

  const describe = (r: Rate): string =>
    typeof r === "number"
      ? pct(r)
      : r === "pending"
        ? "not closed yet"
        : r === "missing"
          ? "not published"
          : "not recorded";
  const rows = (m: Month) => [
    { label: "First print", value: describe(m.rates.c1), strong: true },
    { label: "First revision", value: describe(m.rates.c2), strong: false },
    { label: "Second revision", value: describe(m.rates.c3), strong: false },
    ...(typeof m.rates.c1 === "number" && typeof m.rates.c3 === "number"
      ? [
          {
            label: "Arrived after the print",
            value: formatPoints((m.rates.c3 - m.rates.c1) / 100, true),
            strong: false,
          },
        ]
      : []),
  ];
</script>

<div class="font-chart relative" bind:clientWidth={width} style:height="{height}px">
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Month: share of the CES sample collected by the first print and the two revisions since {yearOf(
        first,
      )}, and the private response rate since {yearOf(
        rStart,
      )}. Arrow keys step a month, Page Up and Down a year."
      aria-valuemin={first}
      aria-valuemax={last}
      aria-valuenow={at ?? last}
      aria-valuetext={hovered === undefined
        ? undefined
        : `${formatMonth(hovered.index)}: ${rows(hovered)
            .map((r) => `${r.label} ${r.value}`)
            .join(", ")}`}
      class="block outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      onpointermove={point}
      onpointerdown={point}
      onpointerleave={() => (at = undefined)}
      onblur={() => (at = undefined)}
      {onkeydown}
    >
      {#each [0, 25, 50, 75, 100] as t (t)}
        <text
          x={pad.left - 6}
          y={yTop(t)}
          dy="0.32em"
          text-anchor="end"
          class="fill-secondary text-[11px] tabular-nums">{t}%</text
        >
      {/each}
      <g class="text-[11px]">
        {#each [0, 25, 50, 75, 100] as t (t)}
          <line x1={pad.left} x2={x(last + 1)} y1={yTop(t)} y2={yTop(t)} stroke={ink.hairline} />
        {/each}
        {#each areas as a (a.key)}
          <!-- The palest is edged, as it is close to the page. -->
          <path
            d={a.d}
            fill={STEP[a.key]}
            stroke={a.key === "c3" ? ink.secondary : "none"}
            stroke-width="0.75"
          />
        {/each}
        <path
          d={monthly}
          fill="none"
          stroke={ink.primary}
          stroke-width={width < 760 ? 0.5 : 1}
          stroke-linejoin="round"
        />
        {#each labels as l (l.text)}
          <text
            x={x(first + 18)}
            y={yTop(l.y)}
            dy="0.32em"
            fill={labelInk(l.on)}
            paint-order="stroke"
            stroke={l.on}
            stroke-width="3"
            class="font-medium">{l.text}</text
          >
        {/each}

        <circle
          cx={x(survey.peak.index + 0.5)}
          cy={yTop(survey.peak.pct)}
          r="3.5"
          fill={ink.primary}
          stroke={ink.surface}
          stroke-width="1.5"
        />
        <text
          x={x(survey.peak.index + 0.5)}
          y={yTop(survey.peak.pct) + 44}
          text-anchor="middle"
          fill={labelInk(STEP.c1)}
          paint-order="stroke"
          stroke={STEP.c1}
          stroke-width="3"
          class="font-medium"
        >
          {yearOf(survey.peak.index)} peak: {pct(survey.peak.pct)}
        </text>
        <!-- With room, at the top of the plot, clear of the bands on either side of the dip. -->
        {#if width >= 760}
          <line
            x1={x(survey.sag.index + 0.5)}
            x2={x(survey.sag.index + 0.5)}
            y1={yTop(100) + 28}
            y2={yTop(survey.sag.pct) - 2}
            stroke={ink.axis}
          />
        {/if}
        <text
          x={x(survey.sag.index + 0.5)}
          y={width >= 760 ? yTop(100) + 11 : yTop(survey.sag.pct) - 24}
          paint-order="stroke"
          stroke={ink.surface}
          stroke-width="3"
          text-anchor="middle"
          fill={ink.secondary}
        >
          <tspan>Even the final count</tspan>
          <tspan x={x(survey.sag.index + 0.5)} dy="12"
            >sagged: {pct(survey.sag.pct)}, {yearOf(survey.sag.index)}</tspan
          >
        </text>
        {#each survey.unprinted as u (u)}
          <text x={x(u + 0.5)} y={yTop(100) + 10} text-anchor="end" fill={ink.secondary}
            >{formatMonth(u)}: no first print</text
          >
        {/each}
      </g>
      <text
        x={x(survey.recent.index + 1) + 4}
        y={yTop(survey.recent.pct)}
        dy="0.32em"
        fill={ink.primary}
        class="text-[11px] font-medium tabular-nums"
      >
        {Math.round(survey.recent.pct)}%
      </text>

      <!-- Bottom panel: the response rate, its own measure, on its own axis. -->
      {#each yBottom.ticks(4) as t (t)}
        <line
          x1={x(rStart)}
          x2={x(last + 1)}
          y1={yBottom(t)}
          y2={yBottom(t)}
          stroke={ink.hairline}
        />
        <text
          x={x(rStart) - 6}
          y={yBottom(t)}
          dy="0.32em"
          text-anchor="end"
          class="fill-secondary text-[11px] tabular-nums">{t}%</text
        >
      {/each}
      <text x={pad.left} y={bottom.y0 + 4} class="fill-ink text-[12px] font-medium"
        >Private response rate</text
      >
      <text x={pad.left} y={bottom.y0 + 20} class="fill-secondary text-[11px]"
        >Share of sampled businesses that responded,</text
      >
      <text x={pad.left} y={bottom.y0 + 34} class="fill-secondary text-[11px]"
        >refusals counted, at the final closing</text
      >
      <path
        d={response}
        fill="none"
        stroke={ink.primary}
        stroke-width="2"
        stroke-linejoin="round"
      />
      <text
        x={x(last + 1) + 4}
        y={yBottom(survey.responseRecent.pct)}
        dy="0.32em"
        fill={ink.primary}
        class="text-[11px] font-medium tabular-nums"
      >
        {Math.round(survey.responseRecent.pct)}%
      </text>

      {#each yearTicks as y (y)}
        <text
          x={x(y * 12)}
          y={top.y1 + 18}
          text-anchor="middle"
          class="fill-secondary text-[11px] tabular-nums">{y}</text
        >
        <line x1={x(y * 12)} x2={x(y * 12)} y1={top.y1} y2={top.y1 + 5} stroke={ink.axis} />
      {/each}

      {#if hovered !== undefined}
        {@const cx = x(hovered.index + 0.5)}
        <line x1={cx} x2={cx} y1={top.y1} y2={bottom.y1} stroke={ink.axis} />
        <g>
          <line x1={cx} x2={cx} y1={top.y0} y2={top.y1} stroke={ink.primary} stroke-opacity="0.6" />
          {#each ["c1", "c2", "c3"] as const as k (k)}
            {@const v = num(hovered.rates[k])}
            {#if v !== undefined}
              <circle
                {cx}
                cy={yTop(v)}
                r="3"
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width="1.5"
              />
            {/if}
          {/each}
        </g>
        {@const r = num(hovered.rates.rr)}
        {#if r !== undefined}
          <circle {cx} cy={yBottom(r)} r="3" fill={ink.primary} />
        {/if}
      {/if}
    </svg>
    {#if hovered !== undefined}
      {@const cx = x(hovered.index + 0.5)}
      <Tip
        title={formatMonth(hovered.index)}
        sub="Share of the sample collected by"
        facts={[
          ...rows(hovered),
          ...(hovered.index >= rStart
            ? [{ label: "Response rate", value: describe(hovered.rates.rr) }]
            : []),
        ]}
        width="w-60"
        at={cx > width / 2 ? { top: 16, right: width - cx + 12 } : { top: 16, left: cx + 12 }}
      />
    {/if}
  {/if}
</div>
