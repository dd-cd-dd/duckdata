<script lang="ts">
  // One figure of two parts. Above, a bar of every UK entity matched to a client, split by the
  // ultimate parent it names, if any. Below, the entities that name one, a dot each, in rows by the
  // country whose law the parent is under. A row's dots run on one line where the chart is wide
  // enough, so that its length is its count, and some of them are named in words after the last one,
  // with their parent. LayerChart holds the drawing; the marks are plain SVG, as the dots, the words
  // after them and the rows' heights need one layout.
  import { Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import { COLOUR, countryName } from "../data";
  import { formatCount, plural, textWidth } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import { RECENT, UK, formatQuarter, formatQuarterStart, type Clients, type Tied } from "./load";
  import { rowsOf, type CountryRow } from "./rows";

  let { clients }: { clients: Clients } = $props();

  let width = $state(0);
  /** A narrow chart has no room for the countries beside the dots: they stand over them. */
  const narrow = $derived(width < 640);
  /** From one dot to the next, and a dot's radius to its outer edge. */
  const PITCH = 13;
  const R = 4.75;
  const LINE = 15;
  /** Between two names in a row. */
  const SPACE = 14;
  // Down the first part: its title, the bar, and the words under it.
  const BAR = { top: 22, height: 14 } as const;
  const left = $derived(narrow ? 0 : 154);

  interface Part {
    readonly count: number;
    readonly label: string;
    readonly colour: string;
    readonly x0: number;
    readonly x1: number;
    /** Where its label stands, and the line of labels it is on. */
    readonly x: number;
    readonly anchor: "start" | "middle" | "end";
    readonly line: number;
  }
  /**
   * The bar's four parts. Each has its words under its middle where every one of them fits there;
   * else the last three step down to the right, each ending under the end of its part, so that no
   * leader crosses words.
   */
  const parts = $derived.by((): Part[] => {
    const wide = [
      { count: clients.unnamed.length, label: "name no ultimate parent", colour: COLOUR.context },
      { count: clients.lapsed, label: "only in a lapsed record", colour: ink.hairline },
      { count: clients.home.length, label: "in the UK", colour: COLOUR.parent },
      { count: clients.abroad.length, label: "abroad", colour: COLOUR.foreign },
    ].map((part, i, all) => {
      const before = all.slice(0, i).reduce((sum, p) => sum + p.count, 0);
      const words = `${formatCount(part.count)} ${narrow && i === 0 ? "name none" : part.label}`;
      return {
        ...part,
        label: words,
        half: textWidth(words) / 2,
        x0: (before / clients.uk) * width,
        x1: ((before + part.count) / clients.uk) * width,
      };
    });
    const level = wide.slice(2).every((p) => p.half * 2 + 10 <= p.x1 - p.x0);
    return wide.map((p, i) => ({
      ...p,
      ...(i === 0
        ? { x: 0, anchor: "start" as const, line: 0 }
        : level && i > 1
          ? { x: (p.x0 + p.x1) / 2, anchor: "middle" as const, line: 0 }
          : { x: p.x1 - 1, anchor: "end" as const, line: level ? 0 : i - 1 }),
    }));
  });
  /** The baseline of the first line of words under the bar, and of the title of the rows. */
  const WORDS = BAR.top + BAR.height + 17;
  const title = $derived(WORDS + Math.max(...parts.map((p) => p.line)) * LINE + 34);

  const rows = $derived(rowsOf(clients));

  interface Dot {
    readonly t: Tied;
    readonly row: CountryRow;
    readonly cx: number;
    readonly cy: number;
  }
  interface Label {
    readonly t: Tied;
    readonly client: string;
    readonly parent: string;
    readonly x: number;
    readonly y: number;
    readonly width: number;
  }
  interface Placed {
    readonly row: CountryRow;
    /** The middle of its first line of dots, and the baseline of its name. */
    readonly cy: number;
    readonly name: number;
    readonly dots: readonly Dot[];
    readonly labels: readonly Label[];
  }
  /** The rows from the top down, each as high as its dots and the words after them need. */
  const layout = $derived.by((): { rows: Placed[]; height: number; rule: number } => {
    const perLine = Math.max(1, Math.floor((width - left) / PITCH));
    let y = title + 12;
    let rule = 0;
    const placed = rows.map((row): Placed => {
      const name = narrow ? y + 11 : y + PITCH / 2 + 4;
      const cy = (narrow ? y + 18 : y) + PITCH / 2;
      const dots = row.dots.map((t, i) => ({
        t,
        row,
        cx: left + (i % perLine) * PITCH + PITCH / 2,
        cy: cy + Math.floor(i / perLine) * PITCH,
      }));
      const end = dots.at(-1) ?? { cx: left, cy };
      // The words go after the last dot as far as they fit, whole and in their order, then on lines
      // under the dots until two are said, or two such lines are full.
      const labels: Label[] = [];
      let base = end.cy + 4;
      let x = end.cx + PITCH / 2 + 9;
      let foot = end.cy + PITCH / 2;
      let left_over = row.labels.map(({ dot, client }) => ({
        t: dot,
        client,
        parent: `(${dot.parent.name})`,
        width: textWidth(`${client} (${dot.parent.name})`),
      }));
      for (let line = 0; line < 3 && (line === 0 || labels.length < 2); line++) {
        if (line > 0) {
          base = line === 1 ? end.cy + PITCH / 2 + 13 : base + LINE;
          x = left + 1;
        }
        const later: typeof left_over = [];
        for (const word of left_over)
          if (x + word.width <= width) {
            labels.push({ ...word, x, y: base });
            x += word.width + SPACE;
            foot = Math.max(foot, base + 4);
          } else later.push(word);
        left_over = later;
      }
      y = foot + (narrow ? 10 : 8);
      // The United Kingdom apart from the countries abroad.
      if (row.code === UK) {
        rule = y + 2;
        y += narrow ? 8 : 12;
      }
      return { row, cy, name, dots, labels };
    });
    return { rows: placed, height: Math.ceil(y), rule };
  });
  const dots = $derived(layout.rows.flatMap((r) => r.dots));
  const height = $derived(layout.height);

  let box = $state<HTMLElement>();
  let lei = $state<string>();
  const on = $derived(dots.find((d) => d.t.lei === lei));
  /** The dots of the same ultimate parent as the one pointed at. */
  const kin = $derived(
    on === undefined ? [] : dots.filter((d) => d.t.parent.lei === on.t.parent.lei),
  );

  function point(e: PointerEvent) {
    const bounds = box?.getBoundingClientRect();
    if (bounds === undefined) return;
    const [x, y] = [e.clientX - bounds.left, e.clientY - bounds.top];
    const word = layout.rows
      .flatMap((r) => r.labels)
      .find((l) => x >= l.x - 3 && x <= l.x + l.width + 3 && y >= l.y - 12 && y <= l.y + 4);
    const near = dots
      .map((d) => ({ d, far: Math.hypot(d.cx - x, d.cy - y) }))
      .filter((n) => n.far <= PITCH)
      .toSorted((a, b) => a.far - b.far)[0];
    lei = word?.t.lei ?? near?.d.t.lei;
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) lei = undefined;
  }
  /** One tab stop: left and right go from dot to dot, up and down to the nearest dot of the next line. */
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && lei !== undefined) {
      lei = undefined;
      e.preventDefault();
      return;
    }
    if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
    e.preventDefault();
    const at = on === undefined ? -1 : dots.indexOf(on);
    const lines = [...new Set(dots.map((d) => d.cy))];
    const next =
      on === undefined
        ? dots[0]
        : e.key === "ArrowLeft"
          ? dots[at - 1]
          : e.key === "ArrowRight"
            ? dots[at + 1]
            : dots
                .filter(
                  (d) => d.cy === lines[lines.indexOf(on.cy) + (e.key === "ArrowUp" ? -1 : 1)],
                )
                .toSorted((a, b) => Math.abs(a.cx - on.cx) - Math.abs(b.cx - on.cx))[0];
    if (next === undefined) return;
    lei = next.t.lei;
    // On a phone the chart is taller than the window: the page follows the dot, with room for its tooltip.
    const y = (box?.getBoundingClientRect().top ?? 0) + next.cy;
    const room = Math.min(120, innerHeight / 3);
    const by = y < room ? y - room : y > innerHeight - room ? y - (innerHeight - room) : 0;
    if (by !== 0) scrollBy({ top: by, behavior: "instant" });
  }

  const tipRows = (t: Tied): { label: string; value: string; colour?: string }[] => [
    {
      label: "Ultimate parent",
      value: t.parent.name,
      colour: t.parent.country === UK ? COLOUR.parent : COLOUR.foreign,
    },
    { label: "Under the law of", value: countryName(t.parent.country) },
    { label: "Lobbyists that named it", value: formatCount(t.firms) },
    {
      label: "Named",
      value:
        t.first === t.last
          ? formatQuarter(t.first)
          : `${formatQuarter(t.first)} to ${formatQuarter(t.last)}`,
    },
    { label: "Matched by", value: t.clients[0].method },
  ];
  /** The tooltip's words in a sentence, for a screen reader. */
  const says = (t: Tied): string =>
    [t.clients[0].client, ...tipRows(t).map((r) => `${r.label}: ${r.value}`)].join(", ");
  const since = $derived(formatQuarterStart(clients.last - RECENT + 1));
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<div class="font-chart space-y-3">
  <Key
    label="When an entity was last named as a client"
    items={[
      { label: `Named since ${since}`, colour: COLOUR.foreign, mark: "dot" },
      {
        label: "Last named earlier",
        colour: COLOUR.foreign,
        mark: "ring",
        gloss: `Last named as a client before ${since}. The parent is the one reported now, which may not have been the parent then.`,
      },
    ]}
  />
  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="dot chart"
    aria-label="A dot for each of {formatCount(
      dots.length,
    )} UK entities named as clients that name an ultimate parent, in rows by the country whose law the parent is under: {rows
      .map((r) => `${r.name} ${String(r.dots.length)}`)
      .join(', ')}. Arrow keys move between dots; the table view has every entity."
    tabindex="0"
    onpointermove={point}
    onpointerdown={point}
    onpointerleave={(e) => {
      if (e.pointerType === "mouse") lei = undefined;
    }}
    {onkeydown}
    onblur={() => (lei = undefined)}
  >
    {#if width > 0}
      <Chart padding={{ left: 0, right: 0, top: 0, bottom: 0 }}>
        <Svg>
          <text x="0" y="13" class="axis-title"
            >{formatCount(clients.uk)} matched UK entities, by ultimate parent</text
          >
          {#each parts as p, i (p.label)}
            <!-- A gap of the background parts it from the next. -->
            <rect
              x={p.x0}
              y={BAR.top}
              width={Math.max(1, p.x1 - p.x0 - (i < parts.length - 1 ? 1 : 0))}
              height={BAR.height}
              fill={p.colour}
            />
            {#if p.line > 0}
              <line
                x1={p.x1 - 1.5}
                x2={p.x1 - 1.5}
                y1={BAR.top + BAR.height + 2}
                y2={WORDS + p.line * LINE - 11}
                stroke={ink.axis}
              />
            {/if}
            <text
              x={p.x}
              y={WORDS + p.line * LINE}
              text-anchor={p.anchor}
              class="mark-label"
              fill={ink.primary}>{p.label}</text
            >
          {/each}

          <text x="0" y={title} class="axis-title">Ultimate parent under the law of</text>
          <line x1="0" x2={width} y1={layout.rule} y2={layout.rule} stroke={ink.hairline} />
          {#each layout.rows as r (r.row.code)}
            {#if narrow}
              <text x="0" y={r.name} class="mark-label" fill={ink.primary}
                >{r.row.name} <tspan font-weight="600">{r.row.dots.length}</tspan></text
              >
            {:else}
              <text x={left - 40} y={r.name} text-anchor="end" class="mark-label" fill={ink.primary}
                >{r.row.name}</text
              >
              <text
                x={left - 10}
                y={r.name}
                text-anchor="end"
                class="mark-label tabular-nums"
                font-weight="600"
                fill={ink.primary}>{r.row.dots.length}</text
              >
            {/if}
            {#each r.dots as d (d.t.lei)}
              {@const colour = d.t.parent.country === UK ? COLOUR.parent : COLOUR.foreign}
              <circle
                cx={d.cx}
                cy={d.cy}
                r={d.t.recent ? R : R - 0.75}
                fill={d.t.recent ? colour : "none"}
                stroke={colour}
                stroke-width={d.t.recent ? 0 : 1.5}
                opacity={on === undefined || kin.includes(d) ? 1 : 0.4}
              />
            {/each}
            {#each r.labels as l (l.t.lei)}
              <text
                x={l.x}
                y={l.y}
                class="mark-label"
                fill={ink.primary}
                opacity={on === undefined || kin.some((d) => d.t === l.t) ? 1 : 0.4}
                >{l.client} <tspan fill={ink.secondary}>{l.parent}</tspan></text
              >
            {/each}
          {/each}
          {#each kin as d (d.t.lei)}
            <circle
              cx={d.cx}
              cy={d.cy}
              r={R + 1.5}
              fill="none"
              stroke={ink.primary}
              stroke-width={d === on ? 2 : 1}
            />
          {/each}
        </Svg>
      </Chart>
    {/if}

    <p class="sr-only" role="status">
      {#if on !== undefined}{says(on.t)}{/if}
    </p>
    {#if on !== undefined}
      <!-- Under its row in the upper half and over it in the lower, so the row's other dots stay in sight. -->
      <Tip
        x={narrow ? 0 : on.cx - 14}
        y={on.cy + (on.cy < height / 2 ? 84 : narrow ? -98 : -84)}
        gap={0}
        {width}
        {height}
      >
        <TipRows
          title={on.t.clients[0].client}
          sub={`is ${on.t.legalName}${kin.length < 2 ? "" : `, one of ${plural(kin.length, "dot")} with this parent`}`}
          rows={tipRows(on.t)}
        />
      </Tip>
    {/if}
  </div>
</div>
