<script lang="ts">
  // Two panels on one axis of financial years. Above, a dot for each penalty a statement names, by
  // its day and its pounds; below, a column for each year's notices of intention. From the year
  // after the last named penalty both stand on a grey band: the counts go on, the names stop. A year
  // whose statement the lake does not hold is hatched above, as a year with no notices stated is
  // below: neither is a zero.
  // LayerChart holds the drawing; the marks are plain SVG on scales of the chart's own width, as
  // the two panels, the dodged dots and the labels that must clear them need one layout.
  import { scaleLinear, scaleSqrt } from "d3-scale";
  import { Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import { EARLIEST_CEASED } from "../data";
  import {
    formatCount,
    formatDay,
    formatFinancialYear,
    formatFinancialYearShort,
    formatGbp,
    formatMonth,
    formatQuarter,
    formatQuarterMonths,
    plural,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import { dodge } from "./dodge";
  import {
    FAULTS,
    MAXIMUM_IN_LAW,
    soleYearOf,
    type Enforcement,
    type Fault,
    type Penalty,
    type Year,
  } from "./load";

  let { enforcement }: { enforcement: Enforcement } = $props();

  const penalties = $derived(enforcement.penalties);
  const years = $derived(enforcement.years);
  const unnamed = $derived(enforcement.unnamed);
  const usual = $derived(enforcement.usual);

  let width = $state(0);
  const narrow = $derived(width < 640);
  const LEFT = 40;
  const RIGHT = 6;
  const LINE = 15;
  const HATCH = "named-penalties-not-stated";
  /** A dot's radius, the gap between two dots of a block, and the wider one between two blocks. */
  const R = $derived(narrow ? 2.75 : 4.5);
  const PAD = $derived(narrow ? 1 : 1.5);
  const BETWEEN = $derived(narrow ? 4.5 : 7);

  // Down the chart: the upper panel from `top` to `base` (£0), the years' names, the lower panel's
  // title, the lower panel from `lowerTop` to `floor`, the years' names again, and the pounds
  // collected under them.
  const top = $derived(narrow ? 54 : 36);
  const base = $derived(top + (narrow ? 236 : 250));
  const lowerTop = $derived(base + 80);
  const floor = $derived(lowerTop + (narrow ? 96 : 116));
  const right = $derived(Math.max(LEFT + 1, width - RIGHT));

  const x = $derived(
    scaleLinear()
      .domain([years[0].start, (years.at(-1) ?? years[0]).end + 1])
      .range([LEFT, right]),
  );
  const yPounds = $derived(scaleSqrt().domain([0, enforcement.largest]).range([base, top]));
  /** The usual sum, then round sums clear of it, up to the largest. */
  const poundTicks = $derived([
    usual.amount,
    ...scaleLinear()
      .domain([0, enforcement.largest])
      .ticks(4)
      .filter((v) => v >= usual.amount * 3),
  ]);
  const noticeTicks = $derived(
    scaleLinear()
      .domain([0, Math.max(1, ...years.map((y) => y.notices ?? 0))])
      .nice(4)
      .ticks(4),
  );
  const yNotices = $derived(
    scaleLinear()
      .domain([0, noticeTicks.at(-1) ?? 1])
      .range([floor, lowerTop]),
  );

  /** A year's band on the axis, and the column that stands in it. */
  const bandOf = (y: Year): { x0: number; x1: number; mid: number } => ({
    x0: x(y.start),
    x1: x(y.end + 1),
    mid: (x(y.start) + x(y.end + 1)) / 2,
  });
  const bandWidth = $derived((right - LEFT) / years.length);
  const columnWidth = $derived(Math.min(48, bandWidth * 0.64));
  /** The years' names in full where a band holds one, else short, else short on every other band. */
  const yearNames = $derived.by((): { format: (year: number) => string; step: number } => {
    if (bandWidth >= textWidth("2014-15") + 12) return { format: formatFinancialYear, step: 1 };
    return { format: formatFinancialYearShort, step: bandWidth >= textWidth("14-15") + 6 ? 1 : 2 };
  });
  /** The pounds collected stand on one line where each fits its band, else on two, in turn. */
  const collectedLines = $derived(
    bandWidth >= Math.max(...years.map((y) => textWidth(formatCount(y.collected)))) + 8 ? 1 : 2,
  );
  const height = $derived(floor + 60 + collectedLines * 16);
  /** The years whose own statement the lake does not hold: nothing could name their penalties. */
  const unheld = $derived(years.filter((y) => !y.ownStatement));
  /** Runs of years in which no statement gives the notices. */
  const notStated = $derived(
    years.reduce<{ first: Year; last: Year }[]>((runs, y, i) => {
      if (y.notices !== undefined) return runs;
      const run = runs.at(-1);
      return run !== undefined && years[i - 1] === run.last
        ? [...runs.slice(0, -1), { first: run.first, last: y }]
        : [...runs, { first: y, last: y }];
    }, []),
  );
  /** Where the grey band begins: the 1 April after the last named penalty. */
  const edge = $derived(unnamed === undefined ? right : x(unnamed.years[0].start));

  interface Dot {
    readonly p: Penalty;
    readonly cx: number;
    readonly cy: number;
  }
  /**
   * A dot per penalty at its day and sum. Those of one year and one sum that would overlap make a
   * block inside the year's band, its rows centred on the sum: see dodge.ts.
   */
  const dots = $derived.by((): Dot[] => {
    if (width === 0) return [];
    return dodge(
      penalties.map((p) => {
        const year = years.find((y) => y.year === p.year);
        return {
          of: p,
          x: x(p.day),
          y: yPounds(p.amount ?? 0),
          lo: year === undefined ? LEFT : x(year.start),
          hi: year === undefined ? right : x(year.end + 1),
        };
      }),
      R,
      PAD,
      BETWEEN,
    ).map((spot) => ({ p: spot.of, cx: spot.cx, cy: spot.cy }));
  });
  const dotOf = (p: Penalty | undefined): Dot | undefined => dots.find((d) => d.p === p);

  /** `text` broken into lines no wider than `max` px. */
  const wrap = (text: string, max: number): string[] =>
    text.split(" ").reduce<string[]>((lines, word) => {
      const line = lines.at(-1);
      return line !== undefined && textWidth(`${line} ${word}`) <= max
        ? [...lines.slice(0, -1), `${line} ${word}`]
        : [...lines, word];
    }, []);
  /** The first of `texts` that wraps into `most` lines or fewer, else the last, wrapped. */
  const fitted = (texts: readonly string[][], max: number, most: number): string[][] => {
    const wrapped = texts.map((paragraphs) => paragraphs.map((t) => wrap(t, max)));
    return (wrapped.find((w) => w.flat().length <= most) ?? wrapped.at(-1) ?? []).filter(
      (lines) => lines.length > 0,
    );
  };
  /** A firm's name without its company suffix, for a label; the tooltip has it whole. */
  const short = (firm: string): string => firm.replace(/ (Ltd|Limited|LLP|plc)\.?$/i, "");
  const sum = (p: Penalty): string =>
    p.amount === undefined ? "amount not given" : formatGbp(p.amount);

  /** Penalties of one firm, each after the first tied to the one before it. */
  const repeats = $derived(
    penalties.flatMap((p, i) => {
      const earlier = penalties.slice(0, i).findLast((q) => q.firm === p.firm);
      return earlier === undefined ? [] : [{ earlier, later: p }];
    }),
  );
  /** The ties as drawn: straight where that passes clear of every other dot, else the least bow that does. */
  const ties = $derived(
    repeats.flatMap((r) => {
      const [a, b] = [dotOf(r.earlier), dotOf(r.later)];
      if (a === undefined || b === undefined) return [];
      const others = dots.filter((d) => d !== a && d !== b);
      const curves = [0, 0.15, -0.15, 0.3, -0.3, 0.45, -0.45].map((bow) => {
        // The control point: the middle of the chord, moved `bow` of its length across it.
        const [qx, qy] = [
          (a.cx + b.cx) / 2 - (b.cy - a.cy) * bow,
          (a.cy + b.cy) / 2 + (b.cx - a.cx) * bow,
        ];
        const along = Array.from({ length: 25 }, (_, i) => i / 24).map((t) => ({
          x: (1 - t) ** 2 * a.cx + 2 * t * (1 - t) * qx + t ** 2 * b.cx,
          y: (1 - t) ** 2 * a.cy + 2 * t * (1 - t) * qy + t ** 2 * b.cy,
        }));
        return {
          d: `M${String(a.cx)},${String(a.cy)}Q${String(qx)},${String(qy)} ${String(b.cx)},${String(b.cy)}`,
          clear: Math.min(
            Infinity,
            ...others.flatMap((o) => along.map((at) => Math.hypot(o.cx - at.x, o.cy - at.y))),
          ),
        };
      });
      const tie =
        curves.find((c) => c.clear >= R + 4) ?? curves.toSorted((p, q) => q.clear - p.clear)[0];
      return tie === undefined ? [] : [{ key: `${r.later.firm} ${String(r.later.day)}`, d: tie.d }];
    }),
  );

  interface Label {
    readonly key: string;
    /** Its lines, the first paragraph's in bold. */
    readonly lines: readonly { readonly text: string; readonly strong: boolean }[];
    readonly x: number;
    /** The baseline of its first line. */
    readonly y: number;
    readonly anchor: "start" | "middle" | "end";
  }
  const lay = (paragraphs: string[][]): Label["lines"] =>
    paragraphs.flatMap((lines, i) => lines.map((text) => ({ text, strong: i === 0 })));
  /**
   * The penalties named on the chart: the largest, to the right of its dot; the others of three
   * times the usual sum or more, to the left of theirs, the highest of them rising from its dot and
   * the rest hanging from theirs; and the one with no sum, above its hollow dot.
   */
  const labels = $derived.by((): Label[] => {
    const largest = dotOf(penalties.find((p) => p.amount === enforcement.largest));
    const others = dots
      .filter((d) => d !== largest && (d.p.amount ?? 0) >= usual.amount * 3)
      .toSorted((a, b) => a.cy - b.cy);
    const hollow = dots.filter((d) => d.p.amount === undefined);
    return [
      ...(largest === undefined
        ? []
        : [largest].map((d): Label => {
            const from = d.cx + R + 6;
            const name = `${short(d.p.firm)}: ${sum(d.p)}`;
            return {
              key: `${d.p.firm} ${String(d.p.day)}`,
              lines: lay(fitted([[name, d.p.reason], [name]], edge - 8 - from, narrow ? 5 : 3)),
              x: from,
              y: d.cy + 4,
              anchor: "start",
            };
          })),
      ...others.map((d, i): Label => {
        const to = d.cx - R - 6;
        const name = `${short(d.p.firm)}: ${sum(d.p)}`;
        const earlier = repeats.find((r) => r.later === d.p)?.earlier;
        const told =
          earlier === undefined
            ? name
            : `${name}, ${String(d.p.day - earlier.day)} days after its ${sum(earlier)}`;
        // A label that hangs from its dot keeps to one line, clear of the tie to the firm's other dot.
        const paragraphs = fitted(
          i === 0 ? [[told, d.p.reason], [told], [name]] : [[told], [name]],
          to - LEFT - 4,
          i === 0 ? 2 : 1,
        );
        return {
          key: `${d.p.firm} ${String(d.p.day)}`,
          lines: lay(paragraphs),
          x: to,
          y: d.cy + 4 - (i === 0 ? (paragraphs.flat().length - 1) * LINE : 0),
          anchor: "end",
        };
      }),
      ...hollow.map((d): Label => {
        const text =
          [`${short(d.p.firm)}: ${sum(d.p)}`, sum(d.p)].find(
            (t) => textWidth(t) <= edge - LEFT - 16,
          ) ?? sum(d.p);
        const half = textWidth(text) / 2;
        return {
          key: `${d.p.firm} ${String(d.p.day)}`,
          lines: [{ text, strong: false }],
          x: Math.max(LEFT + 4 + half, Math.min(edge - 8 - half, d.cx)),
          y: d.cy - R - 7,
          anchor: "middle",
        };
      }),
    ];
  });
  /** The usual sum's line, named at its left end in as many words as fit before the first dot near it. */
  const usualY = $derived(yPounds(usual.amount));
  const usualName = $derived.by((): string => {
    const room =
      Math.min(edge, ...dots.filter((d) => Math.abs(d.cy - usualY) < 26).map((d) => d.cx - R)) -
      LEFT -
      12;
    const sumText = formatGbp(usual.amount);
    return (
      [
        `the usual penalty: ${sumText}, ${formatCount(usual.times)} of the ${formatCount(penalties.length)}`,
        `the usual penalty: ${sumText}`,
        `usual: ${sumText}`,
      ].find((t) => textWidth(t) <= room) ?? ""
    );
  });
  /** What the grey band says, in its upper panel: what the statements print, not who paid. */
  const silence = $derived(
    unnamed === undefined
      ? []
      : lay(
          [
            "the statements name no firm",
            `they count ${plural(unnamed.notices, "notice")} of intention and ${formatGbp(unnamed.collected)} collected`,
          ].map((t) => wrap(t, right - edge - 16)),
        ),
  );
  /** The pounds a penalty with no sum may have been, from its year's counts. */
  const likely = (p: Penalty): string => {
    const year = soleYearOf(enforcement, p);
    return year === undefined
      ? ""
      : `The statements count it as the only penalty of ${year.label}; ${formatGbp(year.collected)} was collected that year.`;
  };
  const both = $derived(penalties.filter((p) => p.both).length);

  // What the pointer or the keyboard is on: a penalty's dot, or a year of the lower panel.
  type At =
    | { readonly kind: "penalty"; readonly dot: Dot }
    | { readonly kind: "year"; readonly year: Year };
  let at = $state.raw<At>();
  const onDot = $derived(at?.kind === "penalty" ? at.dot : undefined);
  const onYear = $derived(at?.kind === "year" ? at.year : undefined);
  /** Keyboard order: the penalties by day, then the years. */
  const order = $derived<At[]>([
    ...dots
      .toSorted((a, b) => a.p.day - b.p.day || a.cx - b.cx)
      .map((dot): At => ({ kind: "penalty", dot })),
    ...years.map((year): At => ({ kind: "year", year })),
  ]);
  const indexOf = (a: At | undefined): number =>
    order.findIndex((o) =>
      o.kind === "penalty"
        ? a?.kind === "penalty" && o.dot.p === a.dot.p
        : a?.kind === "year" && o.year === a.year,
    );

  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    const dot = dots
      .map((d) => ({ d, far: Math.hypot(d.cx - px, d.cy - py) }))
      .filter((n) => n.far <= R + 9)
      .toSorted((a, b) => a.far - b.far)[0]?.d;
    const year =
      py > base + 6 ? years.find((y) => px >= x(y.start) && px < x(y.end + 1)) : undefined;
    at =
      dot !== undefined
        ? { kind: "penalty", dot }
        : year !== undefined
          ? { kind: "year", year }
          : undefined;
  }
  function key(e: KeyboardEvent) {
    const n = order.length;
    if (["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(e.key)) {
      const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
      const i = indexOf(at);
      at = order[i === -1 ? (step > 0 ? 0 : n - 1) : (i + step + n) % n];
    } else if (e.key === "Escape") at = undefined;
    else return;
    e.preventDefault();
  }

  const orNotStated = (value: number | undefined, format: (v: number) => string): string =>
    value === undefined ? "not stated" : format(value);
  const spoken = (a: At | undefined): string =>
    a === undefined
      ? "Penalties and years; arrow keys step through them"
      : a.kind === "penalty"
        ? `${a.dot.p.firm}, ${formatDay(a.dot.p.day)}: ${sum(a.dot.p)}, ${a.dot.p.reason}`
        : `${a.year.label}: notices of intention ${orNotStated(a.year.notices, formatCount)}, ${formatGbp(a.year.collected)} collected, ${a.year.ownStatement ? `${plural(a.year.named, "penalty", "penalties")} named` : "its statement not in the lake"}`;
  const FAULT_ORDER: readonly Fault[] = ["return", "lobbying"];
  /** Tip's box, for the tooltips this chart places itself, and the size of the one shown. */
  const BOX =
    "font-chart on-white pointer-events-none absolute z-10 w-max max-w-full rounded border border-hairline px-2.5 py-2 text-xs";
  let boxWidth = $state(0);
  let boxHeight = $state(0);
</script>

{#snippet penaltyFacts(p: Penalty)}
  <div class="max-w-72 space-y-1 whitespace-normal">
    <p class="flex items-start gap-1.5 text-[13px] font-semibold">
      <span
        class="mt-1 inline-block size-2.5 shrink-0 rounded-full"
        style:background-color={FAULTS[p.fault].colour}
      ></span>
      {p.firm}
    </p>
    <p>
      {formatDay(p.day)} ·
      <span class="font-semibold">{sum(p)}</span>
    </p>
    {#if likely(p) !== ""}
      <p>{likely(p)}</p>
    {/if}
    <p>
      {FAULTS[p.fault].label}{p.both ? " (and a return too: coloured by the lobbying)" : ""}: {p.reason}{p.returnQuarter ===
      undefined
        ? ""
        : `, for ${formatQuarterMonths(p.returnQuarter)} (${formatQuarter(p.returnQuarter)})`}.
    </p>
    <p class="text-secondary">“{p.quote}”</p>
    <p class="text-secondary">
      Statement of accounts {p.statement}, page {p.page} of the PDF.
    </p>
    <p>
      {p.entry === undefined
        ? `No entry on the register today under this name: it drops firms that left before ${formatMonth(EARLIEST_CEASED)}, and a firm may be entered under another name.`
        : `On the register today as ${p.entry.name}${p.entry.current ? "" : ", an entry that has ceased"}.`}
    </p>
  </div>
{/snippet}

{#snippet yearFacts(y: Year)}
  <p class="text-[13px] font-semibold">
    {y.label}
    <span class="font-normal text-secondary">year to {formatDay(y.end)}</span>
  </p>
  <table class="mt-1 w-full tabular-nums">
    <tbody>
      <tr>
        <td class="pr-3">Notices of intention</td>
        <td class="text-right font-semibold">{orNotStated(y.notices, formatCount)}</td>
      </tr>
      <tr>
        <td class="pr-3">Penalties the statements count</td>
        <td class="text-right">{orNotStated(y.counted, formatCount)}</td>
      </tr>
      <tr>
        <td class="pr-3">Penalties they name</td>
        <td class="text-right">{y.ownStatement ? formatCount(y.named) : "no statement"}</td>
      </tr>
      <tr>
        <td class="pr-3">Collected in the year</td>
        <td class="text-right">{formatGbp(y.collected)}</td>
      </tr>
      <tr>
        <td class="pr-3">Owed at year end</td>
        <td class="text-right">{orNotStated(y.owed, formatGbp)}</td>
      </tr>
      <tr class="border-t border-hairline">
        <td class="pt-0.5 pr-3">Registrants at year end</td>
        <td class="pt-0.5 text-right">{formatCount(y.registrants)}</td>
      </tr>
    </tbody>
  </table>
  {#if !y.ownStatement}
    <p class="mt-1 max-w-60 whitespace-normal text-secondary">
      The {y.label} statement is not in the lake: these are the comparisons printed in that of {y.statedIn},
      which names no penalty of {y.label}.
    </p>
  {:else if y.refersToWebsite}
    <p class="mt-1 max-w-60 whitespace-normal text-secondary">
      The statement names no firm: it says the details of all penalties are on the Registrar's
      website, which is not in the lake.
    </p>
  {/if}
{/snippet}

<div class="flex flex-wrap items-baseline gap-x-4 gap-y-1">
  <Key
    label="What the penalty was for"
    mark="dot"
    items={FAULT_ORDER.map((f) => ({ label: FAULTS[f].label, colour: FAULTS[f].colour }))}
  />
  <p class="font-chart text-xs text-secondary">
    One dot a penalty; those of one sum that would overlap make a block, centred on the sum.{both ===
    0
      ? ""
      : ` ${both === 1 ? "One was" : `${formatCount(both)} were`} for both faults, coloured by the lobbying.`}
  </p>
</div>

<div
  class="font-chart relative outline-none focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="A dot for each of the {penalties.length} penalties a statement of accounts names, by day and pounds, over a column of notices of intention for each of {years.length} financial years; the table views have every row."
  aria-valuemin={0}
  aria-valuemax={order.length - 1}
  aria-valuenow={Math.max(0, indexOf(at))}
  aria-valuetext={spoken(at)}
  onkeydown={key}
  onblur={() => (at = undefined)}
  onpointermove={point}
  onpointerdown={point}
  onpointerleave={() => (at = undefined)}
>
  {#if width > 0}
    <Chart padding={{ left: 0, right: 0, top: 0, bottom: 0 }}>
      <Svg>
        <defs>
          <pattern
            id={HATCH}
            width="6"
            height="6"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <line x1="0" x2="0" y1="0" y2="6" stroke={ink.axis} stroke-width="2" />
          </pattern>
        </defs>

        <!-- The years with no firm named: one band behind both panels, lighter where columns stand on it. -->
        {#if unnamed !== undefined}
          <rect x={edge} y={top} width={right - edge} height={base - top} fill={ink.track} />
          <rect x={edge} y={base} width={right - edge} height={floor - base} fill={ink.wash} />
        {/if}
        <!-- A year whose statement is not in the lake: not a year with no penalty. -->
        {#each unheld as y (y.year)}
          {@const b = bandOf(y)}
          <rect
            x={b.x0 + 1}
            y={top}
            width={b.x1 - b.x0 - 2}
            height={base - top}
            fill="url(#{HATCH})"
            opacity="0.5"
          />
        {/each}

        <text x="0" y="14" class="axis-title"
          >{narrow ? "Penalties naming a firm" : "Penalties that name a firm"}, £ (square-root
          scale)</text
        >
        <text
          x={narrow ? 0 : right}
          y={narrow ? 32 : 14}
          text-anchor={narrow ? "start" : "end"}
          class="mark-label"
          fill={ink.secondary}>↑ maximum in law {formatGbp(MAXIMUM_IN_LAW)} (off the scale)</text
        >
        <text x="0" y={lowerTop - 26} class="axis-title"
          >{narrow
            ? "Notices of intention, by financial year"
            : "Notices of intention to issue a penalty, by financial year"}</text
        >

        <!-- Both panels' gridlines, and a rule at each 1 April. -->
        {#each poundTicks as v (v)}
          {#if v !== usual.amount}
            <line x1={LEFT} x2={right} y1={yPounds(v)} y2={yPounds(v)} stroke={ink.hairline} />
          {/if}
          <text x={LEFT - 6} y={yPounds(v)} dy="0.32em" text-anchor="end" class="tick"
            >{formatCount(v)}</text
          >
        {/each}
        <text x={LEFT - 6} y={base} dy="0.32em" text-anchor="end" class="tick">0</text>
        {#each noticeTicks as v (v)}
          {#if v > 0}
            <line x1={LEFT} x2={right} y1={yNotices(v)} y2={yNotices(v)} stroke={ink.hairline} />
          {/if}
          <text x={LEFT - 6} y={yNotices(v)} dy="0.32em" text-anchor="end" class="tick"
            >{formatCount(v)}</text
          >
        {/each}
        {#each years as y, i (y.year)}
          {@const b = bandOf(y)}
          {#if i > 0}
            <line x1={b.x0} x2={b.x0} y1={top} y2={base + 5} stroke={ink.hairline} />
            <line x1={b.x0} x2={b.x0} y1={lowerTop} y2={floor + 5} stroke={ink.hairline} />
          {/if}
          {#if i % yearNames.step === 0}
            {#each [base, floor] as under (under)}
              <text x={b.mid} y={under + 19} text-anchor="middle" class="tick"
                >{yearNames.format(y.year)}</text
              >
            {/each}
          {/if}
        {/each}
        <line x1={LEFT} x2={right} y1={base} y2={base} stroke={ink.axis} />
        <line x1={LEFT} x2={right} y1={floor} y2={floor} stroke={ink.axis} />

        <!-- The usual sum. -->
        <line
          x1={LEFT}
          x2={right}
          y1={usualY}
          y2={usualY}
          stroke={ink.mixed}
          stroke-dasharray="2 3"
        />
        <text x={LEFT + 4} y={usualY - 6} class="mark-label" fill={ink.secondary}>{usualName}</text>

        <!-- What the grey band says. -->
        {#each silence as line, i (i)}
          <text
            x={(edge + right) / 2}
            y={top + (base - top) * 0.3 + i * LINE}
            text-anchor="middle"
            class={["mark-label", line.strong && "font-semibold"]}
            fill={line.strong ? ink.primary : ink.secondary}>{line.text}</text
          >
        {/each}

        <!-- What the hatched year says: in its band where that is wide, else under its name. -->
        {#each unheld as y (y.year)}
          {@const b = bandOf(y)}
          {#if narrow}
            <text x={b.mid - 4} y={base + 35} class="mark-label" fill={ink.secondary}
              >↑ no {y.label} statement in the lake</text
            >
          {:else}
            {#each wrap("statement not in the lake", b.x1 - b.x0 - 10) as line, i (i)}
              <text
                x={b.mid}
                y={top + (base - top) * 0.2 + i * LINE}
                text-anchor="middle"
                class="mark-label stroke-surface stroke-[4px] [paint-order:stroke]"
                fill={ink.primary}>{line}</text
              >
            {/each}
          {/if}
        {/each}

        <!-- A firm's two penalties, tied. -->
        {#each ties as tie (tie.key)}
          <path d={tie.d} fill="none" stroke={ink.mixed} />
        {/each}

        {#each dots as d (`${d.p.firm} ${String(d.p.day)}`)}
          <circle
            cx={d.cx}
            cy={d.cy}
            r={d.p.amount === undefined ? R - 0.75 : R}
            fill={d.p.amount === undefined ? ink.hollow : FAULTS[d.p.fault].colour}
            stroke={FAULTS[d.p.fault].colour}
            stroke-width={d.p.amount === undefined ? 1.5 : 0}
            opacity={onDot === undefined || onDot === d ? 1 : 0.4}
          />
        {/each}
        {#each labels as l (l.key)}
          {#each l.lines as line, i (i)}
            <text
              x={l.x}
              y={l.y + i * LINE}
              text-anchor={l.anchor}
              class={[
                "mark-label pointer-events-none stroke-surface stroke-[3px] [paint-order:stroke]",
                line.strong && "font-semibold",
              ]}
              fill={line.strong ? ink.primary : ink.secondary}>{line.text}</text
            >
          {/each}
        {/each}
        {#if onDot !== undefined}
          <circle
            cx={onDot.cx}
            cy={onDot.cy}
            r={R + 2.5}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
          />
        {/if}

        <!-- The notices: a column a year, a flat tick for a stated zero, hatching where no statement says. -->
        {#each notStated as run (run.first.year)}
          {@const [x0, x1] = [bandOf(run.first).x0, bandOf(run.last).x1]}
          <rect
            x={x0 + 1}
            y={lowerTop}
            width={x1 - x0 - 2}
            height={floor - lowerTop}
            fill="url(#{HATCH})"
            opacity="0.5"
          />
          <text
            x={(x0 + x1) / 2}
            y={(lowerTop + floor) / 2}
            dy="0.32em"
            text-anchor="middle"
            class="mark-label stroke-surface stroke-[4px] [paint-order:stroke]"
            fill={ink.primary}>not stated</text
          >
        {/each}
        {#each years as y, i (y.year)}
          {@const b = bandOf(y)}
          {#if y === onYear}
            <rect
              x={b.x0}
              y={lowerTop}
              width={b.x1 - b.x0}
              height={floor - lowerTop}
              fill={ink.primary}
              opacity="0.08"
            />
          {/if}
          {#if y.notices !== undefined}
            <rect
              x={b.mid - columnWidth / 2}
              y={Math.min(yNotices(y.notices), floor - 2)}
              width={columnWidth}
              height={Math.max(2, floor - yNotices(y.notices))}
              fill={ink.mixed}
            />
            <text
              x={b.mid}
              y={Math.min(yNotices(y.notices), floor - 2) - 5}
              text-anchor="middle"
              class="mark-label font-semibold"
              fill={ink.primary}>{formatCount(y.notices)}</text
            >
          {/if}
          <text
            x={b.mid}
            y={floor + 58 + (i % collectedLines) * 16}
            text-anchor="middle"
            class="tick">{formatCount(y.collected)}</text
          >
        {/each}
        <text x="0" y={floor + 40} class="mark-label" fill={ink.primary}
          >Penalties collected in the year, £</text
        >
      </Svg>
    </Chart>

    <!-- A narrow chart has no room beside a mark: there the box lies over the other panel. A year's
      box stands over its column, clear of its neighbours. -->
    {#if at?.kind === "penalty"}
      {#if narrow}
        <div
          class={BOX}
          bind:offsetHeight={boxHeight}
          style:left="0px"
          style:top="{Math.max(0, Math.min(base + 28, height - boxHeight))}px"
        >
          {@render penaltyFacts(at.dot.p)}
        </div>
      {:else}
        <Tip x={at.dot.cx} y={at.dot.cy} gap={R + 9} {width} {height}>
          {@render penaltyFacts(at.dot.p)}
        </Tip>
      {/if}
    {:else if at?.kind === "year"}
      {@const y = at.year}
      {#if narrow}
        <div class={BOX} style:left="0px" style:bottom="{height - base + 8}px">
          {@render yearFacts(y)}
        </div>
      {:else}
        <div
          class={BOX}
          bind:offsetWidth={boxWidth}
          bind:offsetHeight={boxHeight}
          style:left="{Math.max(0, Math.min(width - boxWidth, bandOf(y).mid - boxWidth / 2))}px"
          style:top="{Math.max(
            0,
            (y.notices === undefined ? lowerTop : yNotices(y.notices) - 22) - boxHeight,
          )}px"
        >
          {@render yearFacts(y)}
        </div>
      {/if}
    {/if}
  {/if}
</div>
