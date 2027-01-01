<script lang="ts">
  // One mark per firm: the officers it lists (x) against the client names on its returns for the
  // last four quarters (y), both on log scales, with a band beside each scale for the firms at zero.
  // A firm that named a client is a dot; one whose returns are all nil is a square in the band
  // beneath. The median of each band of officers runs over them as a stepped line. Every mark is
  // placed here in pixels, so that firms at the same pair of counts stand in a row instead of on top
  // of one another; LayerChart finds the mark under the pointer and shows the tooltip.
  import { scaleLog } from "d3-scale";
  import { Chart, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import ArrowKeys from "../ArrowKeys.svelte";
  import { COLOUR, POLICY_CONNECT, SQUARE, SQUARE_STEP, groupBy, logTicks } from "../data";
  import { firmShort, formatCount, formatDay, textWidth } from "../format";
  import Key from "../Key.svelte";
  import { ROOT } from "../Tip.svelte";
  import TipRows, { type TipText } from "../TipRows.svelte";
  import ZeroBand from "../ZeroBand.svelte";
  import { FEW, MANY, type Firm, type OfficersVsClients } from "./load";

  let { data }: { data: OfficersVsClients } = $props();

  const HEIGHT = 452;
  const padding = { left: 34, right: 14, top: 30, bottom: 46 };
  /** The breaks between a band at zero and its scale. */
  const GAP_Y = 14;
  const GAP_X = 10;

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
  /** The firm with the most client names. */
  const most = $derived(data.firms.toSorted((a, b) => b.names - a.names)[0]);
  const xMax = $derived(1.25 * (data.firms[0]?.officers ?? MANY));
  const yMax = $derived(1.4 * (most?.names ?? 1));
  const x = $derived(scaleLog().domain([0.62, xMax]).range([left, W]));
  const y = $derived(scaleLog().domain([0.8, yMax]).range([bottom, 0]));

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
    /** Half the mark's width: a dot's radius, or half a square's side. */
    readonly half: number;
  }
  // Firms with the same two counts share a cell. Its marks stand in a row, and a full row wraps to
  // the next, all kept to the half of the gap to each neighbouring whole number on either scale, so
  // that none is ever nearer another count than its own; where even that is too little, the rows are
  // squeezed. In the band at zero client names height means nothing, and the rows have all of it.
  const points = $derived.by((): Point[] => {
    // Half the clear space kept between the marks of two neighbouring counts.
    const margin = narrow ? 1 : 5;
    // The last square on each of three levels of the band beneath, from the right.
    const levels = [0, 11, -11].map((dy) => ({ dy, px: Infinity }));
    return [
      ...groupBy(data.firms, (f) => `${String(f.officers)}:${String(f.names)}`).values(),
    ].flatMap((cell): Point[] => {
      const k = cell[0]?.officers ?? 0;
      const names = cell[0]?.names ?? 0;
      const half = names === 0 ? SQUARE / 2 : R;
      const cx = k === 0 ? zeroW / 2 : x(k);
      // Out where every list of officers is a length of its own, two squares can still land on one
      // another (997 and 983 officers are 2 px apart): each takes the first level with room.
      if (names === 0 && k >= MANY)
        return cell.map((firm): Point => {
          const level = levels.find(({ px }) => px - cx >= SQUARE_STEP);
          if (level) level.px = cx;
          return { firm, px: cx, py: zeroY + (level?.dy ?? 0), half };
        });
      const step = names === 0 ? SQUARE_STEP : 2 * R + 1;
      const room = (gap: number): number => Math.max(0, gap - half - margin);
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
      const across = Math.floor((hi - lo) / step) + 1;
      const down = names === 0 ? cell.length : Math.floor((base - top) / step) + 1;
      const rows = Math.min(Math.ceil(cell.length / across), down);
      const perRow = Math.ceil(cell.length / rows);
      const dys = row(rows, top, base, step);
      return cell.map((firm, i): Point => {
        const r = Math.floor(i / perRow);
        const dx = row(Math.min(perRow, cell.length - r * perRow), lo, hi, step)[i % perRow] ?? 0;
        return { firm, px: cx + dx, py: cy + (dys[r] ?? 0), half };
      });
    });
  });

  /** A column for each number of officers, its firms from the top and, where level, the left. */
  const columns = $derived(
    [...groupBy(points, (p) => p.firm.officers)]
      .toSorted(([a], [b]) => a - b)
      .map(([, column]) => column.toSorted((a, b) => a.py - b.py || a.px - b.px)),
  );

  /** The stepped line: each band of officers from its left edge to its right, at its median. */
  const steps = $derived(
    data.bands.map((band, i) => {
      // A band ends halfway, on the log scale, between its last count and the next band's first.
      const edge = (from: number): number => x(Math.sqrt((from - 1) * from));
      const after = data.bands[i + 1];
      return {
        band,
        x0: i === 0 ? left : edge(band.from),
        x1: after === undefined ? W : edge(after.from),
        level: band.median < 1 ? zeroY : y(band.median),
      };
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

  /** The box of the firms that list many officers, and what it says over its right end. */
  const box = $derived({
    x: x(MANY) - 10,
    y: Math.min(zeroY, ...points.filter((p) => p.firm.officers >= MANY).map((p) => p.py)) - 12,
    text: `${formatCount(data.boxed.length)} firms list ${String(MANY)} or more`,
  });

  type Box = readonly [number, number, number, number];
  /**
   * How far a point is from a box, 0 inside it. Distance along the line of the text counts for a
   * third: a mark level with a label reads as its own from further off.
   */
  const gap = ([x0, y0, x1, y1]: Box, q: Point): number =>
    Math.hypot(Math.max(x0 - q.px, 0, q.px - x1) / 3, Math.max(y0 - q.py, 0, q.py - y1));
  // The outliers only: the firm the title names, the four longest lists of officers, the firm in the
  // box that named the most clients, the firm that named the most of all, and Policy Connect. Each
  // takes the first spot beside its mark that touches no other text and is nearer its own mark than
  // any other; failing that a spot clear of every mark above or below, with a line (`off`); and goes
  // without where there is none.
  const labels = $derived.by(() => {
    const taken: Box[] = [
      ...medians.map((m): Box => [m.x - m.w, m.y - 10, m.x, m.y + 3]),
      [W + 6 - textWidth(box.text), box.y - 20, W + 6, box.y - 5],
      ...steps.map((s): Box => [s.x0, s.level - 1, s.x1, s.level + 1]),
    ];
    const wanted = new Set([
      data.notable,
      ...data.firms.slice(0, 4),
      data.boxed.toSorted((a, b) => b.names - a.names)[0],
      most,
      data.firms.find((f) => f.id === POLICY_CONNECT.id),
    ]);
    return [...wanted].flatMap((firm) => {
      const point = points.find((p) => p.firm === firm);
      if (point === undefined) return [];
      const { px, py, half } = point;
      const w = textWidth(point.firm.short) + (firm === data.notable ? 5 : 0);
      const middle = Math.max(0, Math.min(px - w / 2, W + 6 - w));
      const spot = [
        { x: px + half + 4, y: py, off: false },
        { x: px - half - 4 - w, y: py, off: false },
        { x: px - w / 2, y: py - half - 9, off: false },
        { x: px - w / 2, y: py + half + 9, off: false },
        ...[-27, 27, -41, 41].map((dy) => ({ x: middle, y: py + dy, off: true })),
      ].find((at) => {
        const [x0, y0, x1, y1]: Box = [at.x, at.y - 7, at.x + w, at.y + 7];
        const clear = at.off ? half + 2 : gap([x0, y0, x1, y1], point) + 1.5;
        return (
          x0 >= 0 &&
          x1 <= W + 6 &&
          y0 >= 0 &&
          y1 <= H &&
          taken.every((b) => x1 < b[0] - 2 || x0 > b[2] + 2 || y1 < b[1] || y0 > b[3]) &&
          points.every((q) => q === point || gap([x0, y0, x1, y1], q) >= clear)
        );
      });
      if (spot === undefined) return [];
      taken.push([spot.x, spot.y - 7, spot.x + w, spot.y + 7]);
      return [{ ...spot, point, w }];
    });
  });

  const tip = ({ firm }: Point): TipText => ({
    title: firm.short,
    rows: [
      { label: "Officers listed", value: formatCount(firm.officers) },
      {
        label: `Client names, ${firm.quarters === 4 ? "last four quarters" : `${String(firm.quarters)} of the last four quarters`}`,
        value: formatCount(firm.names),
        colour: firm.names === 0 ? COLOUR.nil : COLOUR.named,
      },
      { label: "Returns, all years", value: formatCount(firm.returns) },
      { label: "of them nil", value: firm.nil === firm.returns ? "all" : formatCount(firm.nil) },
      { label: "Type as declared", value: firm.type },
      ...(firm.left && firm.ceased !== undefined
        ? [{ label: "Left the register", value: formatDay(firm.ceased) }]
        : []),
    ],
  });
</script>

<div class="font-chart space-y-3">
  <Key
    label="What a mark is"
    items={[
      {
        label: "Named clients",
        colour: COLOUR.named,
        mark: "dot",
        gloss: `A firm with a client name on a return for ${data.period}`,
      },
      {
        label: "Nil returns only",
        colour: COLOUR.nil,
        mark: "square",
        gloss: `A firm whose returns for ${data.period} are all nil`,
      },
      {
        label: "Median of its band",
        colour: COLOUR.reference,
        mark: "line",
        gloss: `Officers listed → median client names: ${data.bands.map((b) => `${b.label} → ${formatCount(b.median)}`).join(", ")}; dashed where a band has under ${String(FEW)} firms`,
      },
      { label: firmShort(POLICY_CONNECT.name), colour: COLOUR.policyConnect, mark: "ring" },
    ]}
  />
  <div style:height="{HEIGHT}px" bind:clientWidth={width}>
    {#if W > 0}
      <Chart
        data={points}
        x="px"
        xDomain={[0, W]}
        y="py"
        yDomain={[H, 0]}
        {padding}
        tooltipContext={{ mode: "quadtree", radius: 24 }}
      >
        {#snippet children({ context })}
          {@const hovered = points.find((p) => p === context.tooltip.data)}
          <!-- A square, or with its corners rounded right off a dot, `grow` px larger than the mark. -->
          {#snippet mark({ firm, px, py, half }: Point, grow: number, fill: string, stroke: string)}
            <rect
              x={px - half - grow}
              y={py - half - grow}
              width={2 * (half + grow)}
              height={2 * (half + grow)}
              rx={firm.names === 0 ? 0 : half + grow}
              {fill}
              {stroke}
              stroke-width={grow === 0 ? 0.75 : 2}
            />
          {/snippet}
          <Svg aria-hidden="true">
            <!-- The two bands at zero and the corner they share, apart from the log scales. -->
            <ZeroBand x={0} y={0} width={zeroW} height={bottom} tick="none" />
            <ZeroBand x={0} y={H - zeroH} width={zeroW} height={zeroH} tick="below" />
            <ZeroBand x={left} y={H - zeroH} width={W - left} height={zeroH} tick="none" />
            <text x="-7" y={zeroY} dy="0.32em" text-anchor="end" class="tick">0</text>
            {#each logTicks(yMax) as t (t)}
              <line x1="0" x2={zeroW} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
              <line x1={left} x2={W} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
              <text x="-7" y={y(t)} dy="0.32em" text-anchor="end" class="tick">{t}</text>
            {/each}
            {#each logTicks(xMax).filter((t) => !narrow || t <= 10 || Math.log10(t) % 1 === 0) as t (t)}
              <text x={x(t)} y={H + 16} text-anchor="middle" class="tick">{formatCount(t)}</text>
            {/each}
            <text x={-padding.left} y="-14" class="axis-title"
              >Client names, last four quarters (log scale)</text
            >
            <text x={W / 2} y={H + 40} text-anchor="middle" class="axis-title"
              >Directors or partners the firm lists (log scale)</text
            >

            <rect
              x={box.x}
              y={box.y}
              width={W + 8 - box.x}
              height={H + 4 - box.y}
              rx="6"
              fill="none"
              stroke={ink.mixed}
              stroke-dasharray="3 3"
            />
            <Annotation x={W + 6} y={box.y - 9} text={box.text} anchor="end" />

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
                {@render mark(p, 0, COLOUR.nil, ink.wash)}
              {:else}
                {@render mark(p, 0, COLOUR.named, ink.surface)}
              {/if}
              {#if p.firm.id === POLICY_CONNECT.id}
                {@render mark(p, 2.5, "none", COLOUR.policyConnect)}
              {/if}
            {/each}
            {#if hovered}
              {@render mark(hovered, 3, "none", ink.primary)}
            {/if}
            {#each medians as m (m.x)}
              <Annotation x={m.x} y={m.y} text={m.text} anchor="end" />
            {/each}
            <!-- The name of the firm under the pointer gives way to the tooltip, which says it. -->
            {#each labels.filter((l) => l.point !== hovered) as l (l.point.firm.id)}
              {@const side = Math.sign(l.y - l.point.py)}
              {#if l.off}
                <line
                  x1={l.point.px}
                  y1={l.point.py + side * (l.point.half + 1.5)}
                  x2={Math.max(l.x + 4, Math.min(l.point.px, l.x + l.w - 4))}
                  y2={l.y - side * 7}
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
          </Svg>
          <Tooltip.Root classes={ROOT}>
            {#snippet children({ data: point }: { data: Point })}
              <TipRows {...tip(point)} />
            {/snippet}
          </Tooltip.Root>
          <ArrowKeys
            label="Scatter of {data.firms
              .length} firms: officers listed against client names in the last four quarters, on log scales. The median is {data.bands
              .map((b) => `${formatCount(b.median)} names for ${b.label}`)
              .join(
                ', ',
              )} officers. Left and right arrows move between numbers of officers, up and down between the firms listing as many; the table view has every count."
            lines={columns}
            upright
            along={(p: Point) => p.py}
            at={context.tooltip.data ?? undefined}
            choose={(data: Point | undefined) => {
              if (data === undefined) context.tooltip.hide();
              else context.tooltip.show({ data });
            }}
            {tip}
          />
        {/snippet}
      </Chart>
    {/if}
  </div>
</div>
