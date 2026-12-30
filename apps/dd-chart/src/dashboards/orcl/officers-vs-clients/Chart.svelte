<script lang="ts">
  // One dot per register entry: the officers it lists (x) against the client names it has ever
  // declared (y), both on log scales, with a band beside each scale for the entries at zero. Every
  // dot's place is worked out here in pixels, so that entries at the same pair of counts stand in a
  // row instead of on top of one another; LayerChart lays the chart out, finds the dot under the
  // pointer and shows the tooltip.
  import { scaleLog } from "d3-scale";
  import { Chart, Svg, Tooltip } from "layerchart";
  import { ink, palette } from "../../../palette";
  import { POLICY_CONNECT } from "../data";
  import { formatCount, formatQuarter, formatQuarters, plural, textWidth } from "../format";
  import { ROOT } from "../Tip.svelte";
  import { MANY, type Firm, type Group, type OfficersVsClients } from "./load";

  let { data }: { data: OfficersVsClients } = $props();

  /**
   * Companies are the mass, in grey: the ink of a mark, sheer, so that a crowd reads darker than a
   * dot alone. Partnerships are the story and take the one hue, the dashboard's next after the
   * outcomes' and the shared clients'. The six individuals and others carry none of it: a ring.
   */
  const PAINT: Readonly<
    Record<Group, { label: string; fill: string; opacity: number; stroke: string }>
  > = {
    company: { label: "Company", fill: ink.mixed, opacity: 0.6, stroke: "none" },
    partnership: {
      label: "Partnership",
      fill: palette.categorical[3],
      opacity: 0.9,
      stroke: ink.primary,
    },
    other: { label: "Individual or other", fill: ink.hollow, opacity: 1, stroke: ink.primary },
  };
  const ORDER: readonly Group[] = ["company", "other", "partnership"];
  const X_TICKS = [1, 2, 3, 5, 10, 20, 50, 100, 200, 500, 1000];
  const X_TICKS_NARROW = [1, 2, 3, 10, 100, 1000];
  const Y_TICKS = [1, 2, 5, 10, 20, 50, 100, 200, 500];
  const HEIGHT = 480;
  const padding = { left: 34, right: 12, top: 30, bottom: 46 };
  /** The band of entries that have never named a client, and the break between it and the scale. */
  const NONE_H = 36;
  const GAP_Y = 20;
  const GAP_X = 10;
  const LINE = 14;

  let width = $state(0);
  const narrow = $derived(width < 560);
  const W = $derived(Math.max(0, width - padding.left - padding.right));
  const H = HEIGHT - padding.top - padding.bottom;
  const R = $derived(narrow ? 3 : 3.5);
  /** The band of entries that list no officer. */
  const noneW = $derived(narrow ? 22 : 30);
  const left = $derived(noneW + GAP_X);
  const bottom = H - NONE_H - GAP_Y;
  const x = $derived(scaleLog().domain([0.62, 1250]).range([left, W]));
  const y = scaleLog().domain([0.8, 700]).range([bottom, 0]);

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
  }
  // Entries with the same two counts share a cell. Its dots stand in a row, and a full row wraps to
  // the next, all kept to the half of the gap to each neighbouring whole number on either scale, so
  // that none is ever nearer another count than its own; where even that is too little, the rows are
  // squeezed. In the band at zero clients height means nothing, and the rows have all of it.
  const points = $derived.by((): Point[] => {
    if (W <= 0) return [];
    const step = 2 * R + 1;
    // Half the clear space kept between the dots of two neighbouring counts.
    const margin = narrow ? 1 : 5;
    const room = (gap: number): number => Math.max(0, gap - R - margin);
    return data.cells.flatMap((cell): Point[] => {
      const k = cell[0]?.officers ?? 0;
      const clients = cell[0]?.clients ?? 0;
      const cx = k === 0 ? noneW / 2 : x(k);
      const [lo, hi] =
        k === 0
          ? [-room(noneW / 2), room(noneW / 2)]
          : [-room(k === 1 ? cx - left : (cx - x(k - 1)) / 2), room((x(k + 1) - cx) / 2)];
      const cy = clients === 0 ? H - NONE_H / 2 : y(clients);
      const [top, base] =
        clients === 0
          ? [-(NONE_H / 2 - R - 2), NONE_H / 2 - R - 2]
          : [
              -room((cy - y(clients + 1)) / 2),
              room(clients === 1 ? bottom - cy : (y(clients - 1) - cy) / 2),
            ];
      const across = Math.max(1, Math.floor((hi - lo) / step) + 1);
      const down = Math.max(1, Math.floor((base - top) / step) + 1);
      const rows = Math.min(Math.ceil(cell.length / across), clients === 0 ? cell.length : down);
      const perRow = Math.ceil(cell.length / rows);
      const dys = row(rows, top, base, step);
      return cell.map((firm, i): Point => {
        const r = Math.floor(i / perRow);
        const dx = row(Math.min(perRow, cell.length - r * perRow), lo, hi, step)[i % perRow] ?? 0;
        const py = cy + (dys[r] ?? 0);
        return { firm, px: cx + dx, py, up: H - py };
      });
    });
  });
  // Grey first, so the few coloured dots are drawn over the crowd.
  const drawn = $derived(
    points.toSorted((a, b) => ORDER.indexOf(a.firm.group) - ORDER.indexOf(b.firm.group)),
  );

  type Box = readonly [number, number, number, number];
  interface Note {
    readonly lines: readonly string[];
    /** The right end of every line, and the first line's middle. */
    readonly x: number;
    readonly y: number;
    readonly box: Box;
  }
  /** `text` on a line for each of its own, broken again wherever `max` px asks for it, its right edge at `x` and its last line's middle at `y`. */
  const note = (text: string, max: number, x: number, y: number, up: boolean): Note => {
    const lines = text.split("\n").flatMap((part) =>
      part.split(" ").reduce<string[]>((done, word) => {
        const last = done.at(-1);
        return last !== undefined && textWidth(`${last} ${word}`) <= max
          ? [...done.slice(0, -1), `${last} ${word}`]
          : [...done, word];
      }, []),
    );
    const top = up ? y - (lines.length - 1) * LINE : y;
    const w = Math.max(...lines.map(textWidth));
    return { lines, x, y: top, box: [x - w, top - 7, x, top + (lines.length - 1) * LINE + 7] };
  };

  const boxed = (f: Firm): boolean => data.listers.firms.includes(f);
  /** The corner of many officers and few clients: a box round its dots, before any label asks for more. */
  const tight = $derived.by(() => {
    const inside = points.filter((p) => boxed(p.firm));
    if (inside.length === 0) return undefined;
    return {
      x0: Math.min(...inside.map((p) => p.px)) - 12,
      y0: Math.min(...inside.map((p) => p.py)) - 12,
      x1: W + 6,
      y1: H + 5,
    };
  });
  /** What the firms in it come to between them: the title's numbers. */
  const listers = $derived(
    `${formatCount(data.listers.officers)} of ${narrow ? "the register's " : ""}${formatCount(data.officers)} officers listed, ${plural(data.listers.clients, "client name")} in all`,
  );
  /** That, above the box where the plot has the room; on a phone it goes under the chart. */
  const heading = $derived(
    tight && !narrow
      ? note(
          `${data.listers.kind.charAt(0).toUpperCase()}${data.listers.kind.slice(1)}:\n${listers}`,
          340,
          W + 4,
          tight.y0 - 12,
          true,
        )
      : undefined,
  );
  /**
   * The corner of many of both, which is all but empty. On a phone its note shares the top of the
   * plot with the name of the entry with the most clients, and is wrapped to what that leaves.
   */
  const corner = $derived.by(() => {
    const top = points.find(
      (p) => p.firm.clients === Math.max(...data.firms.map((f) => f.clients)),
    );
    const spare = top ? W - 8 - (top.px + R + 4 + textWidth(top.firm.short)) : W;
    return note(
      `${narrow ? `${String(MANY)}+ officers and ${String(MANY)}+` : `${String(MANY)} or more officers and ${String(MANY)} or more`} client names: ${data.both.length === 1 ? "one firm" : plural(data.both.length, "firm")}`,
      narrow ? (spare >= 84 ? Math.min(132, spare) : 132) : 400,
      W - 2,
      8,
      false,
    );
  });
  /** The band at zero clients, named in the break above it: in as many words as fit before the box. */
  const never = $derived.by(() => {
    const room = (tight?.x0 ?? W) - 6 - left;
    return (
      [
        `${plural(data.never, "entry", "entries")} have never named a client`,
        `Never named a client: ${formatCount(data.never)}`,
        `No client named: ${formatCount(data.never)}`,
      ].find((text) => textWidth(text) <= room) ?? formatCount(data.never)
    );
  });

  interface Label {
    readonly point: Point;
    /** The text's left end, its middle line and its width. */
    readonly x: number;
    readonly y: number;
    readonly w: number;
    /** Stood off from its dot, with a line to it, where no spot beside the dot is its alone. */
    readonly off: boolean;
  }
  /**
   * How far a point is from a box, 0 inside it. With `level` above 1, distance along the line of the
   * text counts for that much less: a dot level with a label reads as its own from further off.
   */
  const gap = ([x0, y0, x1, y1]: Box, q: Point, level = 1): number =>
    Math.hypot(Math.max(x0 - q.px, 0, q.px - x1) / level, Math.max(y0 - q.py, 0, q.py - y1));
  const apart = (a: Box, b: Box): boolean =>
    a[2] < b[0] - 2 || a[0] > b[2] + 2 || a[3] < b[1] || a[1] > b[3];
  // The outliers only: the entry the title names, any with many of both, then whoever is furthest
  // out on either scale. Each takes the first spot beside its dot that touches no note or label and
  // is nearer its own dot than any other, so that no label can be read as a neighbour's; failing
  // that a spot clear of every dot above or below, with a line; and goes without where there is none.
  // The dashed box is settled with them. The firms in it go first and keep their labels in it: the
  // box grows to the left to take one in, and upwards where its heading is not standing on it, as
  // long as it swallows no other entry's dot and nothing written. Every other label stays out of it.
  const layout = $derived.by(() => {
    const mostClients = data.firms.toSorted((a, b) => b.clients - a.clients).slice(0, 3);
    const far = (f: Firm) => Math.max(Math.log(f.officers + 1) / 7, Math.log(f.clients + 1) / 6.3);
    const wanted = [
      data.notable,
      ...data.both,
      ...data.firms
        .filter((f) => f.officers >= MANY || mostClients.includes(f))
        .toSorted((a, b) => far(b) - far(a)),
    ]
      .filter((f, i, all) => all.indexOf(f) === i)
      .slice(0, narrow ? 10 : undefined);
    const written: Box[] = [
      corner.box,
      [left, bottom + 2, left + textWidth(never), bottom + GAP_Y - 2],
    ];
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
      const { px, py } = point;
      const w = textWidth(point.firm.short) + (point.firm === data.notable ? 4 : 0);
      const beside: (readonly [number, number])[] = [
        [px + R + 4, py],
        [px - R - 4 - w, py],
        [px - w / 2, py - R - 9],
        [px - w / 2, py + R + 9],
        [px + R, py - 11],
        [px + R, py + 11],
        [px - R - w, py - 11],
        [px - R - w, py + 11],
      ];
      const off = [24, -24, 38, -38].map(
        (dy) =>
          [Math.max(0, Math.min(px - w / 2, W + 4 - w)), py - Math.sign(dy) * R - dy] as const,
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
          const clear = label.off ? R + 2 : gap(box, point) + 1.5;
          const frame: Box | undefined = grown && [grown.x0, grown.y0, grown.x1, grown.y1];
          return (
            box[0] >= 0 &&
            box[2] <= W + 4 &&
            box[1] >= 0 &&
            box[3] <= H &&
            taken.every((b) => apart(box, b)) &&
            points.every((q) => q === point || gap(box, q, 3) >= clear) &&
            (frame === undefined ||
              (boxed(point.firm)
                ? (heading === undefined || grown?.y0 === tight?.y0) &&
                  written.every((b) => apart(frame, b)) &&
                  points.every((q) => boxed(q.firm) || gap(frame, q) > R + 2)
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

  /** "44, all of them" for the tooltip's count of nil quarters. */
  const nilText = (f: Firm): string =>
    f.nil === 0 ? "none" : f.nil === f.quarters ? `all ${formatCount(f.nil)}` : formatCount(f.nil);
</script>

{#snippet dot(group: Group, r: number)}
  <circle
    {r}
    fill={PAINT[group].fill}
    fill-opacity={PAINT[group].opacity}
    stroke={PAINT[group].stroke}
  />
{/snippet}
<!-- The key's swatches are the dots themselves, outline and all, which a flat swatch cannot show. -->
<ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="Type the entry declared">
  {#each ORDER.toReversed() as g (g)}
    <li class="inline-flex items-center gap-1.5">
      <svg width="10" height="10" viewBox="-5 -5 10 10" class="shrink-0" aria-hidden="true">
        {@render dot(g, 4)}
      </svg>
      {PAINT[g].label} ({formatCount(data.groups[g])})
    </li>
  {/each}
</ul>

<div
  class="font-chart"
  style:height="{HEIGHT}px"
  bind:clientWidth={width}
  role="img"
  aria-label="Scatter of {data.firms
    .length} register entries: officers listed against client names ever declared, on log scales. Firms with hundreds of partners have named few clients or none; the table view has every count."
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
          <rect x="0" y="0" width={noneW} height={bottom} fill={ink.wash} />
          <rect x={left} y={H - NONE_H} width={W - left} height={NONE_H} fill={ink.wash} />
          <rect x="0" y={H - NONE_H} width={noneW} height={NONE_H} fill={ink.wash} />
          {#each Y_TICKS as t (t)}
            <line x1="0" x2={noneW} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
            <line x1={left} x2={W} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
            <text x="-7" y={y(t)} dy="0.32em" text-anchor="end" class="tick">{t}</text>
          {/each}
          <text x="-7" y={H - NONE_H / 2} dy="0.32em" text-anchor="end" class="tick">0</text>
          {#each X_TICKS as t (t)}
            <line x1={x(t)} x2={x(t)} y1="0" y2={bottom} stroke={ink.hairline} />
            <line x1={x(t)} x2={x(t)} y1={H - NONE_H} y2={H} stroke={ink.hairline} />
          {/each}
          {#each narrow ? X_TICKS_NARROW : X_TICKS as t (t)}
            <text x={x(t)} y={H + 16} text-anchor="middle" class="tick">{formatCount(t)}</text>
          {/each}
          <text x={noneW / 2} y={H + 16} text-anchor="middle" class="tick">0</text>
          <text x={-padding.left} y="-14" class="axis-title">Client names ever declared (log)</text>
          <text x={W / 2} y={H + 40} text-anchor="middle" class="axis-title"
            >Directors or partners {narrow ? "listed" : "its profile lists today"} (log)</text
          >
          <text x={left} y={bottom + GAP_Y / 2} dy="0.32em" class="mark-label" fill={ink.secondary}
            >{never}</text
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
          {#each [heading, corner] as n, i (i)}
            {#if n}
              <text
                text-anchor="end"
                class="mark-label"
                fill={ink.secondary}
                paint-order="stroke"
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round"
              >
                {#each n.lines as line, j (j)}
                  <tspan x={n.x} y={n.y + j * LINE} dy="0.32em">{line}</tspan>
                {/each}
              </text>
            {/if}
          {/each}

          {#each drawn as p (p.firm.id)}
            <g transform="translate({p.px} {p.py})">{@render dot(p.firm.group, R)}</g>
          {/each}
          {#if hovered}
            <circle
              cx={hovered.px}
              cy={hovered.py}
              r={R + 3}
              fill="none"
              stroke={ink.primary}
              stroke-width="2"
            />
          {/if}
          {#each layout.labels as l (l.point.firm.id)}
            {@const above = l.y < l.point.py}
            {#if l.off}
              <line
                x1={l.point.px}
                y1={l.point.py + (above ? -R - 1.5 : R + 1.5)}
                x2={Math.max(l.x + 4, Math.min(l.point.px, l.x + l.w - 4))}
                y2={l.y + (above ? 7 : -7)}
                stroke={ink.primary}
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
          {#snippet children({ data: { firm } }: { data: Point })}
            <p class="max-w-64 text-[13px] font-semibold whitespace-normal">{firm.name}</p>
            <p class="text-secondary">
              <svg
                width="10"
                height="10"
                viewBox="-5 -5 10 10"
                class="on-figure mr-1 inline-block rounded-full"
                aria-hidden="true"
              >
                {@render dot(firm.group, 4)}
              </svg>Declared as {firm.declared.toLowerCase()} · {firm.status.toLowerCase()}
            </p>
            <table class="mt-1 w-full tabular-nums">
              <tbody>
                <tr>
                  <td class="pr-3">Directors or partners listed</td>
                  <td class="text-right font-semibold">{formatCount(firm.officers)}</td>
                </tr>
                <tr>
                  <td class="pr-3">Client names ever declared</td>
                  <td class="text-right font-semibold">{formatCount(firm.clients)}</td>
                </tr>
                <tr class="border-t border-hairline">
                  <td class="pt-0.5 pr-3">Quarters with a return</td>
                  <td class="pt-0.5 text-right">{formatCount(firm.quarters)}</td>
                </tr>
                <tr>
                  <td class="pr-3">of them nil</td>
                  <td class="text-right">{nilText(firm)}</td>
                </tr>
              </tbody>
            </table>
            <p class="text-secondary">Returns for {formatQuarters(firm.first, firm.last)}</p>
            {#if firm.id === POLICY_CONNECT.id}
              <p class="max-w-64 whitespace-normal text-secondary">
                It runs the secretariats of parliamentary groups, and has named
                {formatCount(data.policyConnect.low)} to {formatCount(data.policyConnect.high)} clients
                a quarter since {formatQuarter(POLICY_CONNECT.from)}: by all appearances their
                members.
              </p>
            {/if}
          {/snippet}
        </Tooltip.Root>
      {/snippet}
    </Chart>
  {/if}
</div>
{#if narrow && tight}
  <p class="font-chart text-xs text-secondary">
    In the dashed box, {formatCount(data.listers.firms.length)}
    {data.listers.kind}: {listers}.
  </p>
{/if}
