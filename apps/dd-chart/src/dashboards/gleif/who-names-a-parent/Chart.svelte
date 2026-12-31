<script lang="ts">
  // What current LEIs say of a parent: all of them, by kind, then by country. The countries make one
  // block, each as tall as its share of the LEIs, so that there area is LEIs; the kinds are bars of
  // one height, as companies are seven in eight of them all. LayerChart lays it out and draws the axis;
  // the marks are rects. The pointer is read from the chart's own box, and takes a whole row: the
  // segments that matter are often a few px wide.
  import { scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg } from "layerchart";
  import { ink, labelInk } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import {
    formatCompact,
    formatCount,
    formatPercent,
    formatPercentWhole,
    textWidth,
  } from "../format";
  import Key, { type KeyItem } from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import {
    REASONS,
    REASON_NAMES,
    SAYS,
    mostCommon,
    type Group,
    type Reason,
    type Register,
    type Says,
  } from "./load";

  let { register }: { register: Register } = $props();

  const KEY = {
    named: {
      label: "Names a parent",
      colour: COLOUR.parent,
      gloss: "Names a direct or an ultimate parent, one whose accounts take it in",
    },
    unnamed: {
      label: "Has one, not named",
      colour: COLOUR.parent,
      mark: "empty",
      gloss:
        "Names none, for a reason that means one exists: the parent does not consent to an LEI, or something stands in the way of naming it",
    },
    tie: {
      label: "Fund or branch tie only",
      colour: COLOUR.fund,
      gloss:
        "Names no parent in the accounting sense, but a fund's manager, umbrella or master fund, or a branch's head office",
    },
    none: {
      label: "Says it has none",
      colour: ink.track,
      gloss:
        "People control it, its owners need not consolidate it, or no known person controls it",
    },
  } as const satisfies Record<Says, KeyItem>;
  const INKS = {
    named: labelInk(COLOUR.parent),
    unnamed: ink.primary,
    tie: labelInk(COLOUR.fund),
    none: ink.primary,
  } as const satisfies Record<Says, string>;

  /** Why there is none, on the bar of all: in full, and where that has no room, in brief. */
  const WHY = [
    {
      people: "controlled by people",
      exempt: "owners need not consolidate",
      unknown: "no known controller",
    },
    { people: "people", exempt: "need not consolidate", unknown: "not known" },
  ] as const satisfies readonly Record<Reason, string>[];

  /** The bars of all LEIs and of each kind; then room for a line of text and its leader. */
  const BAR = 24;
  const KIND = 20;
  const BETWEEN = 34;
  /** The block: tall enough that the smallest country drawn has a row of a label's height. */
  const BLOCK = 604;
  const GAP = 2;
  /** Over the bar of all, where its reasons are told apart: a line of text and its bracket. */
  const OVER = 26;
  /** About the size of the tooltip, to settle where it goes. */
  const TIP = { width: 290, height: 134 } as const;

  let width = $state(0);
  /** The bars of one height, which say how many LEIs they hold where there is room. */
  const named = $derived(
    [register.all, ...register.kinds.filter((g) => g.id !== "")].map((group) => {
      const { id, label, counts } = group;
      if (id === "all")
        return {
          group,
          label: width < 700 ? label : `All ${(counts.total / 1e6).toFixed(2)}m current LEIs`,
        };
      if (width < 700) return { group, label: id === "GENERAL" ? "Companies etc." : label };
      return { group, label: width < 1000 ? label : `${label}, ${formatCompact(counts.total)}` };
    }),
  );
  const gutter = $derived(
    Math.ceil(Math.max(...[...named, ...register.drawn].map((g) => textWidth(g.label)))) + 9,
  );
  const plot = $derived(Math.max(0, width - gutter - 14));
  const x = $derived(scaleLinear().domain([0, 1]).range([0, plot]));
  const reasons = $derived.by(() => {
    const { counts } = register.all;
    return WHY.map((words) =>
      REASON_NAMES.map((reason) => ({
        reason,
        share: counts[reason] / counts.total,
        text: `${formatPercent(counts[reason] / counts.total)} ${words[reason]}`,
      })),
    ).find((all) => all.every(({ share, text }) => x(share) >= textWidth(text) + 4));
  });
  const pad = $derived({
    left: gutter,
    right: 14,
    top: 4 + (reasons === undefined ? 0 : OVER),
    bottom: 42,
  });

  /** The rows in px of the plot, the bar of all first, each with its segments and their labels. */
  const rows = $derived.by(() => {
    let y = 0;
    const place = (group: Group, label: string, h: number, after: number) => {
      const at = { group, label, y, h };
      y += h + after;
      return at;
    };
    const bars = named.map(({ group, label }, i) =>
      i === 0
        ? place(group, label, BAR, 8)
        : place(group, label, KIND, i === named.length - 1 ? BETWEEN : GAP),
    );
    const room = BLOCK - GAP * (register.drawn.length - 1);
    const block = register.drawn.map((g) =>
      place(g, g.label, (g.counts.total / register.all.counts.total) * room, GAP),
    );
    return [...bars, ...block].map((row) => {
      const { id, counts } = row.group;
      const whole = id === "all";
      let before = 0;
      const segments = SAYS.flatMap((says) => {
        const share = counts[says] / counts.total;
        const [from, to] = [x(before) + (before > 0 ? 1 : 0), x(before + share)];
        before += share;
        if (share === 0) return [];
        // The bar of all has a decimal, as its first two parts are told apart by one.
        const figure = whole ? formatPercent(share) : formatPercentWhole(share);
        const w = Math.max(0.5, to - from);
        const text = [
          // The funds' bar says what the green is.
          ...(id === "FUND" && says === "tie"
            ? [`${figure} name only a manager, an umbrella or a master fund`]
            : []),
          figure,
        ].find((t) => row.h >= 11 && w >= textWidth(t) + (whole ? 0 : 6));
        return [
          {
            says,
            x: from,
            w,
            text: whole && says === "none" && reasons !== undefined ? "" : (text ?? ""),
          },
        ];
      });
      return { ...row, segments };
    });
  });
  const foot = $derived(Math.max(...rows.map((r) => r.y + r.h)));
  const height = $derived(pad.top + foot + pad.bottom + 6);

  /**
   * The words on the block. Over its top row, where that leaves far more parents unnamed than it
   * names; and in Luxembourg's row, whose green is funds. Each is left out where it has no room.
   */
  const notes = $derived.by(() => {
    const top = rows[named.length];
    const blank = top?.segments.find((s) => s.says === "unnamed");
    const ratio = top === undefined ? 0 : top.group.counts.unnamed / top.group.counts.named;
    const over =
      top === undefined || blank === undefined || ratio < 1.5
        ? undefined
        : [
            `${ratio.toFixed(1)} times as many leave a parent unnamed as name one`,
            `${ratio.toFixed(1)} times as many unnamed as named`,
            `${ratio.toFixed(1)} times the number named`,
          ]
            .filter((text) => blank.x + textWidth(text) <= plot)
            .map((text) => ({ text, x: blank.x, y: top.y, to: blank.x + 12 }))[0];
    const lux = rows.find((r) => r.group.id === "LU");
    const green = lux?.segments.find((s) => s.says === "tie");
    const text = "Nearly all funds";
    const beside =
      lux === undefined ||
      green === undefined ||
      register.luxembourgFunds < 0.95 * lux.group.counts.tie ||
      green.x + green.w + 28 + textWidth(text) > plot - 40
        ? undefined
        : { text, x: green.x + green.w, y: lux.y + lux.h / 2 };
    return { over, beside };
  });

  /** The row under the pointer or chosen by the keyboard: 0 is the bar of all. */
  let active = $state<number>();
  const shown = $derived(rows[active ?? -1]);
  /** What the row holds, and how many: the bar of all is its own unit. */
  const heading = $derived.by((): { title: string; sub?: string } => {
    if (shown === undefined) return { title: "" };
    const { id, label, counts } = shown.group;
    return id === "all"
      ? { title: `All ${formatCount(counts.total)} current LEIs` }
      : { title: label, sub: `${formatCount(counts.total)} current LEIs` };
  });
  const tip = $derived.by((): readonly TipRow[] => {
    if (shown === undefined) return [];
    const { counts } = shown.group;
    const common = mostCommon(counts);
    return [
      ...SAYS.map((says) => ({
        label: KEY[says].label,
        value: `${formatCount(counts[says])} (${formatPercent(counts[says] / counts.total)})`,
      })),
      ...(common.n === 0
        ? []
        : [
            {
              label: `Of which ${REASONS[common.reason].toLowerCase()}`,
              value: `${formatCount(common.n)} (${formatPercent(common.n / counts.total)})`,
            },
          ]),
    ];
  });

  let box = $state<HTMLElement>();
  /** The row at the pointer. */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const y = e.clientY - box.getBoundingClientRect().top - pad.top;
    const at = rows.findIndex((r) => y >= r.y - 1 && y < r.y + r.h + 1);
    active = at < 0 ? undefined : at;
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
    const step = { ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (step === undefined) return;
    e.preventDefault();
    active = active === undefined ? 0 : Math.max(0, Math.min(rows.length - 1, active + step));
    // The block is taller than some windows: the page follows the row.
    const row = rows[active];
    if (box === undefined || row === undefined) return;
    const y = box.getBoundingClientRect().top + pad.top + row.y + row.h / 2;
    const far = y < 110 ? y - 110 : y > innerHeight - 110 ? y - innerHeight + 110 : 0;
    if (far !== 0) scrollBy({ top: far, behavior: "instant" });
  }
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<div class="font-chart space-y-3">
  <Key label="What the entity says of a parent" items={SAYS.map((says) => KEY[says])} />

  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="stacked bar chart"
    aria-label="What current LEIs say of a parent, all together, by kind of entity and by country, each country as tall as its number of LEIs. The up and down arrow keys move between rows; the table view has the counts."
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
      <Chart xDomain={[0, 1]} padding={pad}>
        <Svg>
          <Axis
            placement="bottom"
            ticks={[0, 0.25, 0.5, 0.75, 1]}
            format={(share: number) => formatPercentWhole(share)}
            classes={{ tickLabel: "tick" }}
          />
          <text x={plot / 2} y={foot + 43} text-anchor="middle" class="axis-title"
            >Share of the bar's current LEIs</text
          >

          {#each rows as row (row.group.id)}
            {@const middle = row.y + row.h / 2}
            <text
              x="-8"
              y={middle + 4}
              text-anchor="end"
              class="mark-label"
              font-weight={row.group.id === "all" ? 600 : 400}
              fill={ink.primary}>{row.label}</text
            >
            {#each row.segments as s (s.says)}
              {#if s.says === "unnamed"}
                <!-- Hollow: a parent, left blank. Its outline is inside its share of the row, and thinner where that is narrow. -->
                {@const line = s.w < 9 ? 1 : 1.5}
                <rect
                  x={s.x + line / 2}
                  y={row.y + line / 2}
                  width={Math.max(0.25, s.w - line)}
                  height={Math.max(0.25, row.h - line)}
                  fill={ink.hollow}
                  stroke={COLOUR.parent}
                  stroke-width={line}
                />
              {:else}
                <rect x={s.x} y={row.y} width={s.w} height={row.h} fill={KEY[s.says].colour} />
              {/if}
              {#if s.text !== ""}
                <!-- What says none is read down the right edge, as a column. -->
                <text
                  x={s.says === "none" ? s.x + s.w - 6 : s.x + s.w / 2}
                  y={middle + 4}
                  text-anchor={s.says === "none" ? "end" : "middle"}
                  class="mark-label tabular-nums"
                  fill={INKS[s.says]}>{s.text}</text
                >
              {/if}
            {/each}
          {/each}

          {#if reasons !== undefined}
            {@const end = rows[0]?.segments.at(-1)}
            {#each reasons as { reason, share, text }, i (reason)}
              {@const from =
                (end?.x ?? 0) + x(reasons.slice(0, i).reduce((s, r) => s + r.share, 0))}
              {#if i > 0}
                <line x1={from} x2={from} y1="0" y2={BAR} stroke={ink.surface} stroke-width="2" />
              {/if}
              <text
                x={from + x(share) / 2}
                y={BAR / 2 + 4}
                text-anchor="middle"
                class="mark-label tabular-nums"
                fill={ink.primary}>{text}</text
              >
            {/each}
            {#if end !== undefined}
              <Annotation
                x={end.x + end.w / 2}
                y={-14}
                anchor="middle"
                text="{formatPercent(
                  register.all.counts.none / register.all.counts.total,
                )} say they have none"
                span={{ x1: end.x, y1: -8, x2: plot, y2: -8 }}
              />
            {/if}
          {/if}

          {#if notes.over !== undefined}
            <Annotation
              x={notes.over.x}
              y={notes.over.y - 14}
              text={notes.over.text}
              to={{ x: notes.over.to, y: notes.over.y + 3 }}
            />
          {/if}
          {#if notes.beside !== undefined}
            <!-- On the track, so knocked out of that and not of the figure. -->
            <g style:--surface={ink.track}>
              <Annotation
                x={notes.beside.x + 24}
                y={notes.beside.y + 4}
                text={notes.beside.text}
                to={{ x: notes.beside.x, y: notes.beside.y }}
              />
            </g>
          {/if}

          {#if shown !== undefined}
            <rect
              x="-0.5"
              y={shown.y - 0.5}
              width={plot + 1}
              height={shown.h + 1}
              fill="none"
              stroke={ink.primary}
              stroke-width="1.5"
              pointer-events="none"
            />
          {/if}
        </Svg>
      </Chart>
    {/if}

    <p class="sr-only" role="status">
      {#if shown !== undefined}
        {[heading.title, heading.sub].filter((t) => t !== undefined).join(", ")}: {SAYS.map(
          (says) =>
            `${KEY[says].label.toLowerCase()} ${formatPercent(shown.group.counts[says] / shown.group.counts.total)}`,
        ).join(", ")}
      {/if}
    </p>
    {#if shown !== undefined}
      {@const orange =
        x((shown.group.counts.named + shown.group.counts.unnamed) / shown.group.counts.total) +
        pad.left}
      {@const below = pad.top + shown.y + shown.h}
      <!-- Right of what it names; where that has no room, under the row or over it, clear of a finger. -->
      <Tip
        x={orange}
        y={orange + 24 + TIP.width <= width
          ? below - shown.h / 2
          : below + TIP.height <= height
            ? below + 8 + TIP.height / 2
            : pad.top + shown.y - 8 - TIP.height / 2}
        gap={24}
        {width}
        {height}
      >
        <TipRows {...heading} rows={tip} />
      </Tip>
    {/if}
  </div>
</div>
