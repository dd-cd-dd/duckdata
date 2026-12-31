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
  import { dismiss } from "../dismiss";
  import {
    formatCompact,
    formatCount,
    formatDay,
    formatPercent,
    formatPercentWhole,
  } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import {
    NOTES,
    RULES,
    formatQuarter,
    quarterYear,
    type Fate,
    type Growth,
    type Row,
  } from "./load";

  let { model }: { model: Growth } = $props();

  /** From the baseline up, each from where it stands on those below. */
  const STATES = [
    {
      key: "current",
      label: "Current",
      colour: COLOUR.entity,
      gloss: "The registration is up to date today",
      from: () => 0,
    },
    {
      key: "lapsed",
      label: "Lapsed",
      colour: COLOUR.context,
      gloss: "Not renewed when due. The entity may well be in business",
      from: (of: Fate) => of.current,
    },
    {
      key: "ended",
      label: "Ended",
      // The context's grey, darker: a lighter one is lost in the figure.
      colour: "color-mix(in srgb, var(--palette-ink) 65%, var(--figure-background))",
      gloss: "The entity closed or merged, or the LEI was a duplicate or issued in error",
      from: (of: Fate) => of.current + of.lapsed,
    },
  ] as const;

  let width = $state(0);
  /** Too narrow for names beside the rows: they go above, with the figures at the right in words. */
  const narrow = $derived(width < 620);
  /** Wide enough for the notes beside the peaks; else the tooltip has them. */
  const roomy = $derived(width >= 1000);

  const WORLD = 140;
  const COUNTRY = 34;
  /** The years under the world's row, and again under the last. */
  const YEARS = 22;
  /** Right of the plot: the width of a total. */
  const TOTAL = 66;
  /** Between two rows: the label of a peak, and on a narrow chart the row's name above that. */
  const gap = $derived(narrow ? 34 : 20);
  /** Over the plot: the names of the rules, and on a narrow chart the world's name and figures above them. */
  const top = $derived(narrow ? 40 : 22);
  /** The width of a row's bar: what became of its LEIs that have been due. */
  const bar = $derived(roomy ? 96 : 44);
  const left = $derived(narrow ? 0 : 102);
  const right = $derived(narrow ? width : Math.max(left, width - TOTAL - 18 - bar - 40));

  const columns = $derived(model.world.quarters.length);
  const xs = $derived(scaleLinear().domain([0, columns]).range([left, right]));
  const step = $derived((right - left) / columns);
  const thick = $derived(step - (step > 7 ? 1.5 : 1));
  const years = $derived(
    model.world.quarters
      .map((q) => q.quarter)
      .filter((q) => q % (narrow ? 16 : 8) === (narrow ? 8 : 0)),
  );

  /** Each row with its top, its baseline, its scale and the note beside its peak. */
  const rows = $derived(
    [model.world, ...model.countries].map((row, i) => {
      const y = i === 0 ? top : top + WORLD + YEARS + gap + (i - 1) * (COUNTRY + gap);
      const base = y + (i === 0 ? WORLD : COUNTRY);
      const ys = scaleLinear().domain([0, row.peak.issued]).range([base, y]);
      return {
        row,
        y,
        base,
        ys: i === 0 ? ys.nice(4) : ys,
        note: NOTES.find((n) => n.country === row.country && n.quarter === row.peak.quarter),
      };
    }),
  );
  const bottom = $derived(rows.at(-1)?.base ?? 0);
  const height = $derived(bottom + YEARS);

  /** A row's columns of one status as one path: an element each would be 2,000, none asked of alone. */
  const path = ({ row, ys }: (typeof rows)[number], { key, from }: (typeof STATES)[number]) =>
    row.quarters
      .filter((q) => q[key] > 0)
      .map((q) => {
        const x = xs(q.quarter) + (step - thick) / 2;
        return `M${x.toFixed(2)},${ys(from(q)).toFixed(2)}h${thick.toFixed(2)}V${ys(from(q) + q[key]).toFixed(2)}h${(-thick).toFixed(2)}Z`;
      })
      .join("");
  const dueShare = ({ due }: Row): string => formatPercentWhole(due.current / due.issued);

  /** The row and the quarter the pointer or the arrow keys are on, by index. */
  let active = $state.raw<{ readonly row: number; readonly col: number }>();
  let held: typeof active;

  const picked = $derived.by(() => {
    const at = rows[active?.row ?? -1];
    const q = at?.row.quarters[active?.col ?? -1];
    if (at === undefined || q === undefined) return undefined;
    // A rule speaks for the quarter it began in and the one before it, when most got ready.
    const says =
      at.note?.quarter === q.quarter
        ? at.note.text.join(" ")
        : RULES.find((r) => [0, 1].includes(Math.floor(r.at) - q.quarter))?.says;
    const tip: { label: string; value?: string; colour?: string }[] = [
      { label: "LEIs issued", value: formatCount(q.issued) },
      ...(q.issued === 0 ? [] : STATES).map((s) => ({
        label: `${s.label} today`,
        value: `${formatCount(q[s.key])} (${formatPercent(q[s.key] / q.issued)})`,
        colour: s.colour,
      })),
      ...(says === undefined ? [] : [{ label: says }]),
    ];
    // The middle of the tooltip: level with the row, beside the column. A narrow chart has no room
    // beside it, so there it stands over the row's name, clear of a finger, or under the world's
    // years. Its height is 38 px and 16 a line, a wrapped line aside.
    const half = 19 + tip.length * 8;
    const middle = !narrow
      ? (at.y + at.base) / 2
      : at.row === model.world
        ? at.base + YEARS + 4 + half
        : at.y - 36 - half;
    const quarter = formatQuarter(q.quarter);
    const sub = q.quarter === columns - 1 ? `${quarter}, to ${formatDay(model.asOf)}` : quarter;
    return { ...at, q, tip, middle, sub };
  });

  const clamp = (n: number, count: number): number => Math.max(0, Math.min(count - 1, n));
  type On<E> = E & { readonly currentTarget: HTMLElement };
  /**
   * The column and the row at the pointer, the gap over a row being its own. A finger keeps what it
   * chose after it lifts, and a drag that began sideways moves the choice with it.
   */
  function point(e: On<PointerEvent>) {
    const bounds = e.currentTarget.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left, e.clientY - bounds.top];
    const row = rows.findIndex((r) => y <= r.base + 2);
    active =
      row < 0 || x < left - 4 || x > right + 4
        ? undefined
        : { row, col: clamp(Math.floor(xs.invert(x)), columns) };
  }
  const STEPS: Partial<Record<string, readonly [number, number]>> = {
    ArrowUp: [-1, 0],
    ArrowDown: [1, 0],
    ArrowLeft: [0, -1],
    ArrowRight: [0, 1],
    PageUp: [0, -4],
    PageDown: [0, 4],
  };
  function onkeydown(e: On<KeyboardEvent>) {
    if (e.key === "Escape") active = undefined;
    const by = STEPS[e.key];
    if (by === undefined) return;
    e.preventDefault();
    // The first key opens the world's peak, the column the title is about.
    active =
      active === undefined
        ? { row: 0, col: model.world.peak.quarter }
        : { row: clamp(active.row + by[0], rows.length), col: clamp(active.col + by[1], columns) };
    // The chart is taller than some windows: the page follows the row, with room for its tooltip.
    const y = e.currentTarget.getBoundingClientRect().top + (rows[active.row]?.base ?? 0);
    const room = Math.min(120, innerHeight / 3);
    scrollBy({ top: Math.min(0, y - room) + Math.max(0, y - innerHeight + room) });
  }
</script>

{#snippet yearAxis(y: number)}
  <line x1={left} x2={right} y1={y} y2={y} stroke={ink.axis} />
  {#each years as q (q)}
    <line x1={xs(q)} x2={xs(q)} y1={y} y2={y + 4} stroke={ink.axis} />
    <text x={xs(q)} y={y + 16} text-anchor="middle" class="halo tick">{quarterYear(q)}</text>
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
      {@attach dismiss(() => (active = undefined))}
      bind:clientWidth={width}
      role="application"
      aria-roledescription="chart"
      aria-label="Columns of the LEIs issued in each quarter, to {formatQuarter(
        columns - 1,
      )}, by their status today: the world, then {model.countries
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
        <svg {width} {height} class="block" fill={ink.primary}>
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

          {#each rows[0]?.ys.ticks(narrow ? 2 : 4).filter((t) => t > 0) ?? [] as t (t)}
            {@const y = rows[0]?.ys(t) ?? 0}
            <line x1={left} x2={right} y1={y} y2={y} stroke={ink.hairline} />
            <text
              x={narrow ? 0 : left - 6}
              y={narrow ? y + 13 : y + 4}
              text-anchor={narrow ? "start" : "end"}
              class="tick">{formatCompact(t)}</text
            >
          {/each}

          {#each RULES as { at } (at)}
            <line
              x1={xs(at)}
              x2={xs(at)}
              y1={top - 4}
              y2={bottom}
              stroke={ink.secondary}
              stroke-dasharray="2 3"
            />
          {/each}

          {#each rows as at, i (at.row.country)}
            {@const { row, y, base, note } = at}
            {@const peak = xs(row.peak.quarter)}
            {#each STATES as state (state.key)}
              <path d={path(at, state)} fill={state.colour} />
            {/each}
            {#if i === 0}
              <!-- The world's own scale leaves no room above: its count goes left of the column's head. -->
              {@const head = at.ys(row.peak.issued)}
              <g text-anchor="end" class="mark-label tabular-nums">
                <text x={peak - 4} y={head + 11} class="halo font-semibold"
                  >{formatCount(row.peak.issued)}</text
                >
                <text x={peak - 4} y={head + 25} class="halo" fill={ink.secondary}
                  >{formatPercentWhole(row.peak.issued / row.total.issued)} of all</text
                >
              </g>
            {:else}
              <!-- Over its column, on the side that keeps clear of a rule. -->
              {@const ruled = RULES.some((r) => Math.floor(r.at) === row.peak.quarter)}
              <line x1={left} x2={right} y1={base} y2={base} stroke={ink.axis} />
              <text
                x={ruled ? peak + 3 : peak + step - 1}
                y={y - 4}
                text-anchor={ruled ? "start" : "end"}
                class="halo mark-label tabular-nums">{formatCompact(row.peak.issued)}</text
              >
            {/if}

            {#if narrow}
              {@const above = y - (i === 0 ? 26 : 19)}
              <text x="0" y={above} class="halo mark-label font-semibold">{row.name}</text>
              <text
                x={width}
                y={above}
                text-anchor="end"
                class="halo mark-label tabular-nums"
                fill={ink.secondary}
                >{formatCompact(row.total.issued)} in all, {dueShare(row)} current*</text
              >
            {:else}
              {@const mid = i === 0 ? base - 5 : (y + base) / 2 + 4}
              <text x="0" y={mid} class="mark-label font-semibold">{row.name}</text>
              <g text-anchor="end" class="mark-label tabular-nums">
                <text x={right + TOTAL} y={mid}>{formatCount(row.total.issued)}</text>
                <text x={width} y={mid}>{dueShare(row)}</text>
              </g>
              <!-- What became of those that have been due, as shares, which do compare down the page. -->
              {#each STATES as { key, colour, from } (key)}
                <rect
                  x={right + TOTAL + 18 + (from(row.due) / row.due.issued) * bar}
                  y={mid - 9}
                  width={(row.due[key] / row.due.issued) * bar}
                  height="10"
                  fill={colour}
                />
              {/each}
            {/if}

            {#if roomy && note !== undefined}
              <!-- India's peak is near the end of the axis, with high columns before it. -->
              {@const before = note.country === "IN"}
              <Annotation
                x={before ? peak - 1.4 * step : peak + step + 12}
                y={before ? y - 7 : y + 4}
                anchor={before ? "end" : "start"}
                text={note.text}
                to={{ x: before ? peak : peak + step, y: y + 3 }}
              />
            {/if}
          {/each}

          {#if !narrow}
            <!-- Heads of the figures at the right, standing on the world's. -->
            {@const y = top + WORLD - 24}
            <text x={right + TOTAL} {y} text-anchor="end" class="tick">LEIs in all</text>
            {#each ["Current today,", "of those issued", `before ${model.undue}`] as line, i (i)}
              <text x={right + TOTAL + 18} y={y - (2 - i) * 14} class="tick">{line}</text>
            {/each}
          {/if}

          {@render yearAxis(top + WORLD)}
          {@render yearAxis(bottom)}

          <!-- The rules' names at the head of the world's row, over their lines. -->
          {#each RULES as { at, label, short } (at)}
            <text x={xs(at)} y={top - 8} text-anchor="middle" class="halo mark-label"
              >{roomy ? label : short}</text
            >
          {/each}

          {#if picked !== undefined}
            <rect
              x={xs(picked.q.quarter)}
              y={picked.y - 1}
              width={step}
              height={picked.base - picked.y + 2}
              fill="none"
              stroke={ink.primary}
              stroke-width="1.5"
            />
          {/if}
        </svg>
      {/if}

      <p class="sr-only" role="status">
        {#if picked !== undefined}
          {picked.row.name}, {picked.sub}: {picked.tip
            .map((r) => `${r.label} ${r.value ?? ""}`)
            .join(", ")}
        {/if}
      </p>
      {#if picked !== undefined}
        <Tip x={xs(picked.q.quarter + 0.5)} y={picked.middle} gap={step / 2 + 8} {width} {height}>
          <TipRows title={picked.row.name} sub={picked.sub} rows={picked.tip} />
        </Tip>
      {/if}
    </div>
    {#if narrow}
      <p class="tick mt-1">* Current today, of those issued before {model.undue}</p>
    {/if}
  </div>
</div>

<style>
  /* A label knocked out of the rules and columns behind it. */
  .halo {
    stroke: var(--surface);
    stroke-width: 3;
    stroke-linejoin: round;
    paint-order: stroke;
  }
</style>
