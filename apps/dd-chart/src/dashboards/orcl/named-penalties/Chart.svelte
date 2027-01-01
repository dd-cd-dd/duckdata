<script lang="ts">
  // Two bands on one axis of financial years: above, a dot for each penalty a statement names, by
  // its day and its sum; below, a column for the pounds collected in penalties each year. The marks
  // are plain SVG, as the two bands, the dodged dots and their labels need one layout.
  import { scaleLinear, scaleLog } from "d3-scale";
  import { Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import ArrowKeys from "../ArrowKeys.svelte";
  import { COLOUR, MAX_PENALTY_GBP, dayOf, groupBy } from "../data";
  import {
    formatCount,
    formatDay,
    formatFinancialYear,
    formatFinancialYearShort,
    formatGbp,
    formatGbpThousands,
    inWords,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow, type TipText } from "../TipRows.svelte";
  import type { Enforcement, Penalty, Year } from "./load";

  let { enforcement }: { enforcement: Enforcement } = $props();

  const { penalties, years, usual } = $derived(enforcement);

  let width = $state(0);
  const narrow = $derived(width < 640);
  const LEFT = 48;
  const RIGHT = 4;
  const LINE = 14;
  /** The gap between two dots that would touch. */
  const PAD = $derived(narrow ? 1 : 1.5);
  // Down the chart: the maximum's rule, the upper band's axis, the row for a penalty with no sum,
  // the years' names, the lower band's title and its columns.
  const HEIGHT = 332;
  const TOP = 26;
  const BASE = 194;
  const NO_SUM = BASE + 12;
  const NAMES = BASE + 30;
  const LOWER_TITLE = NAMES + 20;
  const LOWER_TOP = LOWER_TITLE + 18;
  const FLOOR = HEIGHT - 1;
  /** The ticks under the maximum. */
  const POUND_TICKS = [150, 500, 2_000] as const;

  const right = $derived(Math.max(LEFT + 1, width - RIGHT));
  const x = $derived(
    scaleLinear()
      .domain([
        dayOf(Math.min(...years.map((y) => y.year)) - 1, 4, 1),
        dayOf(Math.max(...years.map((y) => y.year)), 4, 1),
      ])
      .range([LEFT, right]),
  );
  const yPounds = $derived(
    scaleLog().domain([100, MAX_PENALTY_GBP.pounds]).range([BASE, TOP]).clamp(true),
  );
  const yCollected = $derived(
    scaleLinear()
      .domain([0, Math.max(...years.map((y) => y.collected))])
      .range([FLOOR, LOWER_TOP]),
  );

  /** A financial year's band on the axis, from its 1 April to the next. */
  const bandOf = (year: number): { x0: number; x1: number; mid: number } => {
    const [x0, x1] = [x(dayOf(year - 1, 4, 1)), x(dayOf(year, 4, 1))];
    return { x0, x1, mid: (x0 + x1) / 2 };
  };
  const bandWidth = $derived((right - LEFT) / years.length);
  const columnWidth = $derived(Math.min(48, bandWidth * 0.64));
  /** The years' names in full where a band holds one, else short, else short on every other band. */
  const yearNames = $derived.by((): { format: (year: number) => string; step: number } => {
    if (bandWidth >= textWidth("2014-15") + 12) return { format: formatFinancialYear, step: 1 };
    return { format: formatFinancialYearShort, step: bandWidth >= textWidth("14-15") + 6 ? 1 : 2 };
  });

  /** The penalties of one sum in one year, each group a row of dots. */
  const rows = $derived(
    years.flatMap(({ year }) =>
      [
        ...groupBy(
          penalties.filter((p) => p.year === year),
          (p) => p.amount,
        ),
      ].map(([amount, named]) => ({ year, amount, named })),
    ),
  );
  /** A dot's radius: the most, up to 5 px, that lets a year hold its longest row; on a phone 3 px. */
  const R = $derived.by(() => {
    const longest = Math.max(...rows.map((r) => r.named.length));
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
   * A dot per penalty at its day and sum. Dots that would touch move along their year, in the order
   * of their days; a row too long for its year is folded in two, just over and just under its sum.
   */
  const dots = $derived(
    rows.flatMap(({ year, amount, named }): Dot[] => {
      const { x0, x1 } = bandOf(year);
      const [lo, hi] = [x0 + R + 1, x1 - R - 1];
      const folds = (named.length - 1) * 2 * R <= hi - lo ? 1 : 2;
      return Array.from({ length: folds }, (_, fold) => {
        const row = named.filter((_, i) => i % folds === fold);
        const apart = Math.min(2 * R + PAD, (hi - lo) / Math.max(1, row.length - 1));
        // Each dot at its day or later, then at its day or earlier, and the mean of the two, which
        // shares a shift between the dots that cause it.
        const later = (xs: readonly number[]): number[] =>
          xs.reduce<number[]>(
            (placed, at) => [...placed, Math.max(at, lo, (placed.at(-1) ?? -Infinity) + apart)],
            [],
          );
        const earlier = (xs: readonly number[]): number[] =>
          xs.reduceRight<number[]>(
            (placed, at) => [Math.min(at, hi, (placed[0] ?? Infinity) - apart), ...placed],
            [],
          );
        const days = row.map((p) => x(p.day));
        const [late, early] = [earlier(later(days)), later(earlier(days))];
        return row.map((p, i) => ({
          p,
          cx: ((late[i] ?? lo) + (early[i] ?? lo)) / 2,
          cy:
            (amount === undefined ? NO_SUM : yPounds(amount)) +
            (fold - (folds - 1) / 2) * (2 * R + PAD),
          lapped: apart < 2 * R,
        }));
      }).flat();
    }),
  );

  /** `text` broken into lines no wider than `max` px. */
  const wrap = (text: string, max: number): string[] =>
    text.split(" ").reduce<string[]>((lines, word) => {
      const line = lines.at(-1);
      return line !== undefined && textWidth(`${line} ${word}`) <= max
        ? [...lines.slice(0, -1), `${line} ${word}`]
        : [...lines, word];
    }, []);

  /**
   * The three largest penalties, each named left of its dot in full or, where only that fits, by
   * name alone, as its height says the sum; else right of it.
   */
  const labels = $derived(
    dots
      .toSorted((a, b) => (b.p.amount ?? 0) - (a.p.amount ?? 0))
      .slice(0, 3)
      .map((d) => {
        const text = `${d.p.short} ${formatGbp(d.p.amount ?? 0)}`;
        const [before, after] = [d.cx - R - 6, d.cx + R + 6];
        const fitting = [text, d.p.short].find((t) => textWidth(t) <= before - LEFT - 2);
        return fitting === undefined
          ? { d, text: wrap(text, right - after), x: after, anchor: "start" as const }
          : { d, text: fitting, x: before, anchor: "end" as const };
      }),
  );
  /** The first dot of the usual sum, which "ten at £150" points at. */
  const usualDot = $derived(dots.find((d) => d.p.amount === usual.amount));

  /** The brackets: each year whose statement is not held, and the years since one named a firm. */
  const brackets = $derived.by(() => {
    const silent = years.filter((y) => y.silent);
    const spans = years
      .filter((y) => !y.ownStatement)
      .map(({ year }) => {
        const { x0, x1 } = bandOf(year);
        return { x1: x0 + 2, x2: x1 - 2, level: yPounds(4_000), lines: ["statement not held"] };
      });
    if (silent[0] === undefined) return spans;
    const [x1, x2] = [bandOf(silent[0].year).x0 + 4, right - 1];
    const pounds = silent.reduce((sum, y) => sum + y.collected, 0);
    const words = `no statement names a firm: ${formatGbp(pounds)} collected`;
    return [...spans, { x1, x2, level: yPounds(275), lines: wrap(words, x2 - x1 - 6) }];
  });

  /** Pounds over a column: in full where every band holds its number, else all in thousands. */
  const inFull = $derived(years.every((y) => textWidth(formatCount(y.collected)) + 3 <= bandWidth));

  /** What the pointer or the arrow keys are on: a penalty's dot, else a year. */
  let on = $state.raw<Dot | Year>();
  const onDot = $derived(on !== undefined && "p" in on ? on : undefined);
  const onYear = $derived(on !== undefined && "year" in on ? on : undefined);

  function point(e: PointerEvent & { currentTarget: HTMLElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    on =
      dots
        .map((d) => ({ d, far: Math.hypot(d.cx - px, d.cy - py) }))
        .filter((n) => n.far <= R + 9)
        .toSorted((a, b) => a.far - b.far)[0]?.d ??
      years.find(({ year }) => px >= bandOf(year).x0 && px < bandOf(year).x1);
  }
  /** A finger that lifts leaves its tooltip up; a mouse that leaves takes it away. */
  function leave(e: PointerEvent) {
    if (e.pointerType === "mouse") on = undefined;
  }

  const tip = (mark: Dot | Year): TipText => {
    if ("p" in mark) {
      const { p } = mark;
      return {
        title: p.short,
        rows: [
          { label: "Issued", value: formatDay(p.day) },
          {
            label: "Penalty",
            value: p.amount === undefined ? "sum not given" : formatGbp(p.amount),
            colour: COLOUR.named,
          },
          { label: `For: ${p.reason}.` },
          { label: "Statement of accounts", value: `${p.statement}, page ${String(p.page)}` },
        ],
      };
    }
    const named = penalties.filter((p) => p.year === mark.year).length;
    const rows: TipRow[] = [
      { label: "Collected in penalties", value: formatGbp(mark.collected), colour: COLOUR.context },
      ...(mark.issued === undefined
        ? []
        : [{ label: "Penalties issued", value: formatCount(mark.issued) }]),
      {
        label: "Penalties named in statements",
        value: !mark.ownStatement ? "not held" : named === 0 ? "none" : formatCount(named),
        colour: COLOUR.named,
      },
      {
        label: "Notices of intention",
        value: mark.notices === undefined ? "not stated" : formatCount(mark.notices),
      },
      ...(mark.ownStatement
        ? []
        : [{ label: `The pounds are from the ${mark.statedIn} statement.` }]),
      ...(mark.website
        ? [{ label: "The statement says the details are on the Registrar's website." }]
        : []),
    ];
    return {
      title: formatFinancialYear(mark.year),
      sub: `year to 31 Mar ${String(mark.year)}`,
      rows,
    };
  };
  /** The tooltip's place. A narrow chart has no room beside a mark: there it stands at the left, down to `foot`. */
  const place = $derived.by(() => {
    if (onDot !== undefined) return { x: onDot.cx, y: onDot.cy, gap: R + 9, foot: HEIGHT };
    if (onYear === undefined) return undefined;
    const x = bandOf(onYear.year).mid;
    return { x, y: LOWER_TOP, gap: columnWidth / 2 + 8, foot: NAMES - 18 };
  });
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
    role="presentation"
    onpointermove={point}
    onpointerdown={point}
    onpointerleave={leave}
  >
    {#if width > 0}
      <Chart padding={{ left: 0, right: 0, top: 0, bottom: 0 }}>
        <Svg aria-hidden="true">
          {#if onYear !== undefined}
            {@const b = bandOf(onYear.year)}
            <rect x={b.x0} y={TOP} width={b.x1 - b.x0} height={FLOOR - TOP} fill={ink.wash} />
          {/if}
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
            >maximum in law</text
          >

          <text x={LEFT - 7} y={NO_SUM} dy="0.32em" text-anchor="end" class="tick">no sum</text>

          <!-- The years: one axis for both bands, a tick at each 1 April, the names between them. -->
          <line x1={LEFT} x2={right} y1={BASE} y2={BASE} stroke={ink.axis} />
          {#each years as y, i (y.year)}
            {@const b = bandOf(y.year)}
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
            {@const b = bandOf(y.year)}
            <rect
              x={b.mid - columnWidth / 2}
              y={yCollected(y.collected)}
              width={columnWidth}
              height={FLOOR - yCollected(y.collected)}
              fill={COLOUR.context}
            />
            <text
              x={b.mid}
              y={yCollected(y.collected) - 5}
              text-anchor="middle"
              class="mark-label"
              fill={ink.primary}
              >{inFull ? formatCount(y.collected) : formatGbpThousands(y.collected)}</text
            >
          {/each}
          <line x1={LEFT} x2={right} y1={FLOOR} y2={FLOOR} stroke={ink.axis} />

          {#each brackets as b (b.x1)}
            <Annotation
              x={(b.x1 + b.x2) / 2}
              y={b.level - 9 - (b.lines.length - 1) * LINE}
              anchor="middle"
              text={b.lines}
              span={{ x1: b.x1, y1: b.level, x2: b.x2, y2: b.level }}
            />
          {/each}

          {#if usualDot !== undefined}
            <Annotation
              x={usualDot.cx - R - (narrow ? 14 : 20)}
              y={usualDot.cy + 4}
              anchor="end"
              text="{inWords(usual.times)} at {formatGbp(usual.amount)}"
              to={{ x: usualDot.cx - R, y: usualDot.cy }}
            />
          {/if}

          {#each dots as d (d.p)}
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
          {#each labels as l (l.d)}
            <Annotation x={l.x} y={l.d.cy + 4} text={l.text} anchor={l.anchor} />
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

      <ArrowKeys
        label="A dot for each of the {penalties.length} penalties a statement of accounts names, by day and pounds on a log scale up to the maximum of {formatGbp(
          MAX_PENALTY_GBP.pounds,
        )}, above a column of pounds collected in penalties for each of {years.length} financial years. Left and right arrows move between penalties or between years, up and down from one to the other; the table view has every penalty."
        lines={[dots.toSorted((a, b) => a.cx - b.cx || a.cy - b.cy), years]}
        along={(m: Dot | Year) => ("p" in m ? m.cx : bandOf(m.year).mid)}
        at={on}
        choose={(m: Dot | Year | undefined) => (on = m)}
        {tip}
      />
      {#if on !== undefined && place !== undefined}
        <Tip
          x={narrow ? 0 : place.x}
          y={narrow ? place.foot : place.y}
          gap={narrow ? 0 : place.gap}
          {width}
          height={narrow ? place.foot : HEIGHT}
        >
          <TipRows {...tip(on)} />
        </Tip>
      {/if}
    {/if}
  </div>
</div>
