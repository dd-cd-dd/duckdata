<script lang="ts">
  // One bar for each predicate, in two parts with a scale each, side by side where both can be read,
  // else one over the other. The pointer takes a whole row.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { COLOUR } from "../data";
  import { dismiss } from "../dismiss";
  import { formatCompact, formatCount, textWidth } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import { PARTS, PREDICATES } from "./load";

  const LEVELS = [
    {
      of: "entity",
      label: "Who is who",
      colour: COLOUR.entity,
      gloss:
        "Level 1: an entity, its LEI record, names, addresses, events and entries in business registers",
    },
    {
      of: "owner",
      label: "Who owns whom",
      colour: COLOUR.parent,
      gloss:
        "Level 2: a tie to a parent, fund manager, umbrella, master fund or head office, its record and periods, or the reason for naming no parent",
    },
  ] as const;

  const ROW = 18;
  const BAR = 12;
  /** Over a part's bars: its heading, what its axis counts, and the ticks. */
  const HEAD = 64;
  const GAP = 36;
  /** Room for the count after the longest bar, past the end of the scale. */
  const END = 22;
  /** About the size of the tooltip, to settle where it goes. */
  const TIP = { width: 290, height: 92 } as const;

  let width = $state(0);
  const beside = $derived(width >= 820);
  const half = $derived(beside ? (width - GAP) / 2 : width);
  const gutter = Math.ceil(Math.max(...PREDICATES.map((p) => textWidth(p.name)))) + 9;
  const [large, small] = PARTS;

  const parts = $derived(
    PARTS.map((part) => ({
      ...part,
      left: beside && part === small ? half + GAP : 0,
      top: beside || part === large ? 0 : HEAD + large.rows.length * ROW + GAP,
      x: scaleLinear()
        .domain([0, part.end])
        .range([0, Math.max(0, half - gutter - END)]),
      axis:
        part === large
          ? "Statements"
          : `Statements, on a scale ${formatCount(large.end / small.end)} times longer`,
    })),
  );
  /** Every row, in the order the arrow keys take them. */
  const rows = $derived(
    parts.flatMap(({ rows: predicates, left, top, x }) =>
      predicates.map((p, i) => ({ ...p, left, x, y: top + HEAD + i * ROW })),
    ),
  );
  const height = $derived(Math.max(...rows.map((r) => r.y)) + ROW + 4);

  /** The row under the pointer or chosen by the keyboard, by its place among all the predicates. */
  let active = $state<number>();
  const shown = $derived.by(() => {
    const row = active === undefined ? undefined : rows[active];
    if (row === undefined) return undefined;
    const levels = LEVELS.filter(({ of }) => row[of] > 0);
    return {
      ...row,
      right: row.left + gutter + row.x(row.total) + textWidth(formatCompact(row.total)) + 4,
      facts: [
        // The longest predicates are wider than a tooltip: they may break between words, at no visible mark.
        { label: row.term.replace(/(?<=[a-z])(?=[A-Z])/g, "\u200b") },
        ...levels.map(({ of, label, colour }) => ({ label, colour, value: formatCount(row[of]) })),
        ...(levels.length > 1 ? [{ label: "Together", value: formatCount(row.total) }] : []),
      ],
    };
  });

  let box = $state<HTMLElement>();
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const { left, top } = box.getBoundingClientRect();
    const [px, py] = [e.clientX - left, e.clientY - top];
    const at = rows.findIndex(
      (r) => Math.abs(px - r.left - half / 2) < (half + GAP) / 2 && py >= r.y && py < r.y + ROW,
    );
    active = at === -1 ? undefined : at;
  }
  function onkeydown(e: KeyboardEvent) {
    // The browser's own, such as Alt and Left to go back.
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    const last = rows.length - 1;
    const split = large.rows.length;
    const now = active ?? -1;
    const steps: Partial<Record<string, number>> = {
      ArrowDown: now + 1,
      ArrowUp: now - 1,
      // To the same row of the other part.
      ArrowRight: now < split ? Math.max(0, now) + split : now,
      ArrowLeft: now >= split ? Math.min(split - 1, now - split) : now,
      Home: 0,
      End: last,
    };
    const to = steps[e.key];
    if (to === undefined) return;
    e.preventDefault();
    active = Math.max(0, Math.min(last, to));
    // The chart is taller than some windows: the page follows the row.
    if (box === undefined || shown === undefined) return;
    const y = box.getBoundingClientRect().top + shown.y + ROW / 2;
    const far = y < 130 ? y - 130 : y > innerHeight - 130 ? y - innerHeight + 130 : 0;
    if (far !== 0) scrollBy({ top: far, behavior: "instant" });
  }
</script>

<div class="font-chart space-y-3">
  <Key label="What the statement is about" items={LEVELS} />

  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-4 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    {@attach dismiss(() => (active = undefined))}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="bar chart"
    aria-label="How often each of {rows.length} predicates is stated, in two parts with a scale each: a million times or more, and fewer. The up and down arrow keys move between predicates, left and right between the parts; the table view has the counts."
    tabindex="0"
    onpointerdown={point}
    onpointermove={point}
    onpointerleave={(e) => {
      if (e.pointerType === "mouse") active = undefined;
    }}
    {onkeydown}
    onblur={() => (active = undefined)}
  >
    {#if width > 0}
      <svg {width} {height} class="block" aria-hidden="true">
        {#each parts as { title, axis, left, top, x, rows: { length } } (title)}
          <g transform="translate({left} {top})">
            <text y="14" class="axis-title">{title}</text>
            <text y="32" class="mark-label" fill={ink.primary}>{axis}</text>
            {#each x.ticks(3) as t (t)}
              <g transform="translate({gutter + x(t)} {HEAD})">
                <line y1="-4" y2={length * ROW} stroke={t === 0 ? ink.axis : ink.hairline} />
                <text y="-9" text-anchor="middle" class="tick">{formatCompact(t)}</text>
              </g>
            {/each}
          </g>
        {/each}
        {#each rows as { term, name, left, x, y, entity, owner, total }, i (term)}
          <g transform="translate({left + gutter} {y + (ROW - BAR) / 2})">
            <text
              x="-8"
              y="10"
              text-anchor="end"
              class="mark-label"
              fill={ink.primary}
              font-weight={i === active ? 700 : 400}>{name}</text
            >
            <rect width={x(entity)} height={BAR} fill={COLOUR.entity} />
            <rect x={x(entity)} width={x(owner)} height={BAR} fill={COLOUR.parent} />
            <!-- Knocked out of the gridlines. -->
            <text
              x={x(total) + 4}
              y="10"
              class="mark-label tabular-nums"
              fill={ink.primary}
              stroke={ink.surface}
              stroke-width="3"
              stroke-linejoin="round"
              paint-order="stroke">{formatCompact(total)}</text
            >
            {#if i === active}
              <rect
                x="-0.5"
                y="-0.5"
                width={x(total) + 1}
                height={BAR + 1}
                fill="none"
                stroke={ink.primary}
                stroke-width="1.5"
              />
            {/if}
          </g>
        {/each}
      </svg>
    {/if}

    <p class="sr-only" role="status">
      {#if shown !== undefined}
        {shown.name}: {shown.facts
          .map((fact) => ("value" in fact ? `${fact.label} ${fact.value}` : fact.label))
          .join(", ")}
      {/if}
    </p>
    {#if shown !== undefined}
      <!-- Right of its bar; where that has no room, under the row or over it, clear of a finger. -->
      {@const room = shown.right + 14 + TIP.width <= width}
      {@const under = shown.y + ROW + TIP.height + 8 <= height}
      <Tip
        x={room ? shown.right : shown.left + gutter}
        y={room
          ? shown.y + ROW / 2
          : under
            ? shown.y + ROW + 8 + TIP.height / 2
            : shown.y - 8 - TIP.height / 2}
        gap={room ? 14 : 0}
        {width}
        {height}
      >
        <TipRows title={shown.name} rows={shown.facts} />
      </Tip>
    {/if}
  </div>
</div>
