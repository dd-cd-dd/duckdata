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
  import { dismiss } from "../dismiss";
  import { formatCount, textWidth } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import { RECENT, UK, formatQuarter, type Clients, type Tied } from "./load";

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

  /** The UK entities matched: the bar. */
  const matched = $derived(clients.unnamed.length + clients.lapsed + clients.home + clients.abroad);
  /**
   * The bar's four parts. The words of the first start under it, those of each other end under its
   * end: on one line where they fit, else stepping down to the right, so that no leader crosses words.
   */
  const parts = $derived.by(() => {
    const all = [
      {
        count: clients.unnamed.length,
        label: narrow ? "name none" : "name no ultimate parent",
        colour: COLOUR.context,
      },
      { count: clients.lapsed, label: "only in a lapsed record", colour: ink.hairline },
      { count: clients.home, label: "in the UK", colour: COLOUR.parent },
      { count: clients.abroad, label: "abroad", colour: COLOUR.foreign },
    ];
    const scale = width / matched;
    let end = 0;
    const placed = all.map(({ count, label, colour }) => {
      const x0 = end;
      end += count * scale;
      return { label: `${formatCount(count)} ${label}`, colour, x0, x1: end };
    });
    const level = placed.slice(2).every((p) => textWidth(p.label) + 10 <= p.x1 - p.x0);
    return placed.map((p, i) => ({ ...p, line: level ? 0 : Math.max(0, i - 1) }));
  });
  /** The baseline of the first line of words under the bar, and of the title of the rows. */
  const WORDS = BAR.top + BAR.height + 17;
  const title = $derived(WORDS + Math.max(...parts.map((p) => p.line)) * LINE + 34);

  interface Label {
    readonly t: Tied;
    readonly client: string;
    readonly x: number;
    readonly y: number;
    readonly width: number;
  }
  /** The rows from the top down, each as high as its dots and the words after them need. */
  const layout = $derived.by(() => {
    const perLine = Math.max(1, Math.floor((width - left) / PITCH));
    let y = title + 12;
    let rule = 0;
    const placed = clients.rows.map((row) => {
      const name = narrow ? y + 11 : y + PITCH / 2 + 4;
      const cy = (narrow ? y + 18 : y) + PITCH / 2;
      const dots = row.dots.map((t, i) => ({
        t,
        cx: left + (i % perLine) * PITCH + PITCH / 2,
        cy: cy + Math.floor(i / perLine) * PITCH,
      }));
      const end = dots.at(-1) ?? { cx: left, cy };
      // The words go after the last dot as far as they fit, whole and in their order, then on lines
      // under the dots until two are said, or two such lines are full.
      const labels: Label[] = [];
      let rest = row.labels.map(({ dot, client }) => ({
        t: dot,
        client,
        width: textWidth(`${client} (${dot.parent.name})`),
      }));
      for (let line = 0; line < 3 && (line === 0 || labels.length < 2); line++) {
        let x = line === 0 ? end.cx + PITCH / 2 + 9 : left + 1;
        const base = end.cy + (line === 0 ? 4 : PITCH / 2 + 13 + (line - 1) * LINE);
        rest = rest.filter((word) => {
          if (x + word.width > width) return true;
          labels.push({ ...word, x, y: base });
          x += word.width + SPACE;
          return false;
        });
      }
      const foot = Math.max(end.cy + PITCH / 2, (labels.at(-1)?.y ?? 0) + 4);
      y = foot + (narrow ? 10 : 8);
      // The United Kingdom apart from the countries abroad.
      if (row.code === UK) {
        rule = y + 2;
        y += narrow ? 8 : 12;
      }
      return { row, name, dots, labels };
    });
    return { rows: placed, height: Math.ceil(y), rule };
  });
  const dots = $derived(layout.rows.flatMap((r) => r.dots));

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
    const far = (d: { cx: number; cy: number }): number => Math.hypot(d.cx - x, d.cy - y);
    const near = dots.filter((d) => far(d) <= PITCH).toSorted((a, b) => far(a) - far(b))[0];
    lei = word?.t.lei ?? near?.t.lei;
  }
  /** One tab stop: left and right go from dot to dot, up and down to the nearest dot of the next line. */
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape") lei = undefined;
    if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
    e.preventDefault();
    const step = e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 1;
    const next =
      on === undefined
        ? dots[0]
        : e.key === "ArrowLeft" || e.key === "ArrowRight"
          ? dots[dots.indexOf(on) + step]
          : dots
              .filter((d) => (d.cy - on.cy) * step > 0)
              .toSorted(
                (a, b) => (a.cy - b.cy) * step || Math.abs(a.cx - on.cx) - Math.abs(b.cx - on.cx),
              )[0];
    if (next === undefined) return;
    lei = next.t.lei;
    // On a phone the chart is taller than the window: the page follows the dot, with room for its tooltip.
    const y = (box?.getBoundingClientRect().top ?? 0) + next.cy;
    const room = Math.min(120, innerHeight / 3);
    scrollBy({
      top: Math.min(0, y - room) || Math.max(0, y - innerHeight + room),
      behavior: "instant",
    });
  }

  const tipRows = (t: Tied): { label: string; value: string; colour?: string }[] => [
    {
      label: "Ultimate parent",
      value: kin.length > 1 ? `${t.parent.name} (${String(kin.length)} dots)` : t.parent.name,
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
    { label: "Matched by", value: t.method },
  ];
  /** The tooltip's words in a sentence, for a screen reader. */
  const says = (t: Tied): string =>
    [t.client, ...tipRows(t).map((r) => `${r.label}: ${r.value}`)].join(", ");
  const since = $derived(formatQuarter(clients.last - RECENT + 1));
</script>

<div class="font-chart space-y-3">
  <Key
    label="When an entity was last named as a client"
    items={[
      { label: `Named since ${since}`, colour: ink.primary, mark: "dot" },
      {
        label: "Last named earlier",
        colour: ink.primary,
        mark: "ring",
        gloss: `Last named as a client before ${since}. The parent is the one reported now, which may not have been the parent then.`,
      },
    ]}
  />
  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{layout.height}px"
    bind:this={box}
    {@attach dismiss(() => (lei = undefined))}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="dot chart"
    aria-label="A dot for each of {formatCount(
      dots.length,
    )} UK entities named as clients that name an ultimate parent, in rows by the country whose law the parent is under: {clients.rows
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
            >{formatCount(matched)} matched UK entities, by ultimate parent</text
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
              x={i === 0 ? 0 : p.x1 - 1}
              y={WORDS + p.line * LINE}
              text-anchor={i === 0 ? "start" : "end"}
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
            {@const colour = r.row.code === UK ? COLOUR.parent : COLOUR.foreign}
            {#each r.dots as d (d.t.lei)}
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
                >{l.client} <tspan fill={ink.secondary}>({l.t.parent.name})</tspan></text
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
        y={on.cy + (on.cy < layout.height / 2 ? 84 : narrow ? -98 : -84)}
        gap={0}
        {width}
        height={layout.height}
      >
        <TipRows
          title={on.t.client}
          sub={on.t.legalName.toLowerCase() === on.t.client.toLowerCase()
            ? ""
            : `is ${on.t.legalName}`}
          rows={tipRows(on.t)}
        />
      </Tip>
    {/if}
  </div>
</div>
