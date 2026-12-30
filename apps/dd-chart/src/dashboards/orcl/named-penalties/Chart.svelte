<script lang="ts">
  // One figure of two bands on one axis of financial years. Above, a dot for each penalty a
  // statement names, at its day and its sum on a log pound axis that runs up to the most the law
  // allows; below, a column for the pounds collected in penalties each year. A bracket spans the
  // years in which the columns go on and no statement names a firm, and another the year whose
  // statement is not held.
  // LayerChart holds the drawing; the marks are plain SVG on scales of the chart's own width, as
  // the two bands, the dodged dots and the labels that must clear them need one layout.
  import { scaleLinear, scaleLog } from "d3-scale";
  import { Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR, MAX_PENALTY_GBP } from "../data";
  import {
    formatCount,
    formatDay,
    formatFinancialYear,
    formatFinancialYearShort,
    formatGbp,
    formatGbpThousands,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { dodge } from "./dodge";
  import { inWords, type Enforcement, type Penalty, type Year } from "./load";

  let { enforcement }: { enforcement: Enforcement } = $props();

  const penalties = $derived(enforcement.penalties);
  const years = $derived(enforcement.years);
  const silent = $derived(enforcement.silent);

  let width = $state(0);
  const narrow = $derived(width < 640);
  const LEFT = 48;
  const RIGHT = 4;
  const LINE = 14;
  /** The gap between two dots that would touch. */
  const PAD = $derived(narrow ? 1 : 1.5);
  // Down the chart: the upper band from the maximum's rule at `TOP` to its axis at `BASE`, the row
  // under the axis for a penalty with no sum, the years' names, the lower band's title, and the
  // columns from `LOWER_TOP` down to `FLOOR`.
  const HEIGHT = 332;
  const TOP = 26;
  const BASE = 194;
  const NO_SUM = BASE + 12;
  const NAMES = BASE + 30;
  const LOWER_TITLE = NAMES + 20;
  const LOWER_TOP = LOWER_TITLE + 18;
  const FLOOR = HEIGHT - 1;
  /** Where the pound axis starts, and its ticks under the maximum. */
  const LEAST = 100;
  const POUND_TICKS = [150, 500, 2_000] as const;

  const right = $derived(Math.max(LEFT + 1, width - RIGHT));
  const x = $derived(
    scaleLinear()
      .domain([years[0].start, (years.at(-1) ?? years[0]).end + 1])
      .range([LEFT, right]),
  );
  const yPounds = $derived(
    scaleLog().domain([LEAST, MAX_PENALTY_GBP.pounds]).range([BASE, TOP]).clamp(true),
  );
  const yCollected = $derived(
    scaleLinear()
      .domain([0, Math.max(1, ...years.map((y) => y.collected))])
      .range([FLOOR, LOWER_TOP]),
  );

  /** A year's band on the axis. */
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

  /** The most penalties of one sum in one year: the longest row of dots a year must hold. */
  const longest = $derived(
    Math.max(
      ...penalties.map(
        (p) => penalties.filter((q) => q.year === p.year && q.amount === p.amount).length,
      ),
    ),
  );
  /**
   * A dot's radius: the 5 px that lets a year hold its longest row, or less down to 2.5; in a year
   * narrower than that (a phone) 3 px, and the row is folded in two: see dodge.ts.
   */
  const R = $derived.by(() => {
    const inRow = Math.min(5, (bandWidth - 2 - (longest - 1) * PAD) / (2 * longest));
    return inRow >= 2.5 ? inRow : 3;
  });

  interface Dot {
    readonly p: Penalty;
    readonly cx: number;
    readonly cy: number;
    /** True where the dots of its row overlap, and each is outlined to stay countable. */
    readonly lapped: boolean;
  }
  /**
   * A dot per penalty at its day and sum, moved along its year, never off its sum, where two would
   * overlap: see dodge.ts.
   */
  const dots = $derived.by((): Dot[] => {
    if (width === 0) return [];
    return dodge(
      penalties.map((p) => {
        const year = years.find((y) => y.year === p.year);
        return {
          of: p,
          x: x(p.day),
          y: p.amount === undefined ? NO_SUM : yPounds(p.amount),
          lo: year === undefined ? LEFT : x(year.start),
          hi: year === undefined ? right : x(year.end + 1),
        };
      }),
      R,
      PAD,
    ).map((spot) => ({ p: spot.of, cx: spot.cx, cy: spot.cy, lapped: spot.lapped }));
  });

  /** `text` broken into lines no wider than `max` px. */
  const wrap = (text: string, max: number): string[] =>
    text.split(" ").reduce<string[]>((lines, word) => {
      const line = lines.at(-1);
      return line !== undefined && textWidth(`${line} ${word}`) <= max
        ? [...lines.slice(0, -1), `${line} ${word}`]
        : [...lines, word];
    }, []);

  interface Label {
    readonly key: string;
    readonly lines: readonly string[];
    readonly x: number;
    /** The baseline of its first line. */
    readonly y: number;
    readonly anchor: "start" | "end";
  }
  /** How many penalties are named beside their dots: the largest. */
  const NAMED = 3;
  /** The largest penalties, each named left of its dot where the name fits there, else right of it. */
  const labels = $derived(
    dots
      .filter((d) => d.p.amount !== undefined)
      .toSorted((a, b) => (b.p.amount ?? 0) - (a.p.amount ?? 0))
      .slice(0, NAMED)
      .map((d): Label => {
        const text = `${d.p.short} ${formatGbp(d.p.amount ?? 0)}`;
        const key = `${d.p.firm} ${String(d.p.day)}`;
        const [before, after] = [d.cx - R - 6, d.cx + R + 6];
        // On the left in full, or by its name alone (its height says the sum) where that is all that fits.
        const fitting = [text, d.p.short].find((t) => textWidth(t) <= before - LEFT - 2);
        if (fitting !== undefined)
          return { key, lines: [fitting], x: before, y: d.cy + 4, anchor: "end" };
        return { key, lines: wrap(text, right - after), x: after, y: d.cy + 4, anchor: "start" };
      }),
  );

  /** The usual sum, said beside the first of its dots: "ten at £150". */
  const usual = $derived.by(() => {
    const first = dots
      .filter((d) => d.p.amount === enforcement.usual.amount)
      .toSorted((a, b) => a.cx - b.cx)[0];
    if (first === undefined) return undefined;
    const times = enforcement.usual.times;
    return {
      text: `${inWords(times)} at ${formatGbp(enforcement.usual.amount)}`,
      x: first.cx - R - (narrow ? 14 : 20),
      y: first.cy + 4,
      to: { x: first.cx - R, y: first.cy },
    };
  });

  /** The bracket over the years that name no firm, and its words in as many lines as they need. */
  const bracket = $derived.by(() => {
    if (silent === undefined) return undefined;
    const [x1, x2] = [x(silent.years[0].start) + 4, right - 1];
    const words = `no statement names a firm: ${formatGbp(silent.collected)} collected`;
    // As few lines as the span holds, then as even as that number of lines allows.
    const most = wrap(words, x2 - x1 - 6);
    const lines =
      Array.from({ length: 20 }, (_, i) => wrap(words, (x2 - x1 - 6) * (0.5 + i / 40))).find(
        (even) => even.length === most.length,
      ) ?? most;
    const level = (yPounds(POUND_TICKS[0]) + yPounds(POUND_TICKS[1])) / 2;
    return { x1, x2, level, lines, y: level - 9 - (lines.length - 1) * LINE };
  });

  /** A box of the chart that words or a mark fill. */
  interface Box {
    readonly x0: number;
    readonly x1: number;
    readonly y0: number;
    readonly y1: number;
  }
  /** The box of lines of mark-label text from their first baseline, to under a tail where the last has one. */
  const textBox = (
    lines: readonly string[],
    at: number,
    y: number,
    anchor: "start" | "middle" | "end",
  ): Box => {
    const wide = Math.max(0, ...lines.map(textWidth));
    const x0 = anchor === "start" ? at : anchor === "middle" ? at - wide / 2 : at - wide;
    const tail = /[gjpqy,;]/.test(lines.at(-1) ?? "") ? 4 : 1;
    return { x0, x1: x0 + wide, y0: y - 11, y1: y + (lines.length - 1) * LINE + tail };
  };
  /**
   * The bracket over the first year whose own statement is not held, so that nothing could name its
   * penalties: an empty year, but not one whose statement was read and names nobody. It stands on
   * the level of the other bracket where its words have room there; else (a narrow chart, where the
   * names of the largest penalties run over the year) as low as it is clear of every dot and label,
   * the words moved along the bracket if they must be.
   */
  const unheld = $derived.by(() => {
    const year = years.find((y) => !y.ownStatement);
    if (year === undefined || width === 0) return undefined;
    const [x1, x2] = [x(year.start) + 2, x(year.end + 1) - 2];
    const text = "statement not held";
    const taken: Box[] = [
      ...labels.map((l) => textBox(l.lines, l.x, l.y, l.anchor)),
      ...(usual === undefined ? [] : [textBox([usual.text], usual.x, usual.y, "end")]),
      ...(bracket === undefined
        ? []
        : [
            textBox(bracket.lines, (bracket.x1 + bracket.x2) / 2, bracket.y, "middle"),
            { x0: bracket.x1, x1: bracket.x2, y0: bracket.level, y1: bracket.level + 5 },
          ]),
      ...dots.map((d) => ({ x0: d.cx - R, x1: d.cx + R, y0: d.cy - R, y1: d.cy + R })),
    ];
    /** True where `b` is in the plot with 2 px each side and `room` px above and below it. */
    const clear = (b: Box, room: number): boolean =>
      b.x0 >= LEFT &&
      b.x1 <= right &&
      taken.every(
        (t) => b.x1 + 2 < t.x0 || b.x0 - 2 > t.x1 || b.y1 + room < t.y0 || b.y0 - room > t.y1,
      );
    const mid = (x1 + x2) / 2;
    const level = (yPounds(POUND_TICKS[0]) + yPounds(POUND_TICKS[1])) / 2;
    // How far the words may move: until one end of them is over the end of the bracket.
    const slack = Math.abs(textWidth(text) / 2 - (x2 - x1) / 2);
    const lowest = yPounds(POUND_TICKS[0]) - R - 6;
    const place = [
      { level, mid, room: 6 },
      ...Array.from(
        { length: Math.max(0, Math.floor(lowest - TOP - 28)) },
        (_, i) => lowest - i,
      ).flatMap((low) =>
        Array.from({ length: 41 }, (_, i) => ((i % 2 === 0 ? -i : i + 1) / 40) * slack).map(
          (shift) => ({ level: low, mid: mid + shift, room: 1 }),
        ),
      ),
    ].find(
      (p) =>
        clear(textBox([text], p.mid, p.level - 9, "middle"), p.room) &&
        clear({ x0: x1, x1: x2, y0: p.level, y1: p.level + 5 }, 1),
    ) ?? { level, mid };
    return { text, x1, x2, level: place.level, x: place.mid, y: place.level - 9 };
  });

  /**
   * The pounds over a column: in full where every year's band holds its number, else every one in
   * thousands to one decimal ("5.1", "0.9"; the axis title says so), so that a phone names every
   * column in one form.
   */
  const inFull = $derived(years.every((y) => textWidth(formatCount(y.collected)) + 3 <= bandWidth));
  const sumText = $derived(inFull ? formatCount : formatGbpThousands);
  /**
   * The pounds over each column: a stated nought first, as it has no column to say it, then the
   * years no statement names a firm in, then the rest, each the largest first. One that would run
   * into a sum already written is left to the tooltip and the table.
   */
  const sums = $derived(
    years
      .toSorted(
        (a, b) =>
          Number(b.collected === 0) - Number(a.collected === 0) ||
          Number(silent?.years.includes(b) ?? false) - Number(silent?.years.includes(a) ?? false) ||
          b.collected - a.collected,
      )
      .reduce<{ year: Year; x: number; y: number; half: number }[]>((kept, year) => {
        const sum = {
          year,
          x: bandOf(year).mid,
          y: yCollected(year.collected) - 5,
          half: textWidth(sumText(year.collected)) / 2,
        };
        return kept.some(
          (k) => Math.abs(k.x - sum.x) < k.half + sum.half + 1 && Math.abs(k.y - sum.y) < LINE,
        )
          ? kept
          : [...kept, sum];
      }, []),
  );

  // What the pointer is on: a penalty's dot, or a year of the lower band.
  type At =
    | { readonly kind: "penalty"; readonly dot: Dot }
    | { readonly kind: "year"; readonly year: Year };
  let at = $state.raw<At>();
  const onDot = $derived(at?.kind === "penalty" ? at.dot : undefined);
  const onYear = $derived(at?.kind === "year" ? at.year : undefined);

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
      py > NAMES - 14 ? years.find((y) => px >= x(y.start) && px < x(y.end + 1)) : undefined;
    at =
      dot !== undefined
        ? { kind: "penalty", dot }
        : year !== undefined
          ? { kind: "year", year }
          : undefined;
  }
  /** A finger that lifts leaves its tooltip up; a mouse that leaves takes it away. */
  function leave(e: PointerEvent) {
    if (e.pointerType === "mouse") at = undefined;
  }

  const penaltyRows = (p: Penalty): TipRow[] => [
    { label: "Issued", value: formatDay(p.day) },
    {
      label: "Penalty",
      value: p.amount === undefined ? "sum not given" : formatGbp(p.amount),
      colour: COLOUR.named,
    },
    { label: `For: ${p.reason}.` },
    { label: "Statement of accounts", value: `${p.statement}, page ${String(p.page)}` },
    { label: `“${p.quote}”` },
  ];
  const yearRows = (y: Year): TipRow[] => [
    {
      label: "Collected in penalties",
      value: formatGbp(y.collected),
      colour: COLOUR.context,
    },
    {
      label: "Named penalties",
      value: y.ownStatement ? formatCount(y.named) : "not held",
      colour: COLOUR.named,
    },
    ...(!y.ownStatement
      ? [{ label: `The pounds are from the ${y.statedIn} statement.` }]
      : y.website
        ? [{ label: "The statement says the details are on the Registrar's website." }]
        : []),
  ];
</script>

<div class="font-chart space-y-3">
  <Key
    label="What the marks are"
    items={[
      { label: "Named penalty", colour: COLOUR.named, mark: "dot" },
      {
        label: "No sum given",
        colour: COLOUR.named,
        mark: "ring",
        gloss: "A penalty the statement names without its sum, under the axis at its day",
      },
      {
        label: "Pounds collected",
        colour: COLOUR.context,
        gloss: "Pounds received in penalties in the financial year, whenever they were imposed",
      },
    ]}
  />
  <div
    class="relative"
    style:height="{HEIGHT}px"
    bind:clientWidth={width}
    role="img"
    aria-label="A dot for each of the {penalties.length} penalties a statement of accounts names, by day and pounds on a log scale up to the maximum of {formatGbp(
      MAX_PENALTY_GBP.pounds,
    )}, above a column of pounds collected in penalties for each of {years.length} financial years; the table view has every penalty."
    onpointermove={point}
    onpointerdown={point}
    onpointerleave={leave}
  >
    {#if width > 0}
      <Chart padding={{ left: 0, right: 0, top: 0, bottom: 0 }}>
        <Svg>
          <text x="0" y="13" class="axis-title">Named penalties, £ (log scale)</text>

          <!-- The pound axis: light gridlines, and the most the law allows as the rule at the top. -->
          {#each POUND_TICKS as v (v)}
            <line x1={LEFT} x2={right} y1={yPounds(v)} y2={yPounds(v)} stroke={ink.hairline} />
            <text x={LEFT - 7} y={yPounds(v)} dy="0.32em" text-anchor="end" class="tick"
              >{formatGbp(v)}</text
            >
          {/each}
          <line
            x1={LEFT}
            x2={right}
            y1={TOP}
            y2={TOP}
            stroke={COLOUR.reference}
            stroke-width="1.5"
          />
          <text x={LEFT - 7} y={TOP} dy="0.32em" text-anchor="end" class="tick"
            >{formatGbp(MAX_PENALTY_GBP.pounds)}</text
          >
          <text x={right} y={TOP + 15} text-anchor="end" class="mark-label" fill={ink.primary}
            >maximum in law: {formatGbp(MAX_PENALTY_GBP.pounds)}</text
          >

          <text x={LEFT - 7} y={NO_SUM} dy="0.32em" text-anchor="end" class="tick">no sum</text>

          <!-- The years: one axis for both bands, a tick at each 1 April, the names between them. -->
          <line x1={LEFT} x2={right} y1={BASE} y2={BASE} stroke={ink.axis} />
          {#each years as y, i (y.year)}
            {@const b = bandOf(y)}
            {#if y === onYear}
              <rect
                x={b.x0}
                y={NAMES - 14}
                width={b.x1 - b.x0}
                height={FLOOR - NAMES + 14}
                fill={ink.wash}
              />
            {/if}
            {#if i > 0}
              <line x1={b.x0} x2={b.x0} y1={BASE} y2={BASE + 4} stroke={ink.axis} />
            {/if}
            {#if i % yearNames.step === 0}
              <text x={b.mid} y={NAMES} text-anchor="middle" class="tick"
                >{yearNames.format(y.year)}</text
              >
            {/if}
          {/each}

          <!-- The lower band: pounds collected, a column a year. A stated nought is its number alone. -->
          <text x="0" y={LOWER_TITLE} class="axis-title"
            >Collected in penalties in the year, {inFull ? "£" : "£ thousand"}</text
          >
          {#each years as y (y.year)}
            {@const b = bandOf(y)}
            <rect
              x={b.mid - columnWidth / 2}
              y={yCollected(y.collected)}
              width={columnWidth}
              height={FLOOR - yCollected(y.collected)}
              fill={COLOUR.context}
            />
          {/each}
          <line x1={LEFT} x2={right} y1={FLOOR} y2={FLOOR} stroke={ink.axis} />
          {#each sums as s (s.year.year)}
            <text x={s.x} y={s.y} text-anchor="middle" class="mark-label" fill={ink.primary}
              >{sumText(s.year.collected)}</text
            >
          {/each}

          {#if bracket !== undefined}
            <Annotation
              x={(bracket.x1 + bracket.x2) / 2}
              y={bracket.y}
              anchor="middle"
              text={bracket.lines}
              span={{ x1: bracket.x1, y1: bracket.level, x2: bracket.x2, y2: bracket.level }}
            />
          {/if}

          {#if unheld !== undefined}
            <Annotation
              x={unheld.x}
              y={unheld.y}
              anchor="middle"
              text={unheld.text}
              span={{ x1: unheld.x1, y1: unheld.level, x2: unheld.x2, y2: unheld.level }}
            />
          {/if}

          {#if usual !== undefined}
            <Annotation x={usual.x} y={usual.y} anchor="end" text={usual.text} to={usual.to} />
          {/if}

          {#each dots as d (`${d.p.firm} ${String(d.p.day)}`)}
            <circle
              cx={d.cx}
              cy={d.cy}
              r={d.p.amount === undefined ? R - 0.75 : R}
              fill={d.p.amount === undefined ? "none" : COLOUR.named}
              stroke={d.p.amount === undefined ? COLOUR.named : ink.surface}
              stroke-width={d.p.amount === undefined ? 1.5 : d.lapped ? 2 : 0}
              paint-order="stroke"
              opacity={onDot === undefined || onDot === d ? 1 : 0.4}
            />
          {/each}
          {#each labels as l (l.key)}
            <text
              x={l.x}
              y={l.y}
              text-anchor={l.anchor}
              class="mark-label pointer-events-none"
              fill={ink.primary}
              stroke={ink.surface}
              stroke-width="3"
              stroke-linejoin="round"
              paint-order="stroke"
            >
              {#each l.lines as line, i (i)}
                <tspan x={l.x} dy={i === 0 ? 0 : LINE}>{line}</tspan>
              {/each}
            </text>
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
        </Svg>
      </Chart>

      <!-- A narrow chart has no room beside a mark: there Tip is pinned to the left, a penalty's
        hung under its dot and a year's stood on the years' names, clear of the lower band. -->
      {#if at?.kind === "penalty"}
        {@const p = at.dot.p}
        {#if narrow}
          <div class="absolute inset-x-0" style:top="{at.dot.cy + R + 10}px">
            <Tip x={0} y={0} gap={0} {width} height={HEIGHT}>
              <TipRows title={p.short} rows={penaltyRows(p)} />
            </Tip>
          </div>
        {:else}
          <Tip x={at.dot.cx} y={at.dot.cy} gap={R + 9} {width} height={HEIGHT}>
            <TipRows title={p.short} rows={penaltyRows(p)} />
          </Tip>
        {/if}
      {:else if at?.kind === "year"}
        {@const y = at.year}
        {#if narrow}
          <Tip x={0} y={NAMES} gap={0} {width} height={NAMES - 18}>
            <TipRows title={y.label} sub="year to {formatDay(y.end)}" rows={yearRows(y)} />
          </Tip>
        {:else}
          <Tip x={bandOf(y).mid} y={LOWER_TOP} gap={columnWidth / 2 + 8} {width} height={HEIGHT}>
            <TipRows title={y.label} sub="year to {formatDay(y.end)}" rows={yearRows(y)} />
          </Tip>
        {/if}
      {/if}
    {/if}
  </div>
</div>
