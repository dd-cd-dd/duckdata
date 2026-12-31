<script lang="ts">
  // Twelve ridges on one axis of years, log in age, hand-drawn: a stepped histogram a kind, oldest median on
  // top. Every row is on one height scale, so all have the same area, and a row is only as tall as
  // its own highest bar needs. The upright rule is the median with its year; in the five kinds with
  // many early dates a tick on the baseline is a founding year before 1800, as those entities are
  // too small a share to show as area; a ring is one named example.
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import { formatCompact, formatCount, formatPercent, textWidth } from "../format";
  import Key, { type KeyItem } from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { AS_OF, BINS, STEP, TAX_DAY, placeOf, timeOf, type Kind, type Kinds } from "./load";
  import { formatDay, formatShare, formatMonthShort, foundedIn } from "./words";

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
        "A tick on the baseline is a year in which at least one was founded. Drawn for the five kinds with more than a handful; elsewhere most so early are typing errors",
    },
    {
      label: "One example",
      colour: ink.primary,
      mark: "ring",
      gloss: "An early member of its kind, at the founding date in its record",
    },
  ];

  /** Years with a grid line at their first day, as many as their labels leave room for. */
  const YEARS = [1000, 1500, 1800, 1900, 1950, 1980, 2000, 2010, 2020, 2024, 2026] as const;
  const FEW_YEARS = [1000, 1600, 1900, 1980, 2010, 2020] as const;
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
  /** Where a place on the axis (log10 of age + 1) falls: time runs to the right, so today is last. */
  const xOf = $derived((place: number): number => gutter + plotW * (1 - place / (BINS * STEP)));
  const grid = $derived([
    // The last New Year's label would run into the snapshot's month on a middling chart.
    ...(plotW < 560 ? FEW_YEARS : plotW < 760 ? YEARS.slice(0, -1) : YEARS).map((year) => ({
      x: xOf(placeOf(timeOf(`${String(year)}-01-01`))),
      label: String(year),
      anchor: "middle",
    })),
    { x: xOf(0) + 6, label: formatMonthShort(AS_OF), anchor: "end" },
  ]);

  interface Row {
    readonly kind: Kind;
    readonly top: number;
    readonly base: number;
    readonly heights: readonly number[];
    readonly outline: string;
    readonly median: { readonly x: number; readonly bin: number; readonly up: number };
    readonly example:
      | { readonly x: number; readonly textX: number; readonly text: string }
      | undefined;
  }

  /**
   * What an example is called and where: above its ring, in full or in short, starting at it, about
   * it, ending at it or ending short of the first tall bar, and inside the plot. The first that no
   * bar reaches up to.
   */
  function named(kind: Kind, heights: readonly number[]): Row["example"] {
    if (kind.example === undefined) return undefined;
    const { label, short, day } = kind.example;
    const x = xOf(placeOf(timeOf(day)));
    const tall = xOf((heights.findLastIndex((h) => h >= NAMED - 4) + 1) * STEP);
    const tries = [label, short].flatMap((text) => {
      const w = textWidth(text);
      return [x - RING, x - w / 2, x + RING - w, tall - 5 - w].map((from) => {
        const textX = Math.min(gutter + plotW - w, Math.max(gutter, from));
        const clear = heights.every((h, bin) => {
          const [left, right] = [xOf((bin + 1) * STEP), xOf(bin * STEP)];
          return h < NAMED - 4 || right < textX - 4 || left > textX + w + 4;
        });
        return { x, textX, text, clear };
      });
    });
    return tries.find((t) => t.clear) ?? tries.at(-1);
  }

  const layout = $derived.by(() => {
    // The tallest bar of the page, the sole proprietors' of 2017.
    const scale = (narrow ? 62 : 84) / data.peak;
    let y = HEAD;
    const rows = data.kinds.map((kind): Row => {
      const heights = kind.bins.map((n) => (n / kind.used) * scale);
      const place = placeOf(timeOf(kind.median));
      const bin = Math.min(BINS - 1, Math.floor(place / STEP));
      const x = xOf(place);
      // The rule stands clear of its own bar and of any that its year would lie across.
      const up =
        Math.max(
          ...heights.filter(
            (_, i) => xOf((i + 1) * STEP) < x + YEAR_HALF && xOf(i * STEP) > x - YEAR_HALF,
          ),
        ) + 5;
      const top = y;
      // On a narrow chart the kind is named on a line of its own, above its bars.
      const base = top + (narrow ? 20 : 8) + Math.max(26, up + 13, ...heights.map((h) => h + 2));
      y = base + (narrow ? 12 : 8);
      const outline = heights
        .map((h, i) => ({ h, i }))
        .toReversed()
        .map(({ h, i }) => `V${String(base - h)}H${String(xOf(i * STEP))}`)
        .join("");
      return {
        kind,
        top,
        base,
        heights,
        outline: `M${String(xOf(BINS * STEP))},${String(base)}${outline}V${String(base)}Z`,
        median: { x, bin, up },
        example: named(kind, heights),
      };
    });
    return { rows, floor: y, height: y + FOOT };
  });

  /** India's tax day, a sixth of the sole proprietors' dates, named left of the bar it makes. */
  const taxDay = $derived.by(() => {
    const row = layout.rows.find((r) => r.kind.id === "sole");
    if (row === undefined) return undefined;
    const bin = Math.floor(placeOf(timeOf(TAX_DAY)) / STEP);
    const [x, y] = [xOf((bin + 1) * STEP), row.base - (row.heights[bin] ?? 0)];
    const share = formatPercent(data.taxDay / row.kind.used, 0);
    return {
      x: x - 14,
      y: y + 12,
      to: { x: x + 2, y: y + 8 },
      text: narrow
        ? [`${share} on 1 July 2017,`, "when India’s GST began"]
        : [`${share} on one day, 1 July 2017, when`, "India’s goods and services tax began"],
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
      px < gutter
        ? at.median.bin
        : Math.max(0, Math.min(BINS - 1, Math.floor((1 - (px - gutter) / plotW) * BINS)));
    const example =
      at.example !== undefined && Math.hypot(px - at.example.x, py - at.base) < (narrow ? 14 : 10);
    active = { row, bin, example };
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) active = undefined;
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
    const row = Math.max(
      0,
      Math.min(layout.rows.length - 1, (active?.row ?? 0) + (active ? step[0] : 0)),
    );
    const bin = active?.bin ?? layout.rows[row]?.median.bin ?? 0;
    active = {
      row,
      bin: Math.max(0, Math.min(BINS - 1, bin + (active ? step[1] : 0))),
      example: false,
    };
    // The chart is taller than some windows: the page follows the row.
    const at = layout.rows[row];
    if (box === undefined || at === undefined) return;
    const y = box.getBoundingClientRect().top + at.base;
    const room = Math.min(160, innerHeight / 3);
    const by = y < room ? y - room : y > innerHeight - room ? y - (innerHeight - room) : 0;
    if (by !== 0) scrollBy({ top: by, behavior: "instant" });
  }

  /** What the tooltip says, and where it hangs. */
  const tip = $derived.by(() => {
    const at = active === undefined ? undefined : layout.rows[active.row];
    if (active === undefined || at === undefined) return undefined;
    const { kind, top, base, heights, example } = at;
    // A narrow chart has no room beside the bar: the box goes under its row, or above the last ones.
    const beside = base + 170 < layout.height ? base + 82 : top - 70;
    if (active.example && kind.example !== undefined && example !== undefined)
      return {
        x: example.x,
        y: base,
        beside,
        title: kind.example.name,
        rows: [
          { label: "Kind", value: kind.label },
          { label: "Founded, in its record", value: formatDay(kind.example.day) },
        ] satisfies TipRow[],
      };
    const n = kind.bins[active.bin] ?? 0;
    return {
      x: (xOf(active.bin * STEP) + xOf((active.bin + 1) * STEP)) / 2,
      y: base - (heights[active.bin] ?? 0) / 2,
      beside,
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

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<div class="font-chart space-y-3">
  <Key label="Marks" items={KEY} />
  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{layout.height}px"
    bind:this={box}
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
          {@const at = anchor === "end" ? x - 6 : x}
          <line x1={at} x2={at} y1={HEAD - 8} y2={layout.floor} stroke={ink.hairline} />
          {#each [HEAD - 13, layout.floor + 14] as y (y)}
            <text {x} {y} text-anchor={anchor} class="tick">{label}</text>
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
              x={xOf((active.bin + 1) * STEP)}
              y={base - h}
              width={plotW / BINS}
              height={h}
              fill="none"
              stroke={ink.primary}
              stroke-width="1.5"
            />
          {/if}
          {#each kind.old?.years ?? [] as year (year)}
            {@const x = xOf(placeOf(timeOf(`${String(year).padStart(4, "0")}-07-01`)))}
            <line
              x1={x}
              x2={x}
              y1={base - TICK}
              y2={base}
              stroke={kind.colour}
              stroke-width="1"
              stroke-opacity="0.6"
            />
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
        {#if taxDay}
          <Annotation x={taxDay.x} y={taxDay.y} text={taxDay.text} anchor="end" to={taxDay.to} />
        {/if}
      </svg>
      {#if tip}
        <Tip
          x={tip.x}
          y={narrow ? tip.beside : tip.y}
          gap={plotW / BINS / 2 + 10}
          {width}
          height={layout.height}
        >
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
