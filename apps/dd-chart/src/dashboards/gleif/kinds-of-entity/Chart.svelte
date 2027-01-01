<script lang="ts">
  // Twelve ridges on one axis of years, log in age, hand-drawn: a stepped histogram a kind, oldest
  // median on top. Every row is on one height scale, so all have the same area, and a row is only as
  // tall as its own highest bar needs. A founding year before 1800 is a tick on the baseline, as
  // those entities are too small a share to show as area.
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import { dismiss } from "../dismiss";
  import {
    formatCompact,
    formatCount,
    formatDay,
    formatPercent,
    spoken,
    textWidth,
    type TipRow,
  } from "../format";
  import Key, { type KeyItem } from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import { BINS, STEP, TAX_DAY, formatShare, type Kind, type Kinds } from "./load";

  let { data }: { data: Kinds } = $props();

  const KEY: readonly KeyItem[] = [
    {
      label: "Share founded by period",
      colour: COLOUR.entity,
      gloss:
        "The periods shorten towards today, from centuries to five months. All rows have one height scale, so each has the same area however many entities it holds. Funds are green, as on the rest of the page",
    },
    {
      label: "Median, with its year",
      colour: COLOUR.reference,
      mark: "line",
      gloss: "Half of the kind’s dated entities were founded before this day and half after",
    },
    {
      label: "Year before 1800",
      colour: COLOUR.entity,
      mark: "line",
      gloss:
        "A tick on the baseline is a year in which at least one was founded. Not drawn for companies or a kind with fewer than ten, where most so early are typing errors",
    },
    {
      label: "One example",
      colour: ink.primary,
      mark: "ring",
      gloss: "An early member of its kind, at the founding date in its record",
    },
  ];

  const YEAR = 365.25 * 86_400_000;
  /** The top of the plot, under the axis title and the years, and the foot, with the years again. */
  const HEAD = 44;
  const FOOT = 20;
  /** A tick for a year before 1800, and how far above the baseline an example is named. */
  const TICK = 8;
  const NAMED = 14;
  const RING = 4;
  /** Half the width of a year beside a median, with a little air. */
  const YEAR_HALF = 16;

  let width = $state(0);
  let box = $state<HTMLElement>();
  const narrow = $derived(width < 640);
  const gutter = $derived(
    narrow ? 0 : Math.ceil(Math.max(...data.kinds.map((k) => textWidth(k.label))) * 1.08) + 16,
  );
  const plotW = $derived(Math.max(1, width - gutter - 8));
  /** Where a day falls on the axis, in bins back from the files' day, and where such a place is drawn. */
  const placeOf = $derived(
    (day: string): number =>
      Math.log10((Date.parse(data.asOf) - Date.parse(day)) / YEAR + 1) / STEP,
  );
  const xOf = $derived((place: number): number => gutter + plotW * (1 - place / BINS));
  const month = new Intl.DateTimeFormat("en-GB", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
  /** Years with a grid line at their first day, as many as their labels leave room for, and the files' day. */
  const grid = $derived([
    ...(plotW < 560
      ? [1000, 1600, 1900, 1980, 2010, 2020]
      : [1000, 1500, 1800, 1900, 1950, 1980, 2000, 2010, 2020, 2024, +data.asOf.slice(0, 4)]
    )
      .map((year) => ({
        x: xOf(placeOf(`${String(year)}-01-01`)),
        label: String(year),
        anchor: "middle",
      }))
      .filter(({ x }) => x < xOf(0) - 68),
    { x: xOf(0), label: month.format(Date.parse(data.asOf)), anchor: "end" },
  ]);

  /**
   * An example is named above its ring, starting at it, or further left to end short of the first
   * tall bar, in short where there is no room for that.
   */
  function named({ example }: Kind, heights: readonly number[]) {
    if (example === undefined) return undefined;
    const end = xOf(heights.findLastIndex((h) => h >= NAMED - 4) + 1) - 5;
    const dated = (name: string) => `${name}, ${String(Number(example.day.slice(0, 4)))}`;
    const label = dated(example.label);
    const text = end - textWidth(label) < gutter ? dated(example.short) : label;
    const x = xOf(placeOf(example.day));
    return { x, text, textX: Math.max(gutter, Math.min(x - RING, end - textWidth(text))) };
  }

  const layout = $derived.by(() => {
    const scale =
      (narrow ? 62 : 84) / Math.max(...data.kinds.flatMap((k) => k.bins.map((n) => n / k.used)));
    let y = HEAD;
    const rows = data.kinds.map((kind) => {
      const heights = kind.bins.map((n) => (n / kind.used) * scale);
      const place = placeOf(kind.median);
      // The rule stands clear of its own bar and of any that its year would lie across.
      const reach = (YEAR_HALF * BINS) / plotW;
      const under = heights.slice(Math.max(0, Math.floor(place - reach)), Math.ceil(place + reach));
      const up = Math.max(...under) + 5;
      const top = y;
      // On a narrow chart the kind is named on a line of its own, above its bars.
      const base = top + (narrow ? 20 : 8) + Math.max(26, up + 13, ...heights.map((h) => h + 2));
      y = base + (narrow ? 12 : 8);
      const steps = heights.map((h, bin) => `V${String(base - h)}H${String(xOf(bin + 1))}`);
      return {
        kind,
        top,
        base,
        heights,
        outline: `M${String(xOf(0))},${String(base)}${steps.join("")}V${String(base)}Z`,
        median: { x: xOf(place), bin: Math.floor(place), up },
        example: named(kind, heights),
      };
    });
    return { rows, tenth: scale / 10, floor: y, height: y + FOOT };
  });

  /** India's tax day, a spike in the sole proprietors' dates, named left of the bar it makes. */
  const taxDay = $derived.by(() => {
    const row = layout.rows.find((r) => r.kind.id === "sole");
    if (row === undefined) return undefined;
    const bin = Math.floor(placeOf(TAX_DAY));
    const [x, y] = [xOf(bin + 1), row.base - (row.heights[bin] ?? 0)];
    const share = formatPercent(row.kind.taxDay / row.kind.used, 0);
    return {
      x: x - 14,
      y: y + 12,
      to: { x: x + 2, y: y + 8 },
      text: narrow
        ? [`${share} on ${formatDay(TAX_DAY)},`, "when India’s GST began"]
        : [
            `${share} on one day, ${formatDay(TAX_DAY)}, when`,
            "India’s goods and services tax began",
          ],
    };
  });

  /** The bar or the example the pointer, the finger or the arrow keys are on. */
  interface Active {
    readonly row: number;
    readonly bin: number;
    readonly example: boolean;
  }
  let active = $state.raw<Active>();
  let held: Active | undefined;
  const clamp = (n: number, max: number): number => Math.max(0, Math.min(max, n));
  function point(e: PointerEvent) {
    const bounds = box?.getBoundingClientRect();
    if (bounds === undefined) return;
    const [px, py] = [e.clientX - bounds.left, e.clientY - bounds.top];
    const row = layout.rows.findIndex(
      (r, i) => py >= r.top && py < (layout.rows[i + 1]?.top ?? layout.floor),
    );
    const at = layout.rows[row];
    if (at === undefined) {
      active = undefined;
      return;
    }
    // Beside the plot, on a kind's name, the row's median bar speaks for it.
    const bin =
      px < gutter ? at.median.bin : clamp(Math.floor((1 - (px - gutter) / plotW) * BINS), BINS - 1);
    const example =
      at.example !== undefined && Math.hypot(px - at.example.x, py - at.base) < (narrow ? 14 : 10);
    active = { row, bin, example };
  }
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    const steps: Partial<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, 1],
      ArrowRight: [0, -1],
    };
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    // The first press shows the top row's median bar, and the next ones move from it.
    const { row, bin } = active ?? { row: 0, bin: layout.rows[0]?.median.bin ?? 0 };
    const [down, back] = active === undefined ? [0, 0] : step;
    active = {
      row: clamp(row + down, layout.rows.length - 1),
      bin: clamp(bin + back, BINS - 1),
      example: false,
    };
    // The chart is taller than some windows: the page follows the row.
    const at = layout.rows[active.row];
    if (box === undefined || at === undefined) return;
    const y = box.getBoundingClientRect().top + at.base;
    const room = Math.min(160, innerHeight / 3);
    const by = y < room ? y - room : y > innerHeight - room ? y - (innerHeight - room) : 0;
    if (by !== 0) scrollBy({ top: by, behavior: "instant" });
  }

  /** The span of founding dates a bin holds: in months for the last seven years, else in years. */
  function foundedIn(bin: number): string {
    const write = (place: number): string => {
      // No date before 300 is used.
      if (place === BINS) return "300";
      const time = Date.parse(data.asOf) - (10 ** (place * STEP) - 1) * YEAR;
      return bin < 6 ? month.format(time) : String(new Date(time).getUTCFullYear());
    };
    return `${write(bin + 1)} to ${write(bin)}`;
  }

  /** What the tooltip says, and where it hangs: under the row it is about, or above the last ones. */
  const tip = $derived.by(() => {
    const at = active === undefined ? undefined : layout.rows[active.row];
    if (active === undefined || at === undefined) return undefined;
    const { kind, top, base, example } = at;
    const y = base + 170 < layout.height ? base + 82 : top - 70;
    if (active.example && kind.example !== undefined && example !== undefined)
      return {
        x: example.x,
        y,
        title: kind.example.name,
        rows: [
          { label: "Kind", value: kind.label },
          { label: "Founded, in its record", value: formatDay(kind.example.day) },
        ] satisfies TipRow[],
      };
    const n = kind.bins[active.bin] ?? 0;
    return {
      x: xOf(active.bin + 0.5),
      y,
      title: kind.label,
      rows: [
        {
          label: `Founded ${foundedIn(active.bin)}`,
          value: n === 0 ? "none" : `${formatShare(n, kind.used)}, or ${formatCount(n)}`,
          colour: kind.colour,
        },
        { label: "Median founding date", value: formatDay(kind.median) },
        { label: "Under 10 years old", value: formatShare(kind.under10, kind.used) },
        { label: "Over 100 years old", value: formatShare(kind.over100, kind.used) },
        {
          label: "With a usable date",
          value: `${formatCount(kind.used)} of ${formatCount(kind.entities)}`,
        },
      ] satisfies TipRow[],
    };
  });
</script>

<div class="font-chart space-y-3">
  <Key label="Marks" items={KEY} />
  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{layout.height}px"
    bind:this={box}
    {@attach dismiss(() => (active = undefined))}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="chart"
    aria-label="Founding dates of the entities with an LEI, by kind: {data.kinds
      .map(
        (k) =>
          `${k.label}, ${formatCount(k.entities)} entities with a median founding date of ${formatDay(k.median)}`,
      )
      .join('; ')}. Arrow keys move between kinds and steps of age; the table view has every kind."
    tabindex="0"
    onpointerdown={(e) => {
      held = active;
      point(e);
    }}
    onpointermove={point}
    onpointercancel={() => (active = held)}
    onpointerleave={(e) => {
      if (e.pointerType === "mouse") active = undefined;
    }}
    {onkeydown}
    onblur={() => (active = undefined)}
  >
    {#if width > 0}
      <svg {width} height={layout.height} class="block select-none" aria-hidden="true">
        {#if !narrow}
          <text x={gutter - 14} y="13" text-anchor="end" class="axis-title">Kind, entities</text>
        {/if}
        <text x={gutter} y="13" class="axis-title">Year founded (log scale of years ago)</text>
        {#each grid as { x, label, anchor } (label)}
          <line x1={x} x2={x} y1={HEAD - 8} y2={layout.floor} stroke={ink.hairline} />
          {#each [HEAD - 13, layout.floor + 14] as y (y)}
            <text {x} dx={anchor === "end" ? 6 : 0} {y} text-anchor={anchor} class="tick"
              >{label}</text
            >
          {/each}
        {/each}

        {#each layout.rows as row, i (row.kind.id)}
          {@const { kind, base, median, example } = row}
          {@const count = formatCompact(kind.entities)}
          <text
            x={narrow ? 0 : gutter - 14}
            y={narrow ? row.top + 13 : base - 15}
            text-anchor={narrow ? "start" : "end"}
            class="halo tick fill-ink! font-semibold"
            >{kind.label}{#if narrow}<tspan class="font-normal" dx="6">{count} entities</tspan
              >{/if}</text
          >
          {#if !narrow}
            <text x={gutter - 14} y={base - 1} text-anchor="end" class="tick">{count}</text>
          {/if}
          <path d={row.outline} fill={kind.colour} />
          <line x1={gutter} x2={gutter + plotW} y1={base} y2={base} stroke={ink.axis} />
          {#if active?.row === i && !active.example}
            {@const h = Math.max(3, row.heights[active.bin] ?? 0)}
            <rect
              x={xOf(active.bin + 1)}
              y={base - h}
              width={plotW / BINS}
              height={h}
              fill="none"
              stroke={ink.primary}
              stroke-width="1.5"
            />
          {/if}
          {#each kind.old?.years ?? [] as year (year)}
            {@const x = xOf(placeOf(`${String(year).padStart(4, "0")}-07-01`))}
            <line x1={x} x2={x} y1={base - TICK} y2={base} stroke={kind.colour} />
          {/each}
          <line
            x1={median.x}
            x2={median.x}
            y1={base}
            y2={base - median.up}
            stroke={COLOUR.reference}
            stroke-width="2"
          />
          <text
            x={median.x}
            y={base - median.up - 3}
            text-anchor="middle"
            class="halo mark-label font-semibold"
            fill={ink.primary}>{kind.median.slice(0, 4)}</text
          >
          {#if example}
            <text x={example.textX} y={base - NAMED} class="halo mark-label" fill={ink.primary}
              >{example.text}</text
            >
            <circle
              cx={example.x}
              cy={base}
              r={RING}
              fill={ink.hollow}
              stroke={ink.primary}
              stroke-width={active?.row === i && active.example ? 2.5 : 1.5}
            />
          {/if}
        {/each}
        {#if layout.rows[0]}
          <!-- The one height scale, at the end of the top row, where the oldest kind has next to nothing. -->
          {@const { base } = layout.rows[0]}
          <path
            d="M{xOf(0) - 4},{base - layout.tenth}h8m-4,0V{base}"
            stroke={ink.secondary}
            stroke-width="1.5"
          />
          <text x={xOf(0) - 8} y={base - layout.tenth + 4} text-anchor="end" class="halo tick"
            >10% of a kind</text
          >
        {/if}
        {#if taxDay}
          <Annotation x={taxDay.x} y={taxDay.y} text={taxDay.text} anchor="end" to={taxDay.to} />
        {/if}
      </svg>
      <p class="sr-only" role="status">{tip ? spoken(tip.title, tip.rows) : ""}</p>
      {#if tip}
        <Tip x={tip.x} y={tip.y} gap={plotW / BINS / 2 + 10} {width} height={layout.height}>
          <TipRows title={tip.title} rows={tip.rows} />
        </Tip>
      {/if}
    {/if}
  </div>
</div>

<style>
  /* A label knocked out of the grid lines and bars behind it. */
  .halo {
    paint-order: stroke;
    stroke: var(--surface);
    stroke-width: 3px;
    stroke-linejoin: round;
  }
</style>
