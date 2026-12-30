<script lang="ts">
  // An UpSet plot, drawn by hand as LayerChart has none: a share bar for all the keys, then the keys
  // that differ as one bar for each set of publications that holds them, over a matrix of dots that
  // says which set, with each publication's own size beside its row. Wide, the bars stand over the
  // matrix; narrow, they lie beside it, so that the line of cause under each has room to be read.
  import { scaleLinear } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink, palette } from "../../../palette";
  import { formatCount, formatPercent, formatQuarter, plural, textWidth } from "../format";
  import { OTHERS } from "../neutral";
  import { ORDER, PUBLICATIONS, type Agreement, type Combination, type Publication } from "./load";
  import { added, causeLine, causes, shareOf, span, where } from "./words";

  let { agreement }: { agreement: Agreement } = $props();

  /** The keys that differ, and the publications that hold them: the one hue of the chart. */
  const ACCENT = palette.categorical[0];
  const LINE = 15;
  /** The conclusion beside the bars that stand, a size above a mark label: its type and its leading. */
  const LEAD = { size: TEXT.axisTitle, line: 19 } as const;
  /** The key to the matrix: what a dot says of a publication, and the room each mark and gap takes. */
  const DOTS = { has: "has the key", lacks: "lacks it", mark: 15, gap: 14 } as const;
  /** The share bar: its labels' baseline, its top and its height. */
  const SHARE = { label: 13, top: 21, height: 24 } as const;
  const SHARE_BOTTOM = SHARE.top + SHARE.height;
  /** A row of the matrix where the bars stand, a column of it where they lie, and a dot's radius. */
  const ROW = 28;
  const COLUMN = 40;
  const DOT = 6.5;

  interface Box {
    readonly x: number;
    readonly y: number;
    readonly w: number;
    readonly h: number;
  }
  type Target =
    | { readonly kind: "agreed"; readonly box: Box }
    | { readonly kind: "differ"; readonly box: Box }
    | { readonly kind: "set"; readonly publication: Publication; readonly box: Box }
    | { readonly kind: "combination"; readonly combination: Combination; readonly box: Box };
  /** A combination's bar, the centre line of its dots, and its line of cause. */
  interface Mark {
    readonly combination: Combination;
    readonly box: Box;
    /** Along the matrix: the x of a column of dots, or the y of a row of them. */
    readonly centre: number;
    readonly lines: readonly string[];
  }

  const total = $derived(agreement.total);
  const agreed = $derived(agreement.agreed);
  const conclusion = $derived(added(agreement));
  /** The keys that differ in each of the quarters, whichever publications have them. */
  const differByQuarter = $derived(
    agreement.quarters.map((_, i) =>
      agreement.differing.reduce((sum, c) => sum + (c.byQuarter[i] ?? 0), 0),
    ),
  );
  const dotsWidth = $derived(
    DOTS.mark + textWidth(DOTS.has) + DOTS.gap + DOTS.mark + textWidth(DOTS.lacks),
  );
  const differTitle = $derived(
    `Keys that differ (${formatCount(agreement.differ)}), by which publications have them`,
  );
  const peak = $derived(Math.max(...agreement.differing.map((c) => c.keys)));
  const ticks = $derived(scaleLinear().domain([0, peak]).ticks(4));
  const setTicks = $derived(
    scaleLinear()
      .domain([0, Math.max(...agreement.sets.map((s) => s.keys))])
      .nice(2)
      .ticks(2),
  );

  /** `text` broken into lines no wider than `max` px, as a mark label measures. */
  const wrap = (text: string, max: number): string[] =>
    text.split(" ").reduce<string[]>((lines, word) => {
      const line = lines.at(-1);
      return line !== undefined && textWidth(`${line} ${word}`) <= max
        ? [...lines.slice(0, -1), `${line} ${word}`]
        : [...lines, word];
    }, []);

  let width = $state(0);
  // Under 1,100 px a column of the matrix is too narrow for its line of cause to be read.
  const classic = $derived(width >= 1100);
  /** Where the agreed keys end on the share bar. */
  const split = $derived((width * agreed.keys) / total);

  /** Bars standing over the matrix, the publications' sizes as bars to its left. */
  const upright = $derived.by(() => {
    const left = Math.round(Math.min(380, Math.max(330, width * 0.3)));
    const column = (width - left) / Math.max(1, agreement.differing.length);
    const bar = Math.min(64, column * 0.5);
    const brace = SHARE_BOTTOM + 16;
    const top = brace + 56;
    const bottom = top + 180;
    const y = scaleLinear().domain([0, peak]).range([bottom, top]);
    const matrix = bottom + 18;
    const floor = matrix + ROW * ORDER.length;
    const marks = agreement.differing.map((combination, i): Mark => {
      const centre = left + column * (i + 0.5);
      return {
        combination,
        centre,
        box: {
          x: centre - bar / 2,
          y: y(combination.keys),
          w: bar,
          h: bottom - y(combination.keys),
        },
        lines: wrap(causeLine(combination), column - 16),
      };
    });
    const names = Math.max(...ORDER.map((p) => textWidth(PUBLICATIONS[p].label)));
    const reach =
      left -
      18 -
      names -
      14 -
      Math.max(...agreement.sets.map((s) => textWidth(formatCount(s.keys)))) -
      6;
    const size = scaleLinear()
      .domain([0, setTicks.at(-1) ?? 1])
      .range([0, reach]);
    // Set a size larger than the label the measure is of, in the room left of the bars, its last
    // line clear of the title of the publications' own bars.
    const noteLines = wrap(conclusion, ((left - 48) * TEXT.markLabel) / LEAD.size);
    const noteTop = matrix - 12 - 30 - (noteLines.length - 1) * LEAD.line;
    return {
      left,
      column,
      brace,
      title: brace + 24,
      top,
      bottom,
      y,
      matrix,
      floor,
      rowY: (i: number): number => matrix + ROW * (i + 0.5),
      marks,
      size,
      noteLines,
      noteTop,
      height: floor + 22 + Math.max(1, ...marks.map((m) => m.lines.length)) * LINE + 2,
    };
  });

  /** Bars lying beside the matrix, each with its cause under it; the sizes as three numbers above. */
  const lying = $derived.by(() => {
    const setTitle = SHARE_BOTTOM + 34;
    const cell = Math.min(width / ORDER.length, 190);
    const noteLines = wrap(conclusion, width);
    const noteTop = setTitle + 62;
    // The title is larger and bolder than the label the measure is of.
    const titleLines = wrap(differTitle, width / 1.3);
    const titleTop = noteTop + noteLines.length * LINE + 22;
    const dots = titleTop + (titleLines.length - 1) * 18 + 22;
    const head = dots + 26;
    const left = COLUMN * ORDER.length + 10;
    const x = scaleLinear()
      .domain([0, peak])
      .range([left, width - textWidth(formatCount(peak)) - 12]);
    const marks = agreement.differing.reduce<Mark[]>((above, combination) => {
      const last = above.at(-1);
      const top = last === undefined ? head + 12 : last.box.y + 26 + last.lines.length * LINE + 12;
      return [
        ...above,
        {
          combination,
          centre: top + 9,
          box: { x: left, y: top, w: x(combination.keys) - left, h: 18 },
          lines: wrap(causeLine(combination), width - left),
        },
      ];
    }, []);
    const last = marks.at(-1);
    return {
      setTitle,
      cell,
      noteLines,
      noteTop,
      titleLines,
      titleTop,
      dots,
      head,
      left,
      x,
      columnX: (i: number): number => COLUMN * (i + 0.5),
      marks,
      rowBottom: (m: Mark): number => m.box.y + 26 + m.lines.length * LINE + 6,
      height: last === undefined ? head : last.box.y + 26 + last.lines.length * LINE + 4,
    };
  });
  const height = $derived(classic ? upright.height : lying.height);

  /** What the pointer can ask about, each with the box that answers. */
  const targets = $derived<readonly Target[]>([
    { kind: "agreed", box: { x: 0, y: SHARE.top, w: split, h: SHARE.height } },
    { kind: "differ", box: { x: split, y: SHARE.top, w: width - split, h: SHARE.height } },
    ...ORDER.map((publication, i): Target => ({
      kind: "set",
      publication,
      box: classic
        ? { x: 0, y: upright.matrix + ROW * i, w: upright.left - 10, h: ROW }
        : { x: lying.cell * i, y: lying.setTitle + 8, w: lying.cell, h: 40 },
    })),
    ...(classic ? upright.marks : lying.marks).map((m): Target => ({
      kind: "combination",
      combination: m.combination,
      box: classic
        ? {
            x: m.centre - upright.column / 2,
            y: upright.top - 22,
            w: upright.column,
            h: height - upright.top + 22,
          }
        : { x: 0, y: m.box.y - 6, w: width, h: lying.rowBottom(m) - m.box.y + 6 },
    })),
  ]);

  let svg = $state<SVGSVGElement>();
  let pointer = $state.raw<{ readonly x: number; readonly y: number }>();
  const hover = $derived.by(() => {
    const at = pointer;
    return at === undefined
      ? undefined
      : targets.find(
          ({ box }) =>
            at.x >= box.x && at.x < box.x + box.w && at.y >= box.y && at.y < box.y + box.h,
        );
  });
  const hovered = $derived(hover?.kind === "combination" ? hover.combination : undefined);
  function point(e: PointerEvent & { readonly currentTarget: SVGSVGElement }): void {
    const frame = e.currentTarget.getBoundingClientRect();
    pointer = { x: e.clientX - frame.left, y: e.clientY - frame.top };
  }
  // A finger does not leave as a mouse does: a tap off the chart puts the tooltip away.
  function away(e: PointerEvent): void {
    if (e.target instanceof Node && svg?.contains(e.target) !== true) pointer = undefined;
  }

  // The tooltip: beside a bar or a row of the matrix where the bars stand, clear of both; else under
  // what it describes, where a narrow chart has room.
  let tipW = $state(0);
  let tipH = $state(0);
  const tipAt = $derived.by((): { readonly left: number; readonly top: number } => {
    if (hover === undefined) return { left: 0, top: 0 };
    const { box } = hover;
    if (classic && (hover.kind === "set" || hover.kind === "combination")) {
      const right = box.x + box.w + 6;
      return {
        left: right + tipW <= width ? right : Math.max(0, box.x - 6 - tipW),
        top: Math.max(0, Math.min(height - tipH, box.y + box.h / 2 - tipH / 2)),
      };
    }
    return {
      left: Math.max(0, Math.min(width - tipW, (pointer?.x ?? 0) - tipW / 2)),
      top: box.y + box.h + 6,
    };
  });

  const spoken = $derived(
    [
      `Of ${formatCount(total)} keys, each a firm, a quarter and an exact client name, in ${span(agreement)}, ${formatCount(agreed.keys)} (${formatPercent(agreed.keys / total)}) are in all three publications and ${formatCount(agreement.differ)} are not.`,
      `Those, by the publications that have them: ${agreement.differing.map((c) => `${where(c.held).toLowerCase()}, ${formatCount(c.keys)}`).join("; ")}.`,
      `Keys in each publication: ${agreement.sets.map((s) => `${PUBLICATIONS[s.publication].label.toLowerCase()} ${formatCount(s.keys)}`).join(", ")}.`,
      conclusion,
      "The table view has every count.",
    ].join(" "),
  );
</script>

<svelte:document onpointerdown={away} />

{#snippet quarterly(counts: readonly number[])}
  <ul class="mt-0.5 grid grid-cols-3 gap-x-3 tabular-nums">
    {#each agreement.quarters as quarter, i (quarter)}
      <li class="flex justify-between gap-2">
        <span class="text-secondary">{formatQuarter(quarter)}</span>
        <span>{formatCount(counts[i] ?? 0)}</span>
      </li>
    {/each}
  </ul>
{/snippet}

<div class="font-chart">
  <p class="axis-title mb-1.5">
    All {formatCount(total)} keys (a firm, a quarter and an exact client name) in {span(agreement)}
  </p>
  <div class="relative" bind:clientWidth={width} role="img" aria-label={spoken}>
    {#if width > 0}
      <svg
        bind:this={svg}
        {width}
        {height}
        class="block touch-pan-y select-none"
        aria-hidden="true"
        onpointermove={point}
        onpointerdown={point}
        onpointerleave={(e) => {
          if (e.pointerType === "mouse") pointer = undefined;
        }}
      >
        <!-- Every key, by whether all three publications have it. -->
        <text x="0" y={SHARE.label} class="mark-label font-semibold" fill={ink.primary}
          >{formatCount(agreed.keys)} in all three: {formatPercent(agreed.keys / total)}</text
        >
        <text
          x={width}
          y={SHARE.label}
          text-anchor="end"
          class="mark-label font-semibold"
          fill={ink.primary}
          >{formatCount(agreement.differ)} differ: {formatPercent(agreement.differ / total)}</text
        >
        <rect
          x="0"
          y={SHARE.top}
          width={Math.max(0, split - 1)}
          height={SHARE.height}
          fill={OTHERS}
          stroke={hover?.kind === "agreed" ? ink.primary : "none"}
          stroke-width="1.5"
        />
        <rect
          x={split}
          y={SHARE.top}
          width={width - split}
          height={SHARE.height}
          fill={ACCENT}
          stroke={hover?.kind === "differ" ? ink.primary : "none"}
          stroke-width="1.5"
        />
        <!-- What a dot of the matrix says, from `x` rightwards on the baseline `y`. -->
        {#snippet dotKey(x: number, y: number)}
          {@const lacks = x + DOTS.mark + textWidth(DOTS.has) + DOTS.gap}
          <circle cx={x + DOT - 1} cy={y - 4} r={DOT - 1.5} fill={ACCENT} />
          <text x={x + DOTS.mark} {y} class="tick">{DOTS.has}</text>
          <circle
            cx={lacks + DOT - 1}
            cy={y - 4}
            r={DOT - 2.25}
            fill={ink.surface}
            stroke={ink.mixed}
            stroke-width="1.5"
          />
          <text x={lacks + DOTS.mark} {y} class="tick">{DOTS.lacks}</text>
        {/snippet}

        {#if classic}
          {@const u = upright}
          <!-- The keys that differ, opened out: a brace from their end of the share bar to the bars. -->
          <path
            d="M{(split + width) / 2},{SHARE_BOTTOM + 3}V{u.brace}M{u.left},{u.brace +
              6}V{u.brace}H{width - 0.5}V{u.brace + 6}"
            fill="none"
            stroke={ink.mixed}
          />
          <text x={u.left} y={u.title} class="axis-title">{differTitle}</text>

          {#each u.marks as m (m.combination.id)}
            {#if hovered === m.combination}
              <rect
                x={m.centre - u.column / 2}
                y={u.top - 22}
                width={u.column}
                height={height - u.top + 22}
                fill={ink.wash}
              />
            {/if}
          {/each}
          {#each ticks as t (t)}
            <line
              x1={u.left}
              x2={width}
              y1={u.y(t)}
              y2={u.y(t)}
              stroke={t === 0 ? ink.axis : ink.hairline}
            />
            <text x={u.left - 8} y={u.y(t)} dy="0.32em" text-anchor="end" class="tick"
              >{formatCount(t)}</text
            >
          {/each}
          {#each u.marks as m (m.combination.id)}
            {@const c = m.combination}
            {@const rows = ORDER.flatMap((p, i) => (c.held[p] ? [u.rowY(i)] : []))}
            <rect
              x={m.box.x}
              y={m.box.y}
              width={m.box.w}
              height={Math.max(1, m.box.h)}
              fill={ACCENT}
              opacity={hovered === undefined || hovered === c ? 1 : 0.45}
            />
            <text
              x={m.centre}
              y={m.box.y - 6}
              text-anchor="middle"
              class="mark-label font-semibold"
              fill={ink.primary}>{formatCount(c.keys)}</text
            >
            <line
              x1={m.centre}
              x2={m.centre}
              y1={Math.min(...rows)}
              y2={Math.max(...rows)}
              stroke={ACCENT}
              stroke-width="3"
            />
            {#each ORDER as p, i (p)}
              <circle
                cx={m.centre}
                cy={u.rowY(i)}
                r={c.held[p] ? DOT : DOT - 0.75}
                fill={c.held[p] ? ACCENT : ink.surface}
                stroke={c.held[p] ? "none" : ink.mixed}
                stroke-width="1.5"
              />
            {/each}
            {#each m.lines as line, i (i)}
              <text
                x={m.centre}
                y={u.floor + 22 + i * LINE}
                text-anchor="middle"
                class="mark-label"
                fill={ink.secondary}>{line}</text
              >
            {/each}
          {/each}

          <!-- Each publication alone: its row's name, and its distinct keys as a bar from zero. -->
          <text x="0" y={u.matrix - 12} class="axis-title">Keys in each publication</text>
          {#each agreement.sets as set, i (set.publication)}
            <line
              x1="0"
              x2={width}
              y1={u.matrix + ROW * i}
              y2={u.matrix + ROW * i}
              stroke={ink.hairline}
            />
            <rect
              x="0"
              y={u.rowY(i) - 8}
              width={u.size(set.keys)}
              height="16"
              fill={OTHERS}
              stroke={hover?.kind === "set" && hover.publication === set.publication
                ? ink.primary
                : "none"}
              stroke-width="1.5"
            />
            <text
              x={u.size(set.keys) + 6}
              y={u.rowY(i)}
              dy="0.32em"
              class="mark-label font-semibold tabular-nums"
              fill={ink.primary}>{formatCount(set.keys)}</text
            >
            <text
              x={u.left - 18}
              y={u.rowY(i)}
              dy="0.32em"
              text-anchor="end"
              class="mark-label"
              fill={ink.primary}>{PUBLICATIONS[set.publication].label}</text
            >
          {/each}
          <line x1="0" x2={width} y1={u.floor} y2={u.floor} stroke={ink.hairline} />
          {#each setTicks as t, i (t)}
            <line x1={u.size(t)} x2={u.size(t)} y1={u.floor} y2={u.floor + 5} stroke={ink.axis} />
            <text
              x={u.size(t)}
              y={u.floor + 19}
              text-anchor={i === 0 ? "start" : "middle"}
              class="tick">{formatCount(t)}</text
            >
          {/each}
          {@render dotKey(u.left - 18 - dotsWidth, u.floor + 19)}
          {#each u.noteLines as line, i (i)}
            <text x="0" y={u.noteTop + i * LEAD.line} class="text-sm" fill={ink.primary}
              >{line}</text
            >
          {/each}
        {:else}
          {@const l = lying}
          <!-- Each publication alone, as three numbers. -->
          <text x="0" y={l.setTitle} class="axis-title">Keys in each publication</text>
          {#each agreement.sets as set, i (set.publication)}
            <text x={l.cell * i} y={l.setTitle + 24} class="axis-title tabular-nums"
              >{formatCount(set.keys)}</text
            >
            <text x={l.cell * i} y={l.setTitle + 40} class="tick"
              >{PUBLICATIONS[set.publication].many}</text
            >
          {/each}
          {#each l.noteLines as line, i (i)}
            <text x="0" y={l.noteTop + i * LINE} class="mark-label" fill={ink.primary}>{line}</text>
          {/each}

          {#each l.titleLines as line, i (i)}
            <text x="0" y={l.titleTop + i * 18} class="axis-title">{line}</text>
          {/each}
          {@render dotKey(0, l.dots)}
          {#each ORDER as p, i (p)}
            <text x={l.columnX(i)} y={l.head} text-anchor="middle" class="tick"
              >{PUBLICATIONS[p].short}</text
            >
          {/each}
          {#each l.marks as m (m.combination.id)}
            {#if hovered === m.combination}
              <rect
                x="0"
                y={m.box.y - 6}
                {width}
                height={l.rowBottom(m) - m.box.y + 6}
                fill={ink.wash}
              />
            {/if}
          {/each}
          {#each ticks as t (t)}
            <!-- A grid line only where a bar can meet it, so that none runs under the lines of cause. -->
            {#each l.marks as m (m.combination.id)}
              <line
                x1={l.x(t)}
                x2={l.x(t)}
                y1={m.box.y - 4}
                y2={m.box.y + m.box.h + 4}
                stroke={t === 0 ? ink.axis : ink.hairline}
              />
            {/each}
            <text x={l.x(t)} y={l.head} text-anchor="middle" class="tick">{formatCount(t)}</text>
          {/each}
          {#each l.marks as m (m.combination.id)}
            {@const c = m.combination}
            {@const columns = ORDER.flatMap((p, i) => (c.held[p] ? [l.columnX(i)] : []))}
            <rect
              x={m.box.x}
              y={m.box.y}
              width={Math.max(1, m.box.w)}
              height={m.box.h}
              fill={ACCENT}
              opacity={hovered === undefined || hovered === c ? 1 : 0.45}
            />
            <text
              x={m.box.x + Math.max(1, m.box.w) + 6}
              y={m.centre}
              dy="0.32em"
              class="mark-label stroke-[3px] font-semibold [paint-order:stroke]"
              stroke={hovered === c ? ink.wash : ink.surface}
              fill={ink.primary}>{formatCount(c.keys)}</text
            >
            <line
              x1={Math.min(...columns)}
              x2={Math.max(...columns)}
              y1={m.centre}
              y2={m.centre}
              stroke={ACCENT}
              stroke-width="3"
            />
            {#each ORDER as p, i (p)}
              <circle
                cx={l.columnX(i)}
                cy={m.centre}
                r={c.held[p] ? DOT : DOT - 0.75}
                fill={c.held[p] ? ACCENT : ink.surface}
                stroke={c.held[p] ? "none" : ink.mixed}
                stroke-width="1.5"
              />
            {/each}
            {#each m.lines as line, i (i)}
              <text x={l.left} y={m.box.y + 34 + i * LINE} class="mark-label" fill={ink.secondary}
                >{line}</text
              >
            {/each}
          {/each}
        {/if}
      </svg>
    {/if}

    {#if hover !== undefined}
      <div
        class="font-chart on-white pointer-events-none absolute z-10 w-max max-w-80 rounded border border-hairline px-2.5 py-2 text-xs"
        bind:offsetWidth={tipW}
        bind:offsetHeight={tipH}
        style:left="{tipAt.left}px"
        style:top="{tipAt.top}px"
      >
        {#if hover.kind === "agreed"}
          <p class="text-[13px] font-semibold">{where(agreed.held)}</p>
          <p class="tabular-nums">
            {plural(agreed.keys, "key")}
            <span class="text-secondary">{shareOf(agreed.keys, total)} of {formatCount(total)}</span
            >
            · {plural(agreed.entries, "register entry", "register entries")}
            <span class="text-secondary">of {formatCount(agreement.entries)}</span>
          </p>
          <p class="mt-1.5 font-semibold">By quarter</p>
          {@render quarterly(agreed.byQuarter)}
        {:else if hover.kind === "differ"}
          <p class="text-[13px] font-semibold">Not in all three publications</p>
          <p class="tabular-nums">
            {plural(agreement.differ, "key")}
            <span class="text-secondary"
              >{shareOf(agreement.differ, total)} of {formatCount(total)}</span
            >
            · {plural(agreement.differEntries, "register entry", "register entries")}
            <span class="text-secondary">of {formatCount(agreement.entries)}</span>
          </p>
          <p class="mt-1.5 font-semibold">By quarter</p>
          {@render quarterly(differByQuarter)}
        {:else if hover.kind === "set"}
          {@const set = agreement.sets.find((s) => s.publication === hover.publication)}
          <p class="text-[13px] font-semibold">{PUBLICATIONS[hover.publication].label}</p>
          <p class="font-mono text-[11px] text-secondary">
            {PUBLICATIONS[hover.publication].table}
          </p>
          {#if set !== undefined}
            <table class="mt-1 tabular-nums">
              <tbody>
                <tr>
                  <td class="pr-3">Distinct keys</td>
                  <td class="pr-2 text-right font-semibold">{formatCount(set.keys)}</td>
                  <td class="text-secondary">{shareOf(set.keys, total)} of all</td>
                </tr>
                <tr>
                  <td class="pr-3">Table rows</td>
                  <td class="pr-2 text-right font-semibold">{formatCount(set.rows)}</td>
                  <td></td>
                </tr>
              </tbody>
            </table>
            <p class="mt-1 text-secondary">
              in the {plural(agreement.quarters.length, "quarter")} with a whole quarterly file
            </p>
          {/if}
        {:else}
          {@const c = hover.combination}
          <p class="max-w-64 text-[13px] font-semibold whitespace-normal">{where(c.held)}</p>
          <p class="tabular-nums">
            {plural(c.keys, "key")}
            <span class="text-secondary">{shareOf(c.keys, total)} of {formatCount(total)}</span>
            · {plural(c.entries, "register entry", "register entries")}
          </p>
          {#if causes(c).length > 0}
            <p class="mt-1.5 font-semibold">Of them</p>
            <table class="tabular-nums">
              <tbody>
                {#each causes(c) as cause (cause.text)}
                  <tr class="align-top">
                    <td class="pr-2 text-right">{formatCount(cause.keys)}</td>
                    <td class="text-secondary"
                      >{cause.text}{cause.detail === "" ? "" : `: ${cause.detail}`}</td
                    >
                  </tr>
                {/each}
              </tbody>
            </table>
          {/if}
          <p class="mt-1.5 font-semibold">By quarter</p>
          {@render quarterly(c.byQuarter)}
          <p class="mt-1.5 font-semibold">
            {c.examples.length === 1
              ? "Its one entry, and that entry's first key"
              : "The entries with the most, and the first key of each"}
          </p>
          <ul>
            {#each c.examples as example (example.id)}
              <li class="max-w-72">
                <p class="truncate">
                  {example.firm}
                  <span class="text-secondary tabular-nums">{plural(example.firmKeys, "key")}</span>
                </p>
                <p class="truncate pl-2 text-secondary">
                  {example.client}, {formatQuarter(example.quarter)}
                </p>
              </li>
            {/each}
          </ul>
        {/if}
      </div>
    {/if}
  </div>
</div>
