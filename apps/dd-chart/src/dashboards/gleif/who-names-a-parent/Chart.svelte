<script lang="ts">
  // What current LEIs say of a parent: all of them, by kind, then by country. The countries make one
  // block, each as tall as its share of the LEIs, so that there area is LEIs; the kinds are bars of
  // one height, as companies are seven in eight of them all. The pointer is read from the chart's own
  // box and takes a whole row: the segments that matter are often a few px wide.
  import { Axis, Chart, Svg } from "layerchart";
  import { ink, labelInk } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import { dismiss } from "../dismiss";
  import {
    formatCompact,
    formatCount,
    formatPercent,
    formatPercentWhole,
    textWidth,
  } from "../format";
  import Key, { type KeyItem } from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import { REASONS, SAYS, type Group, type Register, type Says } from "./load";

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

  /** The bars of all LEIs and of each kind; then room for a line of text and its leader. */
  const BAR = 24;
  const KIND = 20;
  const BETWEEN = 34;
  /** The block: tall enough that the smallest country drawn has the height of its label. */
  const BLOCK = 604;
  const GAP = 2;
  /** Over the bar of all, where its reasons are told apart: a line of text and its bracket. */
  const OVER = 26;
  /** About the size of the tooltip, to settle where it goes. */
  const TIP = { width: 290, height: 176 } as const;

  let width = $state(0);
  const kinds = $derived(register.kinds.filter((g) => g.id !== ""));
  /** A row's name, with how many LEIs it holds where there is room. */
  const labelOf = $derived(({ id, label, counts }: Group): string => {
    if (width < 700) return id === "GENERAL" ? "Companies etc." : label;
    if (id === "all") return `All ${(counts.total / 1e6).toFixed(2)}m current LEIs`;
    return width < 1000 ? label : `${label}, ${formatCompact(counts.total)}`;
  });
  const gutter = $derived(
    9 +
      Math.ceil(
        Math.max(...[register.all, ...kinds, ...register.drawn].map((g) => textWidth(labelOf(g)))),
      ),
  );
  const plot = $derived(width - gutter - 14);
  /** Why there is none, on the bar of all: in full, in brief where that has no room, or not at all. */
  const reasons = $derived.by(() => {
    const { counts } = register.all;
    return (["label", "brief"] as const)
      .map((wording) => {
        let end = plot * (1 - counts.none / counts.total);
        return REASONS.map((r) => {
          const share = counts[r.reason] / counts.total;
          const [x, w] = [end, plot * share];
          end += w;
          return { x, w, text: `${formatPercent(share)} ${r[wording].toLowerCase()}` };
        });
      })
      .find((parts) => parts.every(({ w, text }) => w >= textWidth(text) + 4));
  });
  const pad = $derived({
    left: gutter,
    right: 14,
    top: 4 + (reasons === undefined ? 0 : OVER),
    bottom: 42,
  });

  /** The rows in px of the plot, the bar of all first, each with its segments and their labels. */
  const rows = $derived.by(() => {
    const { all, drawn } = register;
    const room = BLOCK - GAP * (drawn.length - 1);
    let y = 0;
    return [
      { group: all, h: BAR, after: 8 },
      ...kinds.map((group, i) => ({
        group,
        h: KIND,
        after: i === kinds.length - 1 ? BETWEEN : GAP,
      })),
      ...drawn.map((group) => ({
        group,
        h: (group.counts.total / all.counts.total) * room,
        after: GAP,
      })),
    ].map(({ group, h, after }) => {
      const { id, counts } = group;
      let before = 0;
      const segments = SAYS.flatMap((says) => {
        const share = counts[says] / counts.total;
        const x = before * plot + (before > 0 ? 1 : 0);
        before += share;
        if (share === 0) return [];
        const w = Math.max(0.5, before * plot - x);
        if (id === "all") {
          // To a decimal, as its first two parts are told apart by one.
          const text = says === "none" && reasons !== undefined ? "" : formatPercent(share);
          return [{ says, x, w, text: w >= textWidth(text) ? text : "" }];
        }
        const figure = formatPercentWhole(share);
        // What a long green bar is. A country's ties are nearly all funds' wherever it has many.
        const words =
          id === "FUND"
            ? " name only a manager, an umbrella or a master fund"
            : ", nearly all funds";
        const text = [...(says === "tie" && share > 1 / 3 ? [figure + words] : []), figure].find(
          (t) => w >= textWidth(t) + 6,
        );
        return [{ says, x, w, text: text ?? "" }];
      });
      const row = { group, y, h, segments };
      y += h + after;
      return row;
    });
  });
  const foot = $derived(Math.max(...rows.map((r) => r.y + r.h)));
  const height = $derived(pad.top + foot + pad.bottom + 6);

  /** Over the block, where its top country leaves far more parents unnamed than it names. */
  const note = $derived.by(() => {
    const top = rows.find((r) => r.group === register.drawn[0]);
    const blank = top?.segments.find((s) => s.says === "unnamed");
    if (top === undefined || blank === undefined) return undefined;
    const ratio = top.group.counts.unnamed / top.group.counts.named;
    const text = `${top.group.label}: ${ratio.toFixed(1)} times as many unnamed as named`;
    return ratio < 1.5
      ? undefined
      : {
          text,
          x: Math.min(blank.x, plot - textWidth(text)),
          y: top.y - 14,
          to: { x: blank.x + 12, y: top.y + 3 },
        };
  });

  /** The row under the pointer or chosen by the keyboard: 0 is the bar of all. */
  let active = $state<number>();
  const shown = $derived(rows[active ?? -1]);
  const tip = $derived.by(() => {
    if (shown === undefined) return [];
    const { counts } = shown.group;
    return [
      ...SAYS.map((says) => ({
        label: KEY[says].label,
        value: `${formatCount(counts[says])} (${formatPercent(counts[says] / counts.total)})`,
      })),
      ...REASONS.map(({ reason, label }) => ({
        label,
        value: `${formatPercent(counts[reason] / counts.none)} of those`,
      })),
    ];
  });

  let box = $state<HTMLElement>();
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const y = e.clientY - box.getBoundingClientRect().top - pad.top;
    const at = rows.findIndex((r) => y >= r.y - 1 && y < r.y + r.h + 1);
    active = at < 0 ? undefined : at;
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
    const far = Math.min(0, y - 110) + Math.max(0, y - innerHeight + 110);
    scrollBy({ top: far, behavior: "instant" });
  }
</script>

<div class="font-chart space-y-3">
  <Key label="What the entity says of a parent" items={SAYS.map((says) => KEY[says])} />

  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    {@attach dismiss(() => (active = undefined))}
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
            format={formatPercentWhole}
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
              fill={ink.primary}>{labelOf(row.group)}</text
            >
            {#each row.segments as s (s.says)}
              {#if s.says === "unnamed"}
                <!-- Hollow: a parent, left blank. Its outline is inside its share of the row, and thinner where that is narrow. -->
                {@const line = s.w < 9 ? 1 : 1.5}
                <rect
                  x={s.x + line / 2}
                  y={row.y + line / 2}
                  width={Math.max(0.25, s.w - line)}
                  height={row.h - line}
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
                  fill={s.says === "named" || s.says === "tie"
                    ? labelInk(KEY[s.says].colour)
                    : ink.primary}>{s.text}</text
                >
              {/if}
            {/each}
          {/each}

          {#if reasons !== undefined}
            {#each reasons as { x, w, text }, i (text)}
              {#if i > 0}
                <line x1={x} x2={x} y1="0" y2={BAR} stroke={ink.surface} stroke-width="2" />
              {/if}
              <text
                x={x + w / 2}
                y={BAR / 2 + 4}
                text-anchor="middle"
                class="mark-label tabular-nums"
                fill={ink.primary}>{text}</text
              >
            {/each}
            {@const from = plot * (1 - register.all.counts.none / register.all.counts.total)}
            <Annotation
              x={(from + plot) / 2}
              y={-14}
              anchor="middle"
              text="{formatPercent(
                register.all.counts.none / register.all.counts.total,
              )} say they have none"
              span={{ x1: from, x2: plot, y: -8 }}
            />
          {/if}
          {#if note !== undefined}<Annotation {...note} />{/if}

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
        {shown.group.label}, {formatCount(shown.group.counts.total)}: {tip
          .map(({ label, value }) => `${label} ${value}`)
          .join(", ")}
      {/if}
    </p>
    {#if shown !== undefined}
      {@const { id, label, counts } = shown.group}
      {@const orange = pad.left + (plot * (counts.named + counts.unnamed)) / counts.total}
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
        <TipRows
          title={label}
          sub="{formatCount(counts.total)}{id === 'all' ? '' : ' current LEIs'}"
          rows={tip}
        />
      </Tip>
    {/if}
  </div>
</div>
