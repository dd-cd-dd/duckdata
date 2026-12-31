<script lang="ts">
  // Rows of quarterly columns on one time axis: a tall row for the world, then a short one for each
  // large jurisdiction, each to its own peak, as one scale would leave the smaller waves 3 px high.
  // Columns stack by today's status with the current ones on the baseline, where they compare best.
  // Plain SVG on scales of the box's own size: no layout of LayerChart's has rows of unlike heights
  // that share a pointer.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import {
    formatCompact,
    formatCount,
    formatPercent,
    formatPercentWhole,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import {
    NOTES,
    RULES,
    formatQuarter,
    quarterAt,
    quarterYear,
    type Fate,
    type Growth,
    type Row,
  } from "./load";

  let { model }: { model: Growth } = $props();

  /** From the baseline up. Ended is 60% of the context's grey, which stays the same in a white tooltip. */
  const STATES = [
    {
      key: "current",
      label: "Current",
      colour: COLOUR.entity,
      gloss: "The registration is up to date today",
    },
    {
      key: "lapsed",
      label: "Lapsed",
      colour: COLOUR.context,
      gloss: "Not renewed when due. The entity may well be in business",
    },
    {
      key: "ended",
      label: "Ended",
      colour: `color-mix(in srgb, ${COLOUR.context} 60%, var(--figure-background))`,
      gloss: "The entity closed or merged, or the LEI was a duplicate or issued in error",
    },
  ] as const;

  let width = $state(0);
  /** Too narrow for names beside the rows: they go above, with the figures at the right in words. */
  const narrow = $derived(width < 620);
  /** Wide enough for the notes beside the peaks; else the tooltip has them. */
  const roomy = $derived(width >= 1000);

  const WORLD = 140;
  const COUNTRY = 34;
  /** Between two rows: the label of a peak, and on a narrow chart the row's name above that. */
  const gap = $derived(narrow ? 34 : 20);
  /** The years under the world's row, and again under the last. */
  const YEARS = 22;
  /** Over the plot: the names of the rules, and on a narrow chart the world's name and figures above them. */
  const top = $derived(narrow ? 40 : 22);
  /** Right of the plot: the width of a total. */
  const TOTAL = 66;
  /** Right of the plot: how many LEIs in all, then what became of those that have been due. */
  const bar = $derived(roomy ? 96 : 44);
  const pad = $derived(
    narrow ? { left: 0, right: 0 } : { left: 102, right: TOTAL + 18 + bar + 40 },
  );
  const plot = $derived(Math.max(0, width - pad.left - pad.right));

  /** Each row with where it stands: `y` is its top, `y + h` its baseline. */
  const rows = $derived(
    [model.world, ...model.countries].map((row, i) => ({
      row,
      y: i === 0 ? top : top + WORLD + YEARS + gap + (i - 1) * (COUNTRY + gap),
      h: i === 0 ? WORLD : COUNTRY,
    })),
  );
  const bottom = $derived((rows.at(-1)?.y ?? 0) + (rows.at(-1)?.h ?? 0));
  const height = $derived(bottom + YEARS);

  const xs = $derived(
    scaleLinear()
      .domain([0, model.span])
      .range([pad.left, pad.left + plot]),
  );
  const step = $derived(plot / model.span);
  const thick = $derived(step - (step > 7 ? 1.5 : 1));
  /** The world's scale ends on a round 100,000; every other row's on its own peak. */
  const worldTop = $derived(Math.ceil(model.world.peak.issued / 100_000) * 100_000);
  const worldTicks = $derived(
    Array.from({ length: worldTop / 100_000 }, (_, i) => (i + 1) * 100_000).filter(
      (t) => !narrow || t % 200_000 === 0,
    ),
  );
  const ys = $derived(
    rows.map(({ row, y, h }) =>
      scaleLinear()
        .domain([0, row === model.world ? worldTop : row.peak.issued])
        .range([y + h, y]),
    ),
  );
  const years = $derived(
    Array.from({ length: model.span / 4 }, (_, i) => ({
      year: quarterYear(i * 4),
      at: i * 4,
    })).filter(({ at }) => at % (narrow ? 16 : 8) === (narrow ? 8 : 0)),
  );
  const rules = $derived(RULES.map((r) => ({ ...r, at: quarterAt(r.day) })));

  /**
   * A row's columns as one path a status: 708 columns of three parts would be 2,124 elements, and
   * nothing is asked of one alone.
   */
  const paths = $derived(
    rows.map(({ row }, i) => {
      const scale = ys[i];
      return STATES.map((state, s) => ({
        ...state,
        d: row.quarters
          .flatMap((q) => {
            const from = STATES.slice(0, s).reduce((sum, below) => sum + q[below.key], 0);
            if (scale === undefined || q[state.key] === 0) return [];
            const x = xs(q.quarter) + (step - thick) / 2;
            return `M${x.toFixed(2)},${scale(from).toFixed(2)}h${thick.toFixed(2)}V${scale(from + q[state.key]).toFixed(2)}h${(-thick).toFixed(2)}Z`;
          })
          .join(""),
      }));
    }),
  );

  /** The peak's count over its column, on the side that keeps clear of a rule. */
  const peakLabel = (row: Row) => {
    const text =
      row === model.world ? formatCount(row.peak.issued) : formatCompact(row.peak.issued);
    const [left, right] = [xs(row.peak.quarter), xs(row.peak.quarter + 1)];
    // The world's own scale leaves no room above: its count goes left of the column's head.
    if (row === model.world) return { text, x: left - 4, anchor: "end" as const };
    const crossed = rules.some((r) => xs(r.at) < right - 2 && xs(r.at) > right - textWidth(text));
    return crossed
      ? { text, x: left + 3, anchor: "start" as const }
      : { text, x: right - 1, anchor: "end" as const };
  };
  /** The notes beside three peaks, while each is still the busiest quarter of its row. */
  const notes = $derived(
    NOTES.flatMap((n) => {
      const at = rows.find(
        ({ row }) => row.country === n.country && row.peak.quarter === n.quarter,
      );
      return at === undefined
        ? []
        : [
            {
              ...n,
              y: at.y,
              text:
                n.country === "CN" && model.china.day !== ""
                  ? [`100,000th LEI on ${model.china.day};`, "the goal was the end of that year"]
                  : n.text,
            },
          ];
    }),
  );

  const share = (part: number, of: Fate): string =>
    of.issued === 0 ? "" : formatPercent(part / of.issued);

  /** The row and the quarter the pointer or the arrow keys are on, by index. */
  let active = $state.raw<{ readonly row: number; readonly col: number }>();
  let held: typeof active;
  let box = $state<HTMLElement>();
  const columns = $derived(model.world.quarters.length);
  const first = $derived(model.world.quarters[0]?.quarter ?? 0);

  const picked = $derived.by(() => {
    const at = rows[active?.row ?? -1];
    const q = at?.row.quarters[active?.col ?? -1];
    if (at === undefined || q === undefined) return undefined;
    const says = [
      ...(at.row === model.world || at.row.peak.quarter !== q.quarter
        ? []
        : NOTES.filter((n) => n.country === at.row.country && n.quarter === q.quarter)),
      // The quarter a rule began in, and the one before it, when most got ready.
      ...RULES.filter((r) => [0, 1].includes(Math.floor(quarterAt(r.day)) - q.quarter)),
    ][0]?.says;
    const tip: { label: string; value?: string; colour?: string }[] = [
      { label: "LEIs issued", value: formatCount(q.issued) },
      ...(q.issued === 0
        ? []
        : STATES.map((s) => ({
            label: `${s.label} today`,
            value: `${formatCount(q[s.key])} (${share(q[s.key], q)})`,
            colour: s.colour,
          }))),
      ...(says === undefined ? [] : [{ label: says }]),
    ];
    // The middle of the tooltip: level with the row, beside the column. A narrow chart has no room
    // beside it, so there it stands over the row's name, clear of a finger, or under the world's
    // years. Its height is 38 px and 16 a line, a wrapped line aside.
    const half = 19 + tip.length * 8;
    const middle = !narrow
      ? at.y + at.h / 2
      : at.row === model.world
        ? at.y + at.h + YEARS + 4 + half
        : at.y - 36 - half;
    return { ...at, q, tip, middle };
  });

  /**
   * The column and the row at the pointer, the gap over a row being its own. A finger keeps what it
   * chose after it lifts, and a drag that began sideways moves the choice with it.
   */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left, e.clientY - bounds.top];
    const col = Math.floor(xs.invert(x)) - first;
    const row = rows.findIndex((r) => y <= r.y + r.h + 2);
    active =
      row < 0 || x < pad.left - 4 || x > pad.left + plot + 4
        ? undefined
        : { row, col: Math.max(0, Math.min(columns - 1, col)) };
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
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
      PageUp: [0, -4],
      PageDown: [0, 4],
    };
    const by = steps[e.key];
    if (by === undefined) return;
    e.preventDefault();
    // The first key opens the world's peak, the column the title is about.
    active =
      active === undefined
        ? { row: 0, col: model.world.peak.quarter - first }
        : {
            row: Math.max(0, Math.min(rows.length - 1, active.row + by[0])),
            col: Math.max(0, Math.min(columns - 1, active.col + by[1])),
          };
    // The chart is taller than some windows: the page follows the row, with room for its tooltip.
    const at = rows[active.row];
    if (box === undefined || at === undefined) return;
    const y = box.getBoundingClientRect().top + at.y + at.h / 2;
    const room = Math.min(120, innerHeight / 3);
    const scroll = y < room ? y - room : y > innerHeight - room ? y - (innerHeight - room) : 0;
    if (scroll !== 0) scrollBy({ top: scroll, behavior: "instant" });
  }
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

{#snippet yearAxis(y: number)}
  <line x1={pad.left} x2={pad.left + plot} y1={y} y2={y} stroke={ink.axis} />
  {#each years as { year, at } (year)}
    <line x1={xs(at)} x2={xs(at)} y1={y} y2={y + 4} stroke={ink.axis} />
    <text
      x={xs(at)}
      y={y + 16}
      text-anchor={at === 0 && narrow ? "start" : "middle"}
      class="tick"
      stroke={ink.surface}
      stroke-width="3"
      stroke-linejoin="round"
      paint-order="stroke">{year}</text
    >
  {/each}
{/snippet}

<div class="font-chart space-y-3">
  <Key label="Status today" items={STATES} />

  <div>
    <p class="axis-title">LEIs issued a quarter</p>
    <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <div
      class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      style:height="{height}px"
      bind:this={box}
      bind:clientWidth={width}
      role="application"
      aria-roledescription="chart"
      aria-label="Columns of the LEIs issued in each quarter, {formatQuarter(
        first,
      )} to {formatQuarter(first + columns - 1)}, by their status today: the world, then {model
        .countries
        .length} jurisdictions, each on its own scale. Arrow keys move between quarters and rows; the table view has a line for each row."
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
        <svg {width} {height} class="block">
          <!-- The quarter in hand, through every row, so its columns compare down the page. -->
          {#if picked !== undefined}
            <rect
              x={xs(picked.q.quarter)}
              y={top}
              width={step}
              height={bottom - top}
              fill={ink.track}
            />
          {/if}

          {#each worldTicks as t (t)}
            {@const y = ys[0]?.(t) ?? 0}
            <line x1={pad.left} x2={pad.left + plot} y1={y} y2={y} stroke={ink.hairline} />
            <text
              x={narrow ? 0 : pad.left - 6}
              y={narrow ? y + 13 : y + 4}
              text-anchor={narrow ? "start" : "end"}
              class="tick">{formatCompact(t)}</text
            >
          {/each}

          {#each rules as r (r.day)}
            <!-- On a narrow chart it stops for the names and figures between the rows. -->
            <path
              d={narrow
                ? rows
                    .map(
                      ({ y, h }, i) =>
                        `M${xs(r.at).toFixed(2)},${String(i === 0 ? y - 4 : y)}V${String(y + h)}`,
                    )
                    .join("")
                : `M${xs(r.at).toFixed(2)},${String(top - 4)}V${String(bottom)}`}
              fill="none"
              stroke={ink.secondary}
              stroke-dasharray="2 3"
            />
          {/each}

          {#each rows as { row, y, h }, i (row.country)}
            {@const label = peakLabel(row)}
            {#each paths[i] ?? [] as p (p.key)}
              <path d={p.d} fill={p.colour} />
            {/each}
            {#if i > 0}
              <line x1={pad.left} x2={pad.left + plot} y1={y + h} y2={y + h} stroke={ink.axis} />
            {/if}
            <text
              x={label.x}
              y={i === 0 ? (ys[0]?.(row.peak.issued) ?? 0) + 11 : y - 4}
              text-anchor={label.anchor}
              class="mark-label tabular-nums {i === 0 ? 'font-semibold' : ''}"
              fill={ink.primary}
              stroke={ink.surface}
              stroke-width="3"
              stroke-linejoin="round"
              paint-order="stroke">{label.text}</text
            >
            {#if i === 0}
              <text
                x={label.x}
                y={(ys[0]?.(row.peak.issued) ?? 0) + 25}
                text-anchor={label.anchor}
                class="mark-label tabular-nums"
                fill={ink.secondary}
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round"
                paint-order="stroke"
                >{formatPercentWhole(row.peak.issued / row.total.issued)} of all</text
              >
            {/if}

            {#if narrow}
              <text
                x="0"
                y={y - (i === 0 ? 26 : 19)}
                class="mark-label font-semibold"
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round"
                paint-order="stroke">{row.name}</text
              >
              <text
                x={width}
                y={y - (i === 0 ? 26 : 19)}
                text-anchor="end"
                class="mark-label tabular-nums"
                fill={ink.secondary}
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round"
                paint-order="stroke"
                >{formatCompact(row.total.issued)} in all, {formatPercentWhole(
                  row.due.current / row.due.issued,
                )} current*</text
              >
            {:else}
              {@const mid = i === 0 ? y + h - 5 : y + h / 2 + 4}
              {@const end = pad.left + plot + TOTAL}
              <text x="0" y={mid} class="mark-label font-semibold" fill={ink.primary}
                >{row.name}</text
              >
              <text
                x={end}
                y={mid}
                text-anchor="end"
                class="mark-label tabular-nums"
                fill={ink.primary}>{formatCount(row.total.issued)}</text
              >
              <!-- What became of those that have been due, as shares, which do compare down the page. -->
              {#each STATES as s, k (s.key)}
                {@const from = STATES.slice(0, k).reduce((sum, b) => sum + row.due[b.key], 0)}
                <rect
                  x={end + 18 + (from / row.due.issued) * bar}
                  y={mid - 9}
                  width={(row.due[s.key] / row.due.issued) * bar}
                  height="10"
                  fill={s.colour}
                />
              {/each}
              <text
                x={width}
                y={mid}
                text-anchor="end"
                class="mark-label tabular-nums"
                fill={ink.primary}>{formatPercentWhole(row.due.current / row.due.issued)}</text
              >
            {/if}
          {/each}

          {#if !narrow}
            <!-- Heads of the figures at the right, standing on the world's. -->
            {@const end = pad.left + plot + TOTAL}
            {@const y = top + WORLD - 24}
            <text x={end} {y} text-anchor="end" class="tick">LEIs in all</text>
            {#each ["Current today,", "of those issued", `before ${String(model.year)}`] as line, i (i)}
              <text x={end + 18} y={y - (2 - i) * 14} class="tick">{line}</text>
            {/each}
          {/if}

          {@render yearAxis(top + WORLD)}
          {@render yearAxis(bottom)}

          <!-- The rules' names at the head of the world's row, over their lines. -->
          {#each rules as r (r.day)}
            <text
              x={xs(r.at)}
              text-anchor="middle"
              y={top - 8}
              class="mark-label"
              fill={ink.primary}
              stroke={ink.surface}
              stroke-width="3"
              stroke-linejoin="round"
              paint-order="stroke">{roomy ? r.label : r.short}</text
            >
          {/each}

          {#if roomy}
            {#each notes as n (n.country)}
              {@const x = xs(n.quarter)}
              {#if n.country === "IN"}
                <Annotation
                  x={xs(n.quarter - 1.4)}
                  y={n.y - 7}
                  anchor="end"
                  text={n.text}
                  to={{ x, y: n.y + 3 }}
                />
              {:else}
                <Annotation
                  x={x + step + 12}
                  y={n.y + (n.text.length > 1 ? 4 : 5)}
                  text={n.text}
                  to={{ x: x + step, y: n.y + 3 }}
                />
              {/if}
            {/each}
          {/if}

          {#if picked !== undefined}
            <rect
              x={xs(picked.q.quarter)}
              y={picked.y - 1}
              width={step}
              height={picked.h + 2}
              fill="none"
              stroke={ink.primary}
              stroke-width="1.5"
            />
          {/if}
        </svg>
      {/if}

      <p class="sr-only" role="status">
        {#if picked !== undefined}
          {picked.row.name}, {formatQuarter(picked.q.quarter)}: {picked.tip
            .map((r) => (r.value === undefined ? r.label : `${r.label} ${r.value}`))
            .join(", ")}
        {/if}
      </p>
      {#if picked !== undefined}
        <Tip x={xs(picked.q.quarter + 0.5)} y={picked.middle} gap={step / 2 + 8} {width} {height}>
          <TipRows
            title={picked.row.name}
            sub={formatQuarter(picked.q.quarter)}
            rows={picked.tip}
          />
        </Tip>
      {/if}
    </div>
    {#if narrow}
      <p class="tick mt-1">* Current today, of those issued before {model.year}</p>
    {/if}
  </div>
</div>
