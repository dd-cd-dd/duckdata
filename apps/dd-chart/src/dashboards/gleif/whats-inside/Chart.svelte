<script lang="ts">
  // One bar for each predicate, in two halves with a scale each: on one scale the smaller half would
  // be slivers. Both start in line and are as wide as each other, so a bar of the second half is
  // exactly end / LARGE times as long as one of the first for the same count, which its heading
  // says; a band behind the first half shows how little of it the whole second scale is.
  // Side by side where both can be read, else one over the other. The pointer takes a whole row.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import { formatCompact, formatCount, textWidth } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import { LARGE, type Predicate } from "./load";

  let { predicates }: { predicates: readonly Predicate[] } = $props();

  /** Where the first half's scale ends; the second's ends at LARGE. */
  const end = $derived(Math.ceil(Math.max(...predicates.map((p) => p.total)) / LARGE) * LARGE);

  const ROW = 18;
  const BAR = 12;
  /** Over a half's bars: its heading, what its scale is, the words on the band, and the ticks. */
  const HEAD = 84;
  const GAP = 36;
  /** Room for the count after the longest bar, past the end of the scale. */
  const END = 22;
  /** About the size of the tooltip, to settle where it goes. */
  const TIP = { width: 290, height: 92 } as const;

  let width = $state(0);
  const beside = $derived(width >= 820);
  const half = $derived(beside ? (width - GAP) / 2 : width);
  const gutter = $derived(Math.ceil(Math.max(...predicates.map((p) => textWidth(p.name)))) + 9);
  const plot = $derived(Math.max(0, half - gutter - END));

  const halves = $derived.by(() => {
    const [large, small] = [
      predicates.filter((p) => p.total >= LARGE),
      predicates.filter((p) => p.total < LARGE),
    ];
    const below = HEAD + large.length * ROW + GAP;
    return [
      {
        rows: large,
        first: 0,
        left: 0,
        top: 0,
        x: scaleLinear().domain([0, end]).range([0, plot]),
        ticks: [0, 2e6, 4e6, 6e6, 8e6].filter((t) => t <= end),
        title: "Stated a million times or more",
        scale: `Scale: 0 to ${formatCompact(end)}`,
      },
      {
        rows: small,
        first: large.length,
        left: beside ? half + GAP : 0,
        top: beside ? 0 : below,
        x: scaleLinear().domain([0, LARGE]).range([0, plot]),
        ticks: [0, 250e3, 500e3, 750e3, 1e6],
        title: "Stated fewer than a million times",
        scale: `Scale: 0 to ${formatCompact(LARGE)}, so bars are drawn ${formatCount(end / LARGE)} times longer`,
      },
    ];
  });
  const height = $derived(Math.max(...halves.map((h) => h.top + HEAD + h.rows.length * ROW)) + 4);

  /** What the tooltip says under the name: the predicate as a query writes it, then its counts. */
  const factsOf = (p: Predicate): { label: string; value?: string; colour?: string }[] => [
    // The longest predicates are wider than a tooltip: they may break between words, at no visible mark.
    { label: p.term.replace(/(?<=[a-z])(?=[A-Z])/g, "\u200b") },
    ...(p.entity === 0
      ? []
      : [{ label: "Who is who", value: formatCount(p.entity), colour: COLOUR.entity }]),
    ...(p.owner === 0
      ? []
      : [{ label: "Who owns whom", value: formatCount(p.owner), colour: COLOUR.parent }]),
    ...(p.entity === 0 || p.owner === 0
      ? []
      : [{ label: "Together", value: formatCount(p.total) }]),
  ];

  /** The row under the pointer or chosen by the keyboard, by its place among all the predicates. */
  let active = $state<number>();
  const shown = $derived.by(() => {
    if (active === undefined) return undefined;
    const at = active;
    const on = halves.find((h) => at >= h.first && at < h.first + h.rows.length);
    const row = on?.rows[at - on.first];
    if (on === undefined || row === undefined) return undefined;
    return {
      row,
      facts: factsOf(row),
      x: on.left + gutter + on.x(row.total) + textWidth(formatCompact(row.total)) + 4,
      left: on.left,
      y: on.top + HEAD + (at - on.first) * ROW,
    };
  });

  let box = $state<HTMLElement>();
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const { left, top } = box.getBoundingClientRect();
    const [px, py] = [e.clientX - left, e.clientY - top];
    active = halves
      .filter((h) => px >= h.left - GAP / 2 && px < h.left + half + GAP / 2)
      .flatMap((h) => {
        const row = Math.floor((py - h.top - HEAD) / ROW);
        return row >= 0 && row < h.rows.length ? [h.first + row] : [];
      })[0];
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) active = undefined;
  }
  function onkeydown(e: KeyboardEvent) {
    // The browser's own, such as Alt and Left to go back.
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    const last = predicates.length - 1;
    /** How many are in the first half. */
    const split = halves[0]?.rows.length ?? 0;
    const now = active ?? -1;
    const steps: Partial<Record<string, number>> = {
      ArrowDown: now + 1,
      ArrowUp: now - 1,
      // To the same row of the other half.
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

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<div class="font-chart space-y-3">
  <Key
    label="What the statement is about"
    items={[
      {
        label: "Who is who",
        colour: COLOUR.entity,
        gloss:
          "Level 1: an entity, its LEI record, names, addresses, events and entries in business registers",
      },
      {
        label: "Who owns whom",
        colour: COLOUR.parent,
        gloss:
          "Level 2: a tie to a parent, fund manager, umbrella, master fund or head office, its record and periods, or the reason for naming no parent",
      },
    ]}
  />

  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-4 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="bar chart"
    aria-label="How often each of {predicates.length} predicates is stated, in two halves with a scale each: a million times or more, and fewer. The up and down arrow keys move between predicates, left and right between the halves; the table view has the counts."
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
        {#each halves as h, side (h.title)}
          {@const foot = h.rows.length * ROW}
          <g transform="translate({h.left} {h.top})">
            <text x="0" y="14" class="axis-title">{h.title}</text>
            <text x="0" y="32" class="mark-label" fill={ink.primary}>{h.scale}</text>
            <g transform="translate({gutter} {HEAD})">
              <!-- One ground for one stretch: all of the second half's scale, and that much of the first's. -->
              <rect x="0" y="0" width={h.x(LARGE)} height={foot} fill={ink.track} />
              {#each h.ticks as t (t)}
                <line x1={h.x(t)} x2={h.x(t)} y1="-4" y2={foot} stroke={ink.hairline} />
                <text x={h.x(t)} y="-9" text-anchor="middle" class="tick">{formatCompact(t)}</text>
              {/each}
              {#if side === 0}
                <Annotation
                  x={h.x(LARGE) + 8}
                  y={-28}
                  text="The other half's 0 to 1m"
                  to={{ x: h.x(LARGE) / 2, y: 0 }}
                />
              {/if}
              {#each h.rows as p, i (p.term)}
                {@const y = i * ROW + (ROW - BAR) / 2}
                {@const middle = i * ROW + ROW / 2 + 4}
                <text
                  x="-8"
                  y={middle}
                  text-anchor="end"
                  class="mark-label"
                  fill={ink.primary}
                  font-weight={h.first + i === active ? 700 : 400}>{p.name}</text
                >
                <rect x="0" {y} width={h.x(p.entity)} height={BAR} fill={COLOUR.entity} />
                <rect
                  x={h.x(p.entity)}
                  {y}
                  width={h.x(p.owner)}
                  height={BAR}
                  fill={COLOUR.parent}
                />
                <!-- Knocked out of the gridlines, which on the second half's ground are too faint to matter. -->
                <text
                  x={h.x(p.total) + 4}
                  y={middle}
                  class="mark-label tabular-nums"
                  fill={ink.primary}
                  stroke={side === 0 ? ink.surface : "none"}
                  stroke-width="3"
                  stroke-linejoin="round"
                  paint-order="stroke">{formatCompact(p.total)}</text
                >
                {#if h.first + i === active}
                  <rect
                    x="-0.5"
                    y={y - 0.5}
                    width={h.x(p.total) + 1}
                    height={BAR + 1}
                    fill="none"
                    stroke={ink.primary}
                    stroke-width="1.5"
                  />
                {/if}
              {/each}
              <line x1="0" x2="0" y1="-4" y2={foot} stroke={ink.axis} />
            </g>
          </g>
        {/each}
      </svg>
    {/if}

    <p class="sr-only" role="status">
      {#if shown !== undefined}
        {shown.row.name}: {shown.facts
          .map(({ label, value }) => (value === undefined ? label : `${label} ${value}`))
          .join(", ")}
      {/if}
    </p>
    {#if shown !== undefined}
      <!-- Right of its bar; where that has no room, under the row or over it, clear of a finger. -->
      {@const room = shown.x + 14 + TIP.width <= width}
      {@const under = shown.y + ROW + TIP.height + 8 <= height}
      <Tip
        x={room ? shown.x : shown.left + gutter}
        y={room
          ? shown.y + ROW / 2
          : under
            ? shown.y + ROW + 8 + TIP.height / 2
            : shown.y - 8 - TIP.height / 2}
        gap={room ? 14 : 0}
        {width}
        {height}
      >
        <TipRows title={shown.row.name} rows={shown.facts} />
      </Tip>
    {/if}
  </div>
</div>
