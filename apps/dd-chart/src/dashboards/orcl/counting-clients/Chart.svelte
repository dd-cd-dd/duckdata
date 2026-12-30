<script lang="ts">
  // One ladder of bars on one linear scale, from every declaration down to the names of the latest
  // quarter, with the same declarations as two other tables hold them drawn thin and grey under the
  // top rung and an empty track for what cannot be counted; beside it, one company's spellings.
  import { scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import { formatCount, formatPercent, plural, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { inWords, span, timesSmaller, type Count, type Counting } from "./load";

  let { counting }: { counting: Counting } = $props();

  /** What the bracket over the three copies of the declarations says, a phrase a line where there is room. */
  const ONE_SET = ["one set of declarations,", "published three ways:", "never add them"] as const;
  /** A label's line, a rung's bar and a copy's, the space over a rung and the room under a plot for its axis. */
  const [LINE, BAR, THIN, GAP, AXIS] = [15, 17, 8, 9, 22];
  /** The last bar stands this far over the axis. */
  const UNDER = 7;
  /** A value starts this far past its bar's end. */
  const PAST = 6;
  /** Semibold text is this much wider than `textWidth` measures. */
  const BOLD = 1.07;
  const bold = (text: string): number => textWidth(text) * BOLD;
  const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);

  /**
   * `words` in lines no wider than `width` px, the first of them `taken` px shorter, for what stands
   * before it: that line is "" where not even one word fits beside it.
   */
  function wrapped(words: string, width: number, taken = 0): string[] {
    const lines = [""];
    for (const word of words.split(" ")) {
      const last = lines.at(-1) ?? "";
      const longer = last === "" ? word : `${last} ${word}`;
      const room = lines.length === 1 ? width - taken : width;
      if (textWidth(longer) <= room || (last === "" && lines.length > 1))
        lines[lines.length - 1] = longer;
      else lines.push(word);
    }
    return lines;
  }

  let width = $state(0);
  let ladderWidth = $state(0);
  let exampleWidth = $state(0);
  const split = $derived(width >= 880);

  const ladder = $derived.by(() => {
    const note =
      ladderWidth >= 560 ? [...ONE_SET] : wrapped(ONE_SET.join(" "), ladderWidth >= 420 ? 124 : 92);
    const value = PAST + bold(formatCount(counting.high));
    /** The bracket stands past the longest value, and its words past the bracket. */
    const margin = value + 10 + 8 + Math.max(...note.map(textWidth)) + 2;
    const plot = Math.max(60, ladderWidth - margin);
    const xs = scaleLinear().domain([0, counting.high]).range([0, plot]);
    let y = 0;
    const rows = counting.counts.map((count, i) => {
      const copy = count.kind === "copy";
      const top = y + (i === 0 ? 0 : copy ? 5 : GAP);
      const name = copy ? "" : count.name;
      // A copy's words stop short of the bracket's; a rung's are over its bar, clear of them.
      const label = wrapped(
        count.gloss,
        copy ? plot + value : ladderWidth,
        name === "" ? 0 : bold(name) + 9,
      );
      const bar = top + label.length * LINE + (copy ? 2 : 1);
      y = bar + (copy ? THIN : BAR);
      return { count, name, label, text: top + 11, bar, height: y - bar, end: xs(count.value) };
    });
    const [from, to] = [rows[0], rows.findLast((r) => r.count.kind === "copy")];
    const bracket = {
      x: plot + value + 10,
      y1: from?.bar ?? 0,
      y2: to === undefined ? 0 : to.bar + to.height,
    };
    return {
      rows,
      bottoms: rows.map((r) => r.bar + r.height),
      margin: ladderWidth - plot,
      height: y + UNDER,
      // Under 150 px three labels of five digits would touch.
      ticks: xs.ticks(plot < 150 ? 2 : plot < 260 ? 3 : 4),
      note,
      bracket,
      /** The baseline of the first of the bracket's lines, which are centred on it. */
      noteY: (bracket.y1 + bracket.y2) / 2 - ((note.length - 1) * 14) / 2 + 4,
    };
  });

  const most = $derived(Math.max(...counting.example.spellings.map((s) => s.declarations)));
  const example = $derived.by(() => {
    const plot = Math.max(60, exampleWidth - PAST - bold(formatCount(most)) - 2);
    const xs = scaleLinear().domain([0, most]).range([0, plot]);
    const step = LINE + 1 + BAR + GAP;
    const rows = counting.example.spellings.map((spelling, i) => ({
      spelling,
      text: i * step + 11,
      bar: i * step + LINE + 1,
      end: xs(spelling.declarations),
    }));
    return {
      rows,
      bottoms: rows.map((r) => r.bar + BAR),
      margin: exampleWidth - plot,
      height: rows.length * step - GAP + UNDER,
      ticks: xs.ticks(4).filter(Number.isInteger),
    };
  });

  // What the pointer or a finger is on: a row of one of the two panels, and where along it.
  type Panel = "ladder" | "example";
  let root = $state<HTMLElement>();
  let at = $state.raw<{ readonly panel: Panel; readonly row: number; readonly x: number }>();
  /** The row of `panel` whose label and bar hold the pointer: a row ends a little under its bar. */
  function point(e: PointerEvent & { readonly currentTarget: HTMLElement }, panel: Panel) {
    const bounds = e.currentTarget.getBoundingClientRect();
    const y = e.clientY - bounds.top;
    const { bottoms } = panel === "ladder" ? ladder : example;
    const row = bottoms.findIndex((bottom) => y < bottom + 4);
    at = row === -1 ? undefined : { panel, row, x: e.clientX - bounds.left };
  }
  const leave = (e: PointerEvent) => {
    if (e.pointerType === "mouse") at = undefined;
  };
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || root?.contains(e.target) !== true) at = undefined;
  }
  const on = (panel: Panel, row: number): number =>
    at === undefined || (at.panel === panel && at.row === row) ? 1 : 0.45;

  const tipOf = (count: Count): readonly TipRow[] => {
    if (count.kind === "none") return [{ label: count.how }];
    if (count.kind === "copy")
      return [
        { label: "Declarations it holds", value: formatCount(count.value), colour: COLOUR.context },
        { label: count.how },
        { label: "Never added to the returns: they are one set of declarations." },
      ];
    const fewer = counting.names - count.value;
    return [
      { label: "Count", value: formatCount(count.value), colour: COLOUR.named },
      { label: count.how },
      ...(count.id === "folded"
        ? [
            {
              label: "Fewer than client names",
              value: `${formatCount(fewer)} (${formatPercent(fewer / counting.names)})`,
            },
          ]
        : []),
      ...(count.id === "declarations"
        ? []
        : [
            {
              label: "Times smaller than declarations",
              value: timesSmaller(count, counting.high),
            },
          ]),
    ];
  };
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<div
  class="font-chart grid gap-x-10 gap-y-7"
  style:grid-template-columns={split ? "minmax(0, 64fr) minmax(0, 36fr)" : "minmax(0, 1fr)"}
  bind:this={root}
  bind:clientWidth={width}
>
  <div bind:clientWidth={ladderWidth}>
    <h4 class="axis-title mb-1.5">
      What is counted<span class="font-normal text-secondary"
        >: declarations, pairs or names, on one scale</span
      >
    </h4>
    {#if ladderWidth > 0}
      <div
        class="relative touch-pan-y"
        style:height="{ladder.height + AXIS}px"
        role="img"
        aria-label="Counts on one scale. {counting.counts
          .map((c) => `${c.name}: ${c.kind === 'none' ? c.gloss : formatCount(c.value)}`)
          .join('. ')}."
        onpointerdown={(e) => {
          point(e, "ladder");
        }}
        onpointermove={(e) => {
          point(e, "ladder");
        }}
        onpointerleave={leave}
      >
        <Chart
          data={[...counting.counts]}
          x="value"
          xScale={scaleLinear()}
          xDomain={[0, counting.high]}
          padding={{ left: 0, right: ladder.margin, top: 0, bottom: AXIS }}
        >
          <Svg>
            <Axis
              placement="bottom"
              rule
              ticks={ladder.ticks}
              format={formatCount}
              classes={{ tickLabel: "tick" }}
            />
            {#each ladder.rows as row, i (row.count.id)}
              {@const { count } = row}
              <g opacity={on("ladder", i)}>
                <text x="0" y={row.text} class="mark-label" fill={ink.primary}
                  >{#if row.name !== ""}<tspan font-weight="600">{row.name}</tspan>{/if}<tspan
                    class="tick"
                    dx={row.name === "" ? 0 : 7}>{row.label[0]}</tspan
                  ></text
                >
                {#each row.label.slice(1) as line, l (l)}
                  <text x="0" y={row.text + (l + 1) * LINE} class="tick">{line}</text>
                {/each}
                {#if count.kind === "none"}
                  <!-- The rung no count reaches: a track as long as the scale, with nothing in it. -->
                  <rect
                    x="0.5"
                    y={row.bar + 0.5}
                    width={row.end - 1}
                    height={row.height - 1}
                    fill="none"
                    stroke={ink.axis}
                  />
                  <text
                    x={row.end + PAST}
                    y={row.bar + row.height / 2}
                    dy="0.32em"
                    class="mark-label"
                    font-weight="600"
                    fill={ink.primary}>?</text
                  >
                {:else}
                  <rect
                    x="0"
                    y={row.bar}
                    width={row.end}
                    height={row.height}
                    fill={count.kind === "copy" ? COLOUR.context : COLOUR.named}
                  />
                  <text
                    x={row.end + PAST}
                    y={row.bar + row.height / 2}
                    dy="0.32em"
                    class={count.kind === "copy" ? "tick" : "mark-label tabular-nums"}
                    font-weight={count.kind === "copy" ? 400 : 600}
                    fill={count.kind === "copy" ? ink.secondary : ink.primary}
                    >{formatCount(count.value)}{#if count.after !== ""}<tspan class="tick" dx="6"
                        >{count.after}</tspan
                      >{/if}</text
                  >
                {/if}
              </g>
            {/each}
            <Annotation
              x={ladder.bracket.x + 8}
              y={ladder.noteY}
              text={ladder.note}
              span={{
                x1: ladder.bracket.x,
                y1: ladder.bracket.y1,
                x2: ladder.bracket.x,
                y2: ladder.bracket.y2,
              }}
            />
          </Svg>
        </Chart>
        {#if at?.panel === "ladder"}
          {@const row = ladder.rows[at.row]}
          {#if row !== undefined}
            <!-- Under its row, which stays in view: the tip keeps its top on this line. -->
            <div class="absolute inset-x-0 h-0" style:top="{row.bar + row.height + UNDER}px">
              <Tip x={at.x} y={0} width={ladderWidth} height={0}>
                <TipRows
                  title={row.count.name}
                  {...row.count.kind === "none" ? { sub: "cannot be counted" } : {}}
                  rows={tipOf(row.count)}
                />
              </Tip>
            </div>
          {/if}
        {/if}
      </div>
    {/if}
  </div>

  <!-- Alone on its row it stays the width it has beside the ladder: its longest bar is 32 declarations. -->
  <div class="max-w-md" bind:clientWidth={exampleWidth}>
    <h4 class="axis-title mb-1.5">
      {capital(inWords(counting.example.spellings.length))} spellings, one company?<span
        class="font-normal text-secondary">: declarations under each client name</span
      >
    </h4>
    {#if exampleWidth > 0}
      <div
        class="relative touch-pan-y"
        style:height="{example.height + AXIS}px"
        role="img"
        aria-label="Declarations under each spelling. {counting.example.spellings
          .map((s) => `${s.name}: ${formatCount(s.declarations)}`)
          .join('. ')}."
        onpointerdown={(e) => {
          point(e, "example");
        }}
        onpointermove={(e) => {
          point(e, "example");
        }}
        onpointerleave={leave}
      >
        <Chart
          data={[...counting.example.spellings]}
          x="declarations"
          xScale={scaleLinear()}
          xDomain={[0, most]}
          padding={{ left: 0, right: example.margin, top: 0, bottom: AXIS }}
        >
          <Svg>
            <Axis
              placement="bottom"
              rule
              ticks={example.ticks}
              format={formatCount}
              classes={{ tickLabel: "tick" }}
            />
            {#each example.rows as row, i (row.spelling.name)}
              <g opacity={on("example", i)}>
                <text x="0" y={row.text} class="mark-label" fill={ink.primary}
                  >‘{row.spelling.name}’</text
                >
                <rect x="0" y={row.bar} width={row.end} height={BAR} fill={COLOUR.named} />
                <text
                  x={row.end + PAST}
                  y={row.bar + BAR / 2}
                  dy="0.32em"
                  class="mark-label tabular-nums"
                  font-weight="600"
                  fill={ink.primary}>{formatCount(row.spelling.declarations)}</text
                >
              </g>
            {/each}
          </Svg>
        </Chart>
        {#if at?.panel === "example"}
          {@const row = example.rows[at.row]}
          {#if row !== undefined}
            <div class="absolute inset-x-0 h-0" style:top="{row.bar + BAR + UNDER}px">
              <Tip x={at.x} y={0} width={exampleWidth} height={0}>
                <TipRows
                  title="‘{row.spelling.name}’"
                  rows={[
                    {
                      label: "Declarations",
                      value: formatCount(row.spelling.declarations),
                      colour: COLOUR.named,
                    },
                    { label: "Firms that declared it", value: formatCount(row.spelling.firms) },
                    { label: "First and last", value: span(row.spelling) },
                    { label: "Folded, the same name as the other spellings here." },
                  ]}
                />
              </Tip>
            </div>
          {/if}
        {/if}
      </div>
    {/if}
    <p class="mark-label mt-2">
      {plural(counting.example.declarations, "declaration")} from {plural(
        counting.example.firms,
        "firm",
      )}, {span(counting.example)}; folded, one name
    </p>
  </div>
</div>
