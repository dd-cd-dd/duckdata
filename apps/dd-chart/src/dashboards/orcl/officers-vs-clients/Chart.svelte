<script lang="ts">
  // One mark per firm: the officers it lists today (x) against the client names on its last four
  // returns (y), both on log scales, with a band beside each scale for the firms at zero. A firm
  // that named a client is a dot; one whose returns are all nil is a square in the band beneath.
  // Over them runs the median of each band of officers as a stepped line: a weak rise, then a fall
  // to zero inside the box of the firms with the longest lists. Every mark's place is worked out
  // here in pixels, so that firms at the same pair of counts stand in a row instead of on top of
  // one another; LayerChart lays the chart out, finds the mark under the pointer and shows the
  // tooltip.
  import { scaleLog } from "d3-scale";
  import { Chart, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR, LATEST_FOUR, POLICY_CONNECT, logTicks } from "../data";
  import { firmShort, formatCount, formatPercentWhole, formatQuarters, textWidth } from "../format";
  import Key from "../Key.svelte";
  import { ROOT } from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import ZeroBand, { SQUARE as ZERO_SQUARE, SQUARE_STEP as ZERO_STEP } from "../ZeroBand.svelte";
  import { FEW, MANY, type Firm, type OfficersVsClients } from "./load";

  let { data }: { data: OfficersVsClients } = $props();

  // The lint's types do not reach a component's module exports: Number() gives it the two as numbers.
  const SQUARE = Number(ZERO_SQUARE);
  const SQUARE_STEP = Number(ZERO_STEP);
  const HEIGHT = 452;
  const padding = { left: 34, right: 14, top: 30, bottom: 46 };
  /** The breaks between a band at zero and its scale. */
  const GAP_Y = 14;
  const GAP_X = 10;
  const LINE = 14;
  const Y_TICKS = logTicks(100);

  let width = $state(0);
  const narrow = $derived(width < 560);
  const W = $derived(Math.max(0, width - padding.left - padding.right));
  const H = HEIGHT - padding.top - padding.bottom;
  const R = $derived(narrow ? 3 : 3.5);
  /** The band of firms that list no officer. */
  const zeroW = $derived(narrow ? 22 : 30);
  const left = $derived(zeroW + GAP_X);
  /**
   * The band of firms that named no client: deeper on a phone, where the counts of officers stand
   * too close for a row of squares and they go in a column.
   */
  const zeroH = $derived(narrow ? 52 : 36);
  const bottom = $derived(H - zeroH - GAP_Y);
  /** The middle of the band beneath: where zero client names is. */
  const zeroY = $derived(H - zeroH / 2);
  const x = $derived(scaleLog().domain([0.62, 1250]).range([left, W]));
  const y = $derived(scaleLog().domain([0.8, 160]).range([bottom, 0]));
  const xTicks = $derived(logTicks(1000).filter((t) => !narrow || Math.log10(t) % 1 === 0));

  /** `n` offsets along a row, a `step` apart and centred where there is room in [lo, hi], squeezed into it where not. */
  const row = (n: number, lo: number, hi: number, step: number): number[] => {
    const s = n > 1 ? Math.min(step, (hi - lo) / (n - 1)) : 0;
    const start = Math.max(lo, Math.min((-(n - 1) * s) / 2, hi - (n - 1) * s));
    return Array.from({ length: n }, (_, i) => start + i * s);
  };

  interface Point {
    readonly firm: Firm;
    readonly px: number;
    readonly py: number;
    /** `py` from the bottom, for LayerChart's y scale. */
    readonly up: number;
    /** Half the mark's width: a dot's radius, or half a square's side. */
    readonly half: number;
  }
  // Firms with the same two counts share a cell. Its marks stand in a row, and a full row wraps to
  // the next, all kept to the half of the gap to each neighbouring whole number on either scale, so
  // that none is ever nearer another count than its own; where even that is too little, the rows are
  // squeezed. In the band at zero client names height means nothing, and the rows have all of it.
  const points = $derived.by((): Point[] => {
    if (W <= 0) return [];
    // Half the clear space kept between the marks of two neighbouring counts.
    const margin = narrow ? 1 : 5;
    const laid = data.cells.flatMap((cell): Point[] => {
      const k = cell[0]?.officers ?? 0;
      const names = cell[0]?.names ?? 0;
      const half = names === 0 ? SQUARE / 2 : R;
      const step = names === 0 ? SQUARE_STEP : 2 * R + 1;
      const room = (gap: number): number => Math.max(0, gap - half - margin);
      const cx = k === 0 ? zeroW / 2 : x(k);
      const [lo, hi] =
        k === 0
          ? [-room(zeroW / 2), room(zeroW / 2)]
          : [-room(k === 1 ? cx - left : (cx - x(k - 1)) / 2), room((x(k + 1) - cx) / 2)];
      const cy = names === 0 ? zeroY : y(names);
      const [top, base] =
        names === 0
          ? [-(zeroH / 2 - half - 2), zeroH / 2 - half - 2]
          : [
              -room((cy - y(names + 1)) / 2),
              room(names === 1 ? bottom - cy : (y(names - 1) - cy) / 2),
            ];
      const across = Math.max(1, Math.floor((hi - lo) / step) + 1);
      const down = Math.max(1, Math.floor((base - top) / step) + 1);
      const rows = Math.min(Math.ceil(cell.length / across), names === 0 ? cell.length : down);
      const perRow = Math.ceil(cell.length / rows);
      const dys = row(rows, top, base, step);
      return cell.map((firm, i): Point => {
        const r = Math.floor(i / perRow);
        const dx = row(Math.min(perRow, cell.length - r * perRow), lo, hi, step)[i % perRow] ?? 0;
        const py = cy + (dys[r] ?? 0);
        return { firm, px: cx + dx, py, up: H - py, half };
      });
    });
    // Out where every list of officers is a length of its own, two squares in the band beneath can
    // still land on one another (997 and 983 officers are 2 px apart): those stand one above the other.
    const lone = laid
      .map((p, at) => ({ p, at }))
      .filter(({ p }) => p.firm.names === 0 && p.firm.officers >= MANY)
      .toSorted((a, b) => a.p.px - b.p.px);
    const pys = laid.map((p) => p.py);
    for (let i = 0; i < lone.length;) {
      let j = i + 1;
      while (j < lone.length && (lone[j]?.p.px ?? 0) - (lone[j - 1]?.p.px ?? 0) < SQUARE_STEP)
        j += 1;
      const stack = lone.slice(i, j);
      const dys = row(stack.length, -(zeroH / 2 - 6), zeroH / 2 - 6, 17);
      stack.forEach(({ at }, n) => (pys[at] = zeroY + (dys[n] ?? 0)));
      i = j;
    }
    return laid.map((p, at) => {
      const py = pys[at] ?? p.py;
      return { ...p, py, up: H - py };
    });
  });

  type Box = readonly [number, number, number, number];

  /** The stepped line: each band of officers from its left edge to its right, at its median. */
  const steps = $derived(
    data.bands.map((band, i) => {
      const before = data.bands[i - 1];
      const after = data.bands[i + 1];
      // A band ends halfway, on the log scale, between its last count and the next band's first.
      const x0 = before === undefined ? left : x(Math.sqrt((band.from - 1) * band.from));
      const x1 = after === undefined ? W : x(Math.sqrt(after.from * (after.from - 1)));
      return { band, x0, x1, level: band.median < 1 ? zeroY : y(band.median) };
    }),
  );
  // Three of the medians are written on the line, enough to read its shape by: the first, the
  // highest and the last (which a phone leaves to the band's own 0). Each stands at the end of its
  // step that is clear of the next one, and all go without where a step is too short for its own.
  const medians = $derived.by(() => {
    const peak = steps.toSorted((a, b) => b.band.median - a.band.median)[0];
    const written = steps
      .filter((s, i) => i === 0 || (i === steps.length - 1 && !narrow) || s === peak)
      .map((s) => {
        const next = steps[steps.indexOf(s) + 1];
        const text = `${narrow ? "" : "median "}${formatCount(s.band.median)}`;
        const w = textWidth(text);
        // The last stands past the foot of its riser, in the break over the band at zero where it
        // is there; one before a rise, under the step's end; any other, over it.
        const [x, y] =
          next === undefined
            ? [s.x0 + 6 + w, s.level === zeroY ? H - zeroH - 3 : s.level - 6]
            : [s.x1 - 5, next.level < s.level ? s.level + 14 : s.level - 6];
        return { text, x, y, w, room: s.x1 - s.x0 };
      });
    return written.every((m) => m.w + 8 <= m.room) ? written : [];
  });

  const boxed = (f: Firm): boolean => f.officers >= MANY;
  /** The box of the firms that list many officers, drawn by that rule: before any label asks for more. */
  const tight = $derived.by(() => {
    const inside = points.filter((p) => boxed(p.firm));
    if (inside.length === 0) return undefined;
    return {
      x0: x(MANY) - 10,
      y0: Math.min(...inside.map((p) => p.py)) - 12,
      x1: W + 8,
      y1: H + 4,
    };
  });
  /** What the firms in it come to between them. */
  const total = $derived.by(() => {
    const { firms, officers, names, top } = data.boxed;
    return [
      `${formatCount(firms.length)} firms list ${String(MANY)} or more:`,
      `${formatCount(officers)} of the ${formatCount(data.officers)} officers (${formatPercentWhole(officers / data.officers)}),`,
      `and ${formatCount(names)} client names${top === undefined || top.names === 0 ? "" : `, ${formatCount(top.names)} of them ${top.short}’s`}`,
    ];
  });
  /** That, over the box where the plot has the room; on a phone the table's caption has it. */
  const heading = $derived.by(() => {
    if (tight === undefined || narrow) return undefined;
    const [first = "", second = "", third = ""] = total;
    const lines = W >= 820 ? [`${first} ${second}`, third] : [first, second, third];
    const last = tight.y0 - 9;
    const top = last - (lines.length - 1) * LINE;
    const w = Math.max(...lines.map(textWidth));
    const box: Box = [W + 6 - w, top - 11, W + 6, last + 4];
    return { lines, x: W + 6, y: top, box };
  });

  interface Label {
    readonly point: Point;
    /** The text's left end, its middle line and its width. */
    readonly x: number;
    readonly y: number;
    readonly w: number;
    /** Stood off from its mark, with a line to it, where no spot beside the mark is its alone. */
    readonly off: boolean;
  }
  /**
   * How far a point is from a box, 0 inside it. With `level` above 1, distance along the line of the
   * text counts for that much less: a mark level with a label reads as its own from further off.
   */
  const gap = ([x0, y0, x1, y1]: Box, q: Point, level = 1): number =>
    Math.hypot(Math.max(x0 - q.px, 0, q.px - x1) / level, Math.max(y0 - q.py, 0, q.py - y1));
  const apart = (a: Box, b: Box): boolean =>
    a[2] < b[0] - 2 || a[0] > b[2] + 2 || a[3] < b[1] || a[1] > b[3];
  // The outliers only: the firm the title names, the four longest lists of officers, the firm in the
  // box that named the most clients, the firm that named the most of all, and Policy Connect. Each
  // takes the first spot beside its mark that touches no note or label and is nearer its own mark
  // than any other, so that no label can be read as a neighbour's; failing that a spot clear of
  // every mark above or below, with a line; and goes without where there is none. The dashed box is
  // settled with them. The firms in it go first and keep their labels in it: the box grows to the
  // left to take one in, and upwards where its heading is not standing on it, as long as it
  // swallows no other firm's mark and nothing written. Every other label stays out of it.
  const layout = $derived.by(() => {
    const wanted = [
      data.notable,
      ...data.firms.slice(0, 4),
      data.boxed.top,
      data.most,
      data.firms.find((f) => f.id === POLICY_CONNECT.id),
    ].filter((f, i, all) => f !== undefined && all.indexOf(f) === i);
    const written: Box[] = medians.map((m) => [m.x - m.w, m.y - 10, m.x, m.y + 3]);
    const taken: Box[] = [...written, ...(heading ? [heading.box] : [])];
    const labels: Label[] = [];
    let bracket = tight;
    for (const point of points
      .filter((p) => wanted.includes(p.firm))
      .toSorted(
        (a, b) =>
          Number(boxed(b.firm)) - Number(boxed(a.firm)) ||
          wanted.indexOf(a.firm) - wanted.indexOf(b.firm),
      )) {
      const { px, py, half } = point;
      const w = textWidth(point.firm.short) + (point.firm === data.notable ? 5 : 0);
      const beside: (readonly [number, number])[] = [
        [px + half + 4, py],
        [px - half - 4 - w, py],
        [px - w / 2, py - half - 9],
        [px - w / 2, py + half + 9],
        [px + half, py - 11],
        [px + half, py + 11],
        [px - half - w, py - 11],
        [px - half - w, py + 11],
      ];
      const off = [24, -24, 38, -38].map(
        (dy) =>
          [Math.max(0, Math.min(px - w / 2, W + 6 - w)), py - Math.sign(dy) * half - dy] as const,
      );
      const spot = [
        ...beside.map(([x, y]) => ({ point, x, y, w, off: false })),
        ...off.map(([x, y]) => ({ point, x, y, w, off: true })),
      ]
        .map((label) => {
          const box: Box = [label.x, label.y - 7, label.x + w, label.y + 7];
          // The dashed box as it would be with this label in it.
          const grown =
            bracket && boxed(point.firm)
              ? {
                  ...bracket,
                  x0: Math.min(bracket.x0, box[0] - 5),
                  y0: Math.min(bracket.y0, box[1] - 4),
                }
              : bracket;
          return { label, box, grown };
        })
        .find(({ label, box, grown }) => {
          const clear = label.off ? half + 2 : gap(box, point) + 1.5;
          const frame: Box | undefined = grown && [grown.x0, grown.y0, grown.x1, grown.y1];
          return (
            box[0] >= 0 &&
            box[2] <= W + 6 &&
            box[1] >= 0 &&
            box[3] <= H &&
            taken.every((b) => apart(box, b)) &&
            points.every((q) => q === point || gap(box, q, 3) >= clear) &&
            (frame === undefined ||
              (boxed(point.firm)
                ? (heading === undefined || grown?.y0 === tight?.y0) &&
                  written.every((b) => apart(frame, b) || !apart(b, [tight?.x0 ?? 0, 0, W, H])) &&
                  points.every((q) => boxed(q.firm) || gap(frame, q) > q.half + 2)
                : apart(box, frame)))
          );
        });
      if (spot !== undefined) {
        labels.push(spot.label);
        taken.push(spot.box);
        bracket = spot.grown;
      }
    }
    return { labels, bracket };
  });

  /** Whether Policy Connect's ring has no name beside it: the key then says whose it is. */
  const ringed = $derived(
    points.some((p) => p.firm.id === POLICY_CONNECT.id) &&
      !layout.labels.some((l) => l.point.firm.id === POLICY_CONNECT.id),
  );

  /** "all 44" for the tooltip's count of nil returns. */
  const nilText = (f: Firm): string =>
    f.nil === 0 ? "none" : f.nil === f.returns ? `all ${formatCount(f.nil)}` : formatCount(f.nil);
  const period = formatQuarters(LATEST_FOUR[0], LATEST_FOUR[3]);
</script>

<div class="font-chart space-y-3">
  <Key
    label="What a mark is"
    items={[
      {
        label: "Named clients",
        colour: COLOUR.named,
        mark: "dot",
        gloss: `A firm with a client name on a return for ${period}`,
      },
      {
        label: "Nil returns only",
        colour: COLOUR.nil,
        mark: "square",
        gloss: `A firm whose returns for ${period} are all nil: ${formatCount(data.none.firms)} firms, ${formatCount(data.none.allFour)} of them with all four returns`,
      },
      {
        label: "Median of its band",
        colour: COLOUR.reference,
        mark: "line",
        gloss: `The median number of client names among the firms that list ${data.bands.map((b) => b.label).join(", ")} officers; dashed where a band has under ${String(FEW)} firms`,
      },
      ...(ringed
        ? [
            {
              label: firmShort(POLICY_CONNECT.name),
              colour: COLOUR.policyConnect,
              mark: "ring",
            } as const,
          ]
        : []),
    ]}
  />
  <div
    style:height="{HEIGHT}px"
    bind:clientWidth={width}
    role="img"
    aria-label="Scatter of {formatCount(
      data.firms.length,
    )} firms: officers listed today against client names on the last four returns, on log scales. The median rises from {formatCount(
      data.bands[0]?.median ?? 0,
    )} names for firms that list one officer to {formatCount(
      Math.max(...data.bands.map((b) => b.median)),
    )}, and is {formatCount(data.bands.at(-1)?.median ?? 0)} for the {formatCount(
      data.boxed.firms.length,
    )} firms that list {MANY} or more; the table view has every count."
  >
    {#if W > 0}
      <Chart
        data={[...points]}
        x="px"
        xDomain={[0, W]}
        y="up"
        yDomain={[0, H]}
        {padding}
        tooltipContext={{ mode: "quadtree", radius: 24 }}
      >
        {#snippet children({ context })}
          {@const hovered = points.find((p) => p === context.tooltip.data)}
          <Svg>
            <!-- The two bands at zero and the corner they share, apart from the log scales. -->
            <ZeroBand x={0} y={0} width={zeroW} height={bottom} tick="none" />
            <ZeroBand x={0} y={H - zeroH} width={zeroW} height={zeroH} tick="below" />
            <ZeroBand x={left} y={H - zeroH} width={W - left} height={zeroH} tick="none" />
            <text x="-7" y={zeroY} dy="0.32em" text-anchor="end" class="tick">0</text>
            {#each Y_TICKS as t (t)}
              <line x1="0" x2={zeroW} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
              <line x1={left} x2={W} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
              <text x="-7" y={y(t)} dy="0.32em" text-anchor="end" class="tick">{t}</text>
            {/each}
            {#each xTicks as t (t)}
              <text x={x(t)} y={H + 16} text-anchor="middle" class="tick">{formatCount(t)}</text>
            {/each}
            <text x={-padding.left} y="-14" class="axis-title"
              >Client names on {narrow ? "the" : "its"} last four returns (log scale)</text
            >
            <text x={W / 2} y={H + 40} text-anchor="middle" class="axis-title"
              >Directors or partners {narrow ? "listed" : "the firm lists"} today (log scale)</text
            >

            {#if layout.bracket}
              <rect
                x={layout.bracket.x0}
                y={layout.bracket.y0}
                width={layout.bracket.x1 - layout.bracket.x0}
                height={layout.bracket.y1 - layout.bracket.y0}
                rx="6"
                fill="none"
                stroke={ink.mixed}
                stroke-dasharray="3 3"
              />
            {/if}

            <!-- The median of each band, under the marks so that every firm stays whole. -->
            <g fill="none" stroke={COLOUR.reference} stroke-width="2" pointer-events="none">
              {#each steps as s, i (s.band.from)}
                {@const next = steps[i + 1]}
                <line
                  x1={s.x0}
                  x2={s.x1}
                  y1={s.level}
                  y2={s.level}
                  stroke-dasharray={s.band.few ? "5 4" : undefined}
                  stroke-linecap={s.band.few ? "butt" : "square"}
                />
                {#if next}
                  <line x1={s.x1} x2={s.x1} y1={s.level} y2={next.level} stroke-linecap="square" />
                {/if}
              {/each}
            </g>

            {#each points as p (p.firm.id)}
              {#if p.firm.names === 0}
                <rect
                  x={p.px - SQUARE / 2}
                  y={p.py - SQUARE / 2}
                  width={SQUARE}
                  height={SQUARE}
                  fill={COLOUR.nil}
                  stroke={ink.wash}
                  stroke-width="0.75"
                />
              {:else}
                <circle
                  cx={p.px}
                  cy={p.py}
                  r={R}
                  fill={COLOUR.named}
                  stroke={ink.surface}
                  stroke-width="0.75"
                />
                {#if p.firm.id === POLICY_CONNECT.id}
                  <circle
                    cx={p.px}
                    cy={p.py}
                    r={R + 2.5}
                    fill="none"
                    stroke={COLOUR.policyConnect}
                    stroke-width="2"
                  />
                {/if}
              {/if}
            {/each}
            {#each medians as m (m.x)}
              <text
                x={m.x}
                y={m.y}
                text-anchor="end"
                class="mark-label"
                font-weight="600"
                fill={ink.primary}
                paint-order="stroke"
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round">{m.text}</text
              >
            {/each}
            {#if hovered}
              {#if hovered.firm.names === 0}
                <rect
                  x={hovered.px - SQUARE / 2 - 2.5}
                  y={hovered.py - SQUARE / 2 - 2.5}
                  width={SQUARE + 5}
                  height={SQUARE + 5}
                  fill="none"
                  stroke={ink.primary}
                  stroke-width="2"
                />
              {:else}
                <circle
                  cx={hovered.px}
                  cy={hovered.py}
                  r={R + 3}
                  fill="none"
                  stroke={ink.primary}
                  stroke-width="2"
                />
              {/if}
            {/if}
            <!-- The name of the firm under the pointer gives way to the tooltip, which says it. -->
            {#each layout.labels.filter((l) => l.point !== hovered) as l (l.point.firm.id)}
              {@const above = l.y < l.point.py}
              {#if l.off}
                <line
                  x1={l.point.px}
                  y1={l.point.py + (above ? -l.point.half - 1.5 : l.point.half + 1.5)}
                  x2={Math.max(l.x + 4, Math.min(l.point.px, l.x + l.w - 4))}
                  y2={l.y + (above ? 7 : -7)}
                  stroke={ink.secondary}
                  stroke-width="0.75"
                />
              {/if}
              <text
                x={l.x}
                y={l.y}
                dy="0.32em"
                class="mark-label"
                font-weight={l.point.firm === data.notable ? 700 : 400}
                fill={ink.primary}
                paint-order="stroke"
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round">{l.point.firm.short}</text
              >
            {/each}
            {#if heading}
              <Annotation x={heading.x} y={heading.y} text={heading.lines} anchor="end" />
            {/if}
          </Svg>
          <Tooltip.Root classes={ROOT}>
            {#snippet children({ data: { firm } }: { data: Point })}
              <TipRows
                title={firm.short}
                rows={[
                  { label: "Officers listed today", value: formatCount(firm.officers) },
                  {
                    label: "Names, last four returns",
                    value: formatCount(firm.names),
                    colour: firm.names === 0 ? COLOUR.nil : COLOUR.named,
                  },
                  { label: "Returns filed, all years", value: formatCount(firm.returns) },
                  { label: "of them nil", value: nilText(firm) },
                  { label: "Type as declared", value: firm.type === "" ? "none" : firm.type },
                ]}
              />
            {/snippet}
          </Tooltip.Root>
        {/snippet}
      </Chart>
    {/if}
  </div>
</div>
