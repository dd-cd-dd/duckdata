<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, labelInk, palette } from "../../../palette";
  import { formatMonth, formatPercent, formatPoints } from "../format";
  import Tip from "../Tip.svelte";
  import type { Month } from "./model";

  let { months }: { months: readonly Month[] } = $props();

  let width = $state(0);
  const narrow = $derived(width < 560);
  const left = 40;
  const right = 12;
  const first = $derived(months[0]?.month ?? 0);
  const last = $derived(months.at(-1)?.month ?? 0);
  const x = $derived(
    scaleLinear()
      .domain([first, last])
      .range([left, Math.max(left + 1, width - right)]),
  );
  const decades = $derived(months.map((m) => m.month).filter((month) => month % 120 === 0));

  /** Pixels per percentage point in both panels, so their slopes compare. */
  const PX = 2.6;
  const TOP = 28;
  const BASE = TOP + 100 * PX;
  const yTop = scaleLinear().domain([0, 100]).range([BASE, TOP]);
  // The response panel has its own range, rounded out to tens.
  const responses = $derived(months.filter((m) => m.rr !== null));
  const rStart = $derived(responses[0]?.month ?? first);
  const rates = $derived(responses.flatMap((m) => m.rr ?? []));
  const rLo = $derived(Math.floor(Math.min(...rates) / 10) * 10);
  const rHi = $derived(Math.ceil(Math.max(...rates) / 10) * 10);
  const floor = $derived(BASE + 72 + (rHi - rLo) * PX);
  const yBottom = $derived(
    scaleLinear()
      .domain([rLo, rHi])
      .range([floor, BASE + 72]),
  );

  /** A line through the months' values, broken where a month has none. */
  function line(key: "c1" | "rr" | "a1" | "a2" | "a3", y: (v: number) => number) {
    let d = "";
    let pen = "M";
    for (const m of months) {
      const v = m[key];
      if (v !== null) d += `${pen}${x(m.month).toFixed(1)},${y(v).toFixed(1)}`;
      pen = v === null ? "M" : "L";
    }
    return d;
  }

  /** What the first print rests on is the darkest step of the ramp, and light enough for black over it. */
  const FIRST = palette.sequential.discrete(4);
  const by = $derived(narrow ? "" : "by the ");
  /** The 12-month averages, widest first, each named `drop` px under its edge in the survey's early years. */
  const bands = $derived([
    { key: "a3", fill: palette.sequential.discrete(1), name: `+ ${by}second revision`, drop: 13 },
    { key: "a2", fill: palette.sequential.discrete(2), name: `+ ${by}first revision`, drop: 16 },
    { key: "a1", fill: FIRST, name: "In by the first print", drop: 60 },
  ] as const);
  function area(key: "a1" | "a2" | "a3") {
    const has = months.filter((m) => m[key] !== null).map((m) => x(m.month).toFixed(1));
    return `${line(key, yTop)}L${has.at(-1) ?? ""},${String(BASE)}L${has[0] ?? ""},${String(BASE)}Z`;
  }
  const peak = $derived(
    months.reduce<Month | undefined>(
      (best, m) => (m.full && (m.a1 ?? 0) > (best?.a1 ?? 0) ? m : best),
      undefined,
    ),
  );

  // Pointer and keyboard both move one month cursor.
  let at = $state<number>();
  const hovered = $derived(months.find((m) => m.month === at));
  const choose = (month: number) => {
    at = Math.min(last, Math.max(first, month));
  };
  const point = (e: MouseEvent) => {
    choose(Math.round(x.invert(e.offsetX)));
  };
  function onkeydown(e: KeyboardEvent) {
    const from = at ?? last;
    const to = {
      ArrowLeft: from - 1,
      ArrowDown: from - 1,
      ArrowRight: from + 1,
      ArrowUp: from + 1,
      PageDown: from - 12,
      PageUp: from + 12,
      Home: first,
      End: last,
    }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    choose(to);
  }

  /** The month's rates with their averages; a rate closes `wait` months after the first print. */
  const facts = (m: Month) => {
    const row = (label: string, rate: number | null, average: number | null, wait: number) => ({
      label,
      value: [
        rate !== null
          ? formatPercent(rate / 100)
          : m.month > last - wait
            ? "not closed yet"
            : "not published",
        ...(average === null ? [] : [formatPercent(average / 100)]),
      ].join(" · "),
      strong: wait === 0,
    });
    return [
      row("By the first print", m.c1, m.a1, 0),
      row("By the first revision", m.c2, m.a2, 1),
      row("By the second revision", m.c3, m.a3, 2),
      ...(m.c1 === null || m.c3 === null
        ? []
        : [{ label: "Gained after the print", value: formatPoints((m.c3 - m.c1) / 100, true) }]),
      ...(m.month < rStart ? [] : [row("Private response rate", m.rr, null, 2)]),
    ];
  };
</script>

<div class="font-chart relative" bind:clientWidth={width} style:height="{floor + 24}px">
  {#if width > 0}
    <!-- A tap sends no pointermove, only a click, which comes after the leave and blur that clear. -->
    <svg
      {width}
      height={floor + 24}
      role="slider"
      tabindex="0"
      aria-label="Month: share of the sample collected by the first print and the two revisions, and the private response rate. Arrow keys step a month, Page Up and Down a year."
      aria-valuemin={first}
      aria-valuemax={last}
      aria-valuenow={at ?? last}
      aria-valuetext={months
        .filter((m) => m.month === (at ?? last))
        .map(
          (m) =>
            `${formatMonth(m.month)}, rate and 12-month average: ${facts(m)
              .map((r) => `${r.label} ${r.value}`)
              .join(", ")}`,
        )
        .join("")}
      class="block outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      onpointermove={point}
      onclick={point}
      onpointerleave={() => (at = undefined)}
      onblur={() => (at = undefined)}
      {onkeydown}
    >
      <text x="0" y="12" class="axis-title">Share of the sample collected</text>
      {#each [0, 25, 50, 75, 100] as t (t)}
        <text x={left - 6} y={yTop(t)} dy="0.32em" text-anchor="end" class="tick">{t}%</text>
        <line x1={left} x2={x(last)} y1={yTop(t)} y2={yTop(t)} stroke={ink.hairline} />
      {/each}
      {#each bands as b (b.key)}
        <path d={area(b.key)} fill={b.fill} />
      {/each}
      <path
        d={line("c1", yTop)}
        fill="none"
        stroke={labelInk(FIRST)}
        stroke-width={narrow ? 0.5 : 1}
        stroke-linejoin="round"
      />
      <g class="mark-label font-medium" paint-order="stroke" stroke-width="3">
        {#each bands as b (b.key)}
          <text
            x={x(first + 18)}
            y={yTop(months[48]?.[b.key] ?? 0) + b.drop}
            dy="0.32em"
            fill={labelInk(b.fill)}
            stroke={b.fill}>{b.name}</text
          >
        {/each}
        <!-- The headline's two ends: the highest 12-month average of the first print, and the newest. -->
        {#each [peak, months.at(-1)] as m, i (i)}
          {#if m && m.a1 !== null}
            <circle
              cx={x(m.month)}
              cy={yTop(m.a1)}
              r="3.5"
              paint-order="normal"
              fill={ink.primary}
              stroke={ink.surface}
              stroke-width="1.5"
            />
            <text
              x={x(m.month) - 3 * i}
              y={yTop(m.a1) + 52}
              text-anchor={i === 0 ? "middle" : "end"}
              fill={labelInk(FIRST)}
              stroke={FIRST}
              >{formatPercent(m.a1 / 100, 0)}
              {i === 0 ? `in ${String(Math.floor(m.month / 12))}` : "now"}</text
            >
          {/if}
        {/each}
      </g>

      <text x={x(rStart) - 36} y={BASE + 54} class="axis-title">Private response rate</text>
      {#each yBottom.ticks(2) as t (t)}
        <line x1={x(rStart)} x2={x(last)} y1={yBottom(t)} y2={yBottom(t)} stroke={ink.hairline} />
        <text x={x(rStart) - 6} y={yBottom(t)} dy="0.32em" text-anchor="end" class="tick">{t}%</text
        >
      {/each}
      <path
        d={line("rr", yBottom)}
        fill="none"
        stroke={ink.primary}
        stroke-width="2"
        stroke-linejoin="round"
      />

      {#each decades as month (month)}
        {#each month < rStart ? [BASE] : [BASE, floor] as y (y)}
          <line x1={x(month)} x2={x(month)} y1={y} y2={y + 5} stroke={ink.axis} />
          <text x={x(month)} y={y + 18} text-anchor="middle" class="tick">{month / 12}</text>
        {/each}
      {/each}

      {#if hovered}
        {@const cx = x(hovered.month)}
        <line
          x1={cx}
          x2={cx}
          y1={TOP}
          y2={hovered.rr === null ? BASE : floor}
          stroke={ink.secondary}
        />
        {#each [hovered.a1, hovered.a2, hovered.a3].flatMap((a) => a ?? []) as a, i (i)}
          <circle
            {cx}
            cy={yTop(a)}
            r="3"
            fill={ink.primary}
            stroke={ink.surface}
            stroke-width="1.5"
          />
        {/each}
        {#if hovered.rr !== null}
          <circle {cx} cy={yBottom(hovered.rr)} r="3" fill={ink.primary} />
        {/if}
      {/if}
    </svg>
    {#if hovered}
      <Tip
        title={formatMonth(hovered.month)}
        sub="The month's rate · its 12-month average"
        facts={facts(hovered)}
        width={264}
        at={{ x: x(hovered.month), within: width, top: 16 }}
      />
    {/if}
  {/if}
</div>
