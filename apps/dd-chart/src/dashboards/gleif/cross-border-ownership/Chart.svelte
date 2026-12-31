<script lang="ts">
  // Whose groups own entities where: a row for each ultimate parent's country, those with most abroad
  // first, and a column for each entity's, in blocks by whose groups lead there, so each block has one
  // frame. Bars of each country's totals end its row and its column. LayerChart lays the chart out; the
  // cells are rects on whole pixels, on a white field, as the sequential ramp is made for a light
  // ground and a dark figure would turn it about.
  import { scaleBand } from "d3-scale";
  import { Chart, Svg } from "layerchart";
  import { ink, labelInk, palette } from "../../../palette";
  import { COLOUR, countryName } from "../data";
  import { formatCount, formatPercent, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import type { Ownership } from "./load";
  import { adjective, groupsOf, phoneCode, phoneName, place } from "./words";

  let { ownership, view }: { ownership: Ownership; view: "entities" | "share" } = $props();

  /** The bins of each view: where each begins, and what the key calls it. */
  const BINS = {
    entities: {
      label: "Entities",
      steps: [
        { from: 1, label: "1–9", fill: palette.sequential.discrete(1) },
        { from: 10, label: "10–29", fill: palette.sequential.discrete(2) },
        { from: 30, label: "30–99", fill: palette.sequential.discrete(3) },
        { from: 100, label: "100–299", fill: palette.sequential.discrete(4) },
        { from: 300, label: "300 or more", fill: palette.sequential.discrete(5) },
      ],
    },
    share: {
      label: "Share, %",
      steps: [
        { from: 0, label: "under 2", fill: palette.sequential.discrete(1) },
        { from: 0.02, label: "2–5", fill: palette.sequential.discrete(2) },
        { from: 0.05, label: "5–10", fill: palette.sequential.discrete(3) },
        { from: 0.1, label: "10–20", fill: palette.sequential.discrete(4) },
        { from: 0.2, label: "20 or more", fill: palette.sequential.discrete(5) },
      ],
    },
  } as const;

  const countries = $derived(ownership.countries);
  const n = $derived(countries.length);
  /** The same countries as columns, in the order of the blocks. */
  const columns = $derived(ownership.leads.flatMap((lead) => lead.hosts));

  let width = $state(0);
  /** Country names over the columns and bars beside the rows, or, on a phone, codes and no such bars. */
  const wide = $derived(width >= 640);
  const nameOf = $derived(wide ? countryName : phoneName);
  const longest = $derived(Math.max(0, ...countries.map((c) => textWidth(nameOf(c.code)))));
  /** The longest bar, which both sets of totals are drawn to. */
  const bar = $derived(width >= 1000 ? 84 : wide ? 56 : 48);
  const most = $derived(Math.max(1, ...countries.flatMap((c) => [c.owned, c.hosted])));
  const size = (entities: number): number => (entities / most) * bar;

  /** Where the names over the columns begin: under the axis title. */
  const TITLE = 20;
  const GAP = 14;
  /** Between the cells and the bars under them: a line under each block, and who leads in it. */
  const FOOT = 30;
  /** The names at the left; at the right the bars, their values and, on a phone, nothing. */
  const left = $derived(Math.ceil(longest) + 8);
  const right = $derived(wide ? GAP + bar + 44 : 0);
  const plot = $derived(Math.max(0, width - left - right));
  const gutter = $derived(wide ? 6 : 3);
  /** A column's width, with the gap after it. */
  const unit = $derived((plot - gutter * (ownership.leads.length - 1)) / n);
  /** Room for "1,295" in a cell, and for a total under its bar; else the totals stand upright. */
  const printed = $derived(unit >= 34);
  const pad = $derived({
    left,
    right,
    // Names at a slant, or on a phone codes in two staggered lines.
    top: TITLE + (wide ? Math.ceil(longest * Math.SQRT1_2) + 14 : 36),
    // The bars of foreign-owned entities, their values and their title.
    bottom:
      FOOT + size(Math.max(...countries.map((c) => c.hosted))) + (wide && !printed ? 36 : 18) + 22,
  });
  const row = $derived(width >= 1000 ? 24 : wide ? 22 : 17);
  const gap = $derived(wide ? 2 : 1);
  const tall = $derived(n * row);
  const height = $derived(pad.top + tall + pad.bottom);
  /** Where each column begins and how wide its cells are. */
  const xs = $derived(
    ownership.leads.flatMap((lead, b) =>
      lead.hosts.map((host) => {
        const at = columns.indexOf(host) * unit + b * gutter;
        const x = Math.round(at);
        return { x, w: Math.max(0, Math.round(at + unit) - x - gap) };
      }),
    ),
  );
  const xAt = (i: number): number => xs[i]?.x ?? 0;
  const across = (i: number): number => xs[i]?.w ?? 0;
  /** The blocks: their ends, the row of the owner that leads, and as many words on it as fit. */
  const blocks = $derived(
    ownership.leads.map(({ owner, hosts }, b) => {
      const from = columns.findIndex((c) => c === hosts[0]);
      const to = from + hosts.length - 1;
      const [x, end] = [xAt(from), xAt(to) + across(to)];
      const count = String(hosts.length);
      // The last block's words may run on under the row bars.
      const room = end - x + (b === ownership.leads.length - 1 ? right : 0);
      return {
        owner,
        x,
        width: end - x,
        // An owner from outside the rows has no row, and its block no frame.
        r: countries.findIndex((c) => c.code === owner),
        words: (b === 0
          ? [`${groupsOf(owner)} lead in ${count}`]
          : [`${adjective(owner)}, ${count}`, `${phoneCode(owner)}, ${count}`]
        ).find((words) => textWidth(words) <= room),
      };
    }),
  );

  const cells = $derived(
    countries.flatMap((owner, r) =>
      columns.map((host, c) => {
        const pair = ownership.pair(owner.code, host.code);
        const share = pair.entities / Math.max(1, host.hosted);
        // A share is put in its bin as it is printed, to a tenth of a percent: 9.96 is 10.0.
        const tenths = Math.round(share * 1000);
        const value = view === "entities" ? pair.entities : tenths / 1000;
        return {
          r,
          c,
          same: owner.code === host.code,
          fill:
            pair.entities === 0
              ? undefined
              : BINS[view].steps.findLast((step) => value >= step.from)?.fill,
          // The key has the percent sign.
          text:
            view === "entities"
              ? formatCount(pair.entities)
              : tenths === 0
                ? "<0.1"
                : (tenths / 10).toFixed(1),
        };
      }),
    ),
  );

  /** A TipRow, spelled out as the line for a screen reader reads its parts. */
  interface Row {
    readonly label: string;
    readonly value?: string;
    readonly colour?: string;
  }
  /** What is pointed at: a cell, a whole row (no column) or a whole column (no row). */
  let active = $state.raw<{ readonly r: number; readonly c: number }>();
  const owner = $derived(countries[active?.r ?? -1]);
  const host = $derived(columns[active?.c ?? -1]);
  const tip = $derived.by((): { title: string; rows: readonly Row[] } | undefined => {
    if (owner !== undefined && host !== undefined) {
      const pair = ownership.pair(owner.code, host.code);
      const back = ownership.pair(host.code, owner.code);
      const same = owner.code === host.code;
      return {
        title: `${groupsOf(owner.code)} in ${place(host.code)}`,
        rows: [
          ...(pair.entities === 0
            ? [{ label: "The register has no such tie" }]
            : [
                { label: "Entities", value: formatCount(pair.entities) },
                { label: "Groups", value: formatCount(pair.groups) },
                { label: "Entities of the largest group", value: formatCount(pair.largest) },
              ]),
          ...(same
            ? [{ label: "Parent and entity in one country: no tie across a border" }]
            : [
                ...(pair.entities === 0
                  ? []
                  : [
                      {
                        label: "Share of foreign-owned there",
                        value: formatPercent(pair.entities / host.hosted),
                      },
                    ]),
                {
                  label: `${groupsOf(host.code)} in ${place(owner.code)}`,
                  value: formatCount(back.entities),
                },
              ]),
        ],
      };
    }
    const top = owner?.hosts[0];
    if (owner !== undefined)
      return {
        title: `${groupsOf(owner.code)} abroad`,
        rows: [
          { label: "Entities", value: formatCount(owner.owned), colour: COLOUR.foreign },
          { label: "Countries they are in", value: formatCount(owner.ownedIn) },
          ...(top === undefined
            ? []
            : [{ label: `Most: in ${place(top.host)}`, value: formatCount(top.entities) }]),
        ],
      };
    const lead = host?.owners[0];
    if (host !== undefined)
      return {
        title: `Foreign-owned in ${place(host.code)}`,
        rows: [
          { label: "Entities", value: formatCount(host.hosted), colour: COLOUR.foreign },
          { label: "Countries of their parents", value: formatCount(host.ownersFrom) },
          ...(lead === undefined
            ? []
            : [{ label: `Most: ${groupsOf(lead.owner)}`, value: formatCount(lead.entities) }]),
        ],
      };
    return undefined;
  });

  /** The tooltip for a screen reader, in one line. */
  const said = $derived(
    tip === undefined
      ? ""
      : `${tip.title}: ${tip.rows.map((r) => `${r.label} ${r.value ?? ""}`.trim()).join(", ")}`,
  );

  let box = $state<HTMLElement>();
  /** What was chosen before a touch began, to give back if the touch turns out to be a scroll. */
  let held: typeof active;

  /**
   * The cell at the pointer; its country's row, on the name or the bar beside it; its column, on the
   * name over it or the bar under it. A finger keeps what it chose after it lifts, and slides from cell
   * to cell, as a phone's cells are smaller than a fingertip.
   */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left - pad.left, e.clientY - bounds.top - pad.top];
    const c = x < plot ? xs.findLastIndex((column) => column.x <= x) : -1;
    const r = y >= 0 && y < tall ? Math.floor(y / row) : -1;
    active = (c < 0 && r < 0) || y < TITLE - pad.top ? undefined : { r, c };
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) active = undefined;
  }
  function onkeydown(e: KeyboardEvent) {
    const steps: Partial<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    const step = steps[e.key];
    if (step === undefined || box === undefined) return;
    e.preventDefault();
    // -1 is the names: a whole column above the first row, a whole row left of the first column.
    const next = {
      r: Math.max(-1, Math.min(n - 1, (active?.r ?? 0) + (active ? step[0] : 0))),
      c: Math.max(-1, Math.min(n - 1, (active?.c ?? 0) + (active ? step[1] : 0))),
    };
    if (next.r < 0 && next.c < 0) return;
    active = next;
    // The chart is taller than some windows: the page follows the row, with room for its tooltip.
    const y = box.getBoundingClientRect().top + pad.top + next.r * row;
    const room = Math.min(150, innerHeight / 3);
    const by = y < room ? y - room : y > innerHeight - room ? y - (innerHeight - room) : 0;
    if (by !== 0) scrollBy({ top: by, behavior: "instant" });
  }
  /** The middle of what is pointed at; on a phone well above or below it, clear of the finger. */
  const spot = $derived.by(() => {
    const { r, c } = active ?? { r: -1, c: -1 };
    const y = pad.top + (r < 0 ? 40 : (r + 0.5) * row);
    return {
      x: c < 0 ? pad.left : pad.left + xAt(c) + across(c) / 2,
      y: wide || r < 0 ? y : y + (r >= n / 2 ? -96 : 96),
    };
  });
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<div class="font-chart space-y-3">
  <ul class="flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="What the cells show">
    <li class="font-semibold">{BINS[view].label}</li>
    {#each BINS[view].steps as step (step.label)}
      <li class="inline-flex items-center gap-1.5">
        <span class="inline-block size-3 rounded-[2px]" style:background-color={step.fill}></span>
        {step.label}
      </li>
    {/each}
    <li class="inline-flex items-center gap-1.5">
      <span class="on-white inline-block size-3 rounded-[2px]"></span>
      none
    </li>
    <li class="inline-flex items-center gap-1.5">
      <span class="on-white inline-block size-3 rounded-[2px]"
        ><span class="block size-full rounded-[2px] bg-track"></span></span
      >
      same country
    </li>
    <li class="inline-flex items-center gap-1.5">
      <span class="on-white inline-block size-3 rounded-[2px] border-2 border-ink"></span>
      the country's most common foreign owner
    </li>
  </ul>

  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="heatmap"
    aria-label="Entities by their ultimate parent's country, in {n} rows, and their own country, in {n} columns grouped by whose groups lead there. Arrow keys move between cells; the table view has every country's totals."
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
      <Chart
        data={[...countries]}
        x="code"
        xScale={scaleBand()}
        xDomain={columns.map((c) => c.code)}
        padding={pad}
      >
        <Svg>
          <!-- The axis titles: over the columns, and in the corner over the rows' names. -->
          {#if wide}
            <text x={plot / 2} y={12 - pad.top} text-anchor="middle" class="axis-title"
              >Entity's country<tspan font-weight="400" fill={ink.secondary}
                >, grouped by its most common foreign owner</tspan
              ></text
            >
            {#each ["Ultimate", "parent's", "country"] as line, i (line)}
              <text x="-8" y={-8 - (2 - i) * 16} text-anchor="end" class="axis-title">{line}</text>
            {/each}
          {:else}
            <text x={-pad.left} y={12 - pad.top} class="axis-title">Parent's country</text>
            <text x={plot} y={12 - pad.top} text-anchor="end" class="axis-title"
              >Entity's country</text
            >
          {/if}

          {#each countries as c, i (c.code)}
            {@const y = i * row + (row - gap) / 2}
            {@const inRow = active?.r === i}
            <text
              x="-8"
              {y}
              dy="0.36em"
              text-anchor="end"
              class="tick"
              style:font-weight={inRow ? 700 : undefined}
              style:fill={inRow ? ink.primary : undefined}>{nameOf(c.code)}</text
            >
            <!-- The totals, over every country in the world. -->
            {#if wide}
              <rect
                x={plot + GAP}
                y={i * row + 2}
                width={size(c.owned)}
                height={row - gap - 4}
                fill={COLOUR.foreign}
              />
              <text
                x={plot + GAP + size(c.owned) + 4}
                {y}
                dy="0.36em"
                class="mark-label tabular-nums"
                fill={ink.primary}>{formatCount(c.owned)}</text
              >
            {/if}
          {/each}
          {#each columns as c, i (c.code)}
            {@const x = xAt(i) + across(i) / 2}
            {@const inColumn = active?.c === i}
            <text
              transform={wide
                ? `translate(${String(x + 2)},-7) rotate(-45)`
                : `translate(${String(x)},${String(i % 2 === 0 ? -20 : -6)})`}
              text-anchor={wide ? undefined : "middle"}
              class="tick"
              style:font-weight={inColumn ? 700 : undefined}
              style:fill={inColumn ? ink.primary : undefined}
              >{wide ? nameOf(c.code) : phoneCode(c.code)}</text
            >
            <rect
              x={xAt(i) + (wide ? 2 : 0)}
              y={tall + FOOT}
              width={across(i) - (wide ? 4 : 0)}
              height={size(c.hosted)}
              fill={COLOUR.foreign}
            />
            {#if printed}
              <text
                {x}
                y={tall + FOOT + size(c.hosted) + 13}
                text-anchor="middle"
                class="mark-label tabular-nums"
                fill={ink.primary}>{formatCount(c.hosted)}</text
              >
            {:else if wide}
              <text
                transform="translate({x},{tall + FOOT + size(c.hosted) + 4}) rotate(-90)"
                dy="0.36em"
                text-anchor="end"
                class="mark-label tabular-nums"
                fill={ink.primary}>{formatCount(c.hosted)}</text
              >
            {:else if c.hosted === Math.max(...countries.map((d) => d.hosted))}
              <text
                {x}
                y={tall + FOOT + size(c.hosted) + 13}
                text-anchor="middle"
                class="mark-label tabular-nums"
                fill={ink.primary}>{formatCount(c.hosted)}</text
              >
            {/if}
          {/each}
          {#if wide}
            {#each ["Owned abroad,", "all countries"] as line, i (line)}
              <text x={plot + GAP + (printed ? 12 : 8)} y={-24 + i * 16} class="axis-title"
                >{line}</text
              >
            {/each}
          {/if}
          <text x={plot / 2} y={tall + pad.bottom - 4} text-anchor="middle" class="axis-title"
            >{wide
              ? "Foreign-owned, by parents in all countries"
              : "Foreign-owned, all parents"}</text
          >

          <!-- Who leads in each block, under it. -->
          {#each blocks as b (b.owner)}
            <path d="M{b.x},{tall + 5}h{b.width}" stroke={ink.primary} />
            {#if b.words !== undefined}
              <text x={b.x} y={tall + 19} class="mark-label" fill={ink.primary}>{b.words}</text>
            {/if}
          {/each}

          <g class="on-white">
            {#each blocks as b (b.owner)}
              <rect
                x={b.x - gap}
                y={-gap}
                width={b.width + 2 * gap}
                height={tall + gap}
                fill={ink.surface}
              />
            {/each}
            {#each cells as cell (`${String(cell.r)}-${String(cell.c)}`)}
              {#if cell.same || cell.fill !== undefined}
                <rect
                  x={xAt(cell.c)}
                  y={cell.r * row}
                  width={across(cell.c)}
                  height={row - gap}
                  fill={cell.same ? ink.track : cell.fill}
                />
              {/if}
              {#if printed && !cell.same && cell.fill !== undefined}
                <text
                  x={xAt(cell.c) + across(cell.c) / 2}
                  y={cell.r * row + (row - gap) / 2}
                  dy="0.36em"
                  text-anchor="middle"
                  class="mark-label tabular-nums"
                  fill={labelInk(cell.fill)}>{cell.text}</text
                >
              {/if}
            {/each}
            <!-- Round the cells, in the gap, so the frame is on white whatever the fill. -->
            {#each blocks.filter((b) => b.r >= 0) as b (b.owner)}
              <rect
                x={b.x - 1}
                y={b.r * row - 1}
                width={b.width + 2}
                height={row - gap + 2}
                fill="none"
                stroke={ink.primary}
                stroke-width="2"
              />
            {/each}
            {#if active !== undefined}
              <!-- The whole row and column, so the names are found at their ends. -->
              {#if active.r >= 0}
                <rect
                  x={-gap / 2}
                  y={active.r * row - gap / 2}
                  width={plot}
                  height={row}
                  fill="none"
                  stroke={ink.primary}
                />
              {/if}
              {#if active.c >= 0}
                <rect
                  x={xAt(active.c) - gap / 2}
                  y={-gap / 2}
                  width={across(active.c) + gap}
                  height={tall}
                  fill="none"
                  stroke={ink.primary}
                />
              {/if}
            {/if}
          </g>
        </Svg>
      </Chart>
    {/if}

    <p class="sr-only" role="status">{said}</p>
    {#if tip !== undefined}
      <Tip x={spot.x} y={spot.y} gap={unit / 2 + 10} {width} {height}>
        <TipRows title={tip.title} rows={tip.rows} />
      </Tip>
    {/if}
  </div>
</div>
