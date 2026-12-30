<script lang="ts">
  // Violins on a log axis, hand-drawn: each firm naming clients is a dot at the length of its list,
  // inside the smoothed shape of its group; the firms that filed nil are squares under the axis, as
  // zero has no place on it. Beside each violin, a tick at the median on a bar over the middle half.
  // The violin, its dots, its squares and its captions share one centre line.
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { OUTCOMES, POLICY_CONNECT } from "../data";
  import { formatCount, formatDay, formatQuarter, formatShare, plural, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import { GROUPINGS, type Books, type Firm, type Group, type Grouping } from "./load";

  let { books, grouping }: { books: Books; grouping: Grouping } = $props();
  const uid = $props.id();

  const NAMED = OUTCOMES.clients.colour;
  const NIL = OUTCOMES.nil.colour;
  const TICKS = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000];
  const pad = { left: 34, right: 6, top: 34 } as const;
  /** A nil filer's square, and the step from one to the next. */
  const SQUARE = 6;
  const CELL = 8;
  /** From one line of a caption to the next. */
  const LINE = 15;

  let width = $state(0);
  const groups = $derived(books.groups[grouping]);
  const narrow = $derived(width < 560);
  const r = $derived(narrow ? 2.5 : 3);
  /** A violin's flat foot stands this far under the line of one client, clear of the dots on it. */
  const cap = $derived(r + 1.5);
  const plotH = $derived(narrow ? 300 : 340);
  /** Under the line of one client, for the rows of a crowd of firms naming one: two rows, or three. */
  const under = $derived(narrow ? 27 : 20);
  const top = $derived(
    TICKS.find((t) => t >= Math.max(...groups.map((g) => g.largest.clients))) ?? 1000,
  );
  const y = $derived(
    scaleLog()
      .domain([1, top])
      .range([pad.top + plotH, pad.top]),
  );
  const floor = $derived(pad.top + plotH + under);
  const plotW = $derived(Math.max(1, width - pad.left - pad.right));
  const bandW = $derived(plotW / Math.max(1, groups.length));
  /** Left of each violin, for its median and middle half. */
  const gutter = $derived(narrow ? 22 : 30);

  /** A firm's mark, in px of the chart's box. */
  interface Mark {
    readonly firm: Firm;
    readonly x: number;
    readonly y: number;
  }
  interface Label {
    readonly x: number;
    readonly y: number;
    readonly anchor: "start" | "middle" | "end";
    readonly text: string;
    /** A second line, of what the firm is; "" for none. */
    readonly sub: string;
  }

  /**
   * A swarm about `cx`: each firm at the height of its list, as near the middle as it touches no
   * other. Firms on one number that overfill its row, `half` either side, share the rows next to it
   * evenly, but only rows that cannot be read as another number: under the line of one client, where
   * no list is, and within a third of the way to the next whole number. Where there is no such row,
   * or those are full too, the dots close up and overlap on the number itself rather than leave it.
   */
  function swarm(firms: readonly Firm[], cx: number, half: number): Mark[] {
    // The dots' outlines stay a pixel apart.
    const pitch = 2 * r + 1.75;
    const room = 2 * Math.floor(half / pitch) + 1;
    const placed: Mark[] = [];
    const seat = (firm: Firm): Mark => {
      const level = y(firm.clients);
      const above = (level - y(firm.clients + 1)) / 3;
      const below = firm.clients === 1 ? floor - 2 - r - level : (y(firm.clients - 1) - level) / 3;
      const rows = [
        level,
        ...Array.from({ length: 6 }, (_, i) => (i + 1) * pitch).flatMap((d) => [
          ...(d <= below ? [level + d] : []),
          ...(d <= above ? [level - d] : []),
        ]),
      ];
      const tied = firms.filter((f) => f.clients === firm.clients).length;
      const share = Math.ceil(tied / Math.min(rows.length, Math.ceil(tied / room)));
      for (const tight of [1, 0.8, 0.6, 0.4]) {
        const gap = tight * pitch;
        for (const cy of rows) {
          const row = placed.filter((p) => p.firm.clients === firm.clients && p.y === cy).length;
          if (tight === 1 && row >= share) continue;
          const near = placed.flatMap((p): [number, number][] => {
            const dy = Math.abs(p.y - cy);
            return dy < gap ? [[p.x - cx, Math.sqrt(gap * gap - dy * dy)]] : [];
          });
          const x = [0, ...near.flatMap(([at, reach]) => [at - reach, at + reach])]
            .toSorted((a, b) => Math.abs(a) - Math.abs(b))
            .find(
              (c) =>
                Math.abs(c) <= half &&
                near.every(([at, reach]) => Math.abs(c - at) >= reach - 1e-6),
            );
          if (x !== undefined) return { firm, x: cx + x, y: cy };
        }
      }
      return { firm, x: cx, y: level };
    };
    for (const firm of firms) placed.push(seat(firm));
    return placed;
  }

  /** Why the longest list is so long: what Policy Connect is, under its name. */
  const POLICY_CONNECT_IS = "secretariat of parliamentary groups";
  /** A quartile lies between two firms, so it can end in a fraction. */
  const formatList = (v: number): string => (Number.isInteger(v) ? formatCount(v) : v.toFixed(1));
  const shortName = (name: string): string => name.replace(/(\s+(UK|Limited|Ltd\.?|LLP))+$/i, "");

  /** Where everything stands at this width. */
  const bands = $derived.by(() => {
    const zone = bandW - gutter - 2;
    const limit = Math.max(r, zone / 2 - r);
    const fits = Math.max(1, Math.floor((zone + CELL - SQUARE) / CELL));
    const perRow = fits >= 10 ? Math.min(20, Math.floor(fits / 10) * 10) : fits >= 5 ? 5 : fits;
    const longest = Math.max(...groups.map((g) => g.largest.clients));
    return groups.map((group, n) => {
      const x0 = pad.left + n * bandW;
      const cx = x0 + gutter + zone / 2;
      const dots = swarm(group.naming, cx, limit);
      // Every violin is as wide at its widest as the others: the shape is the group's own, and its
      // size is in its dots. It stands flat on one client, as no list is shorter, and thins to
      // nothing above the longest list, or is cut by the top of the plot first.
      const scale = Math.min(limit, 110) / Math.max(...group.spread.map((s) => s.firms));
      const edge = group.spread.map((s): [number, number] => [s.firms * scale, y(10 ** s.at)]);
      const [foot = 0, low = 0] = edge[0] ?? [];
      const violin = `M${String(cx - foot)},${String(low + cap)}${edge
        .map(([w, at]) => `L${String(cx - w)},${String(at)}`)
        .join("")}${edge
        .toReversed()
        .map(([w, at]) => `L${String(cx + w)},${String(at)}`)
        .join("")}L${String(cx + foot)},${String(low + cap)}Z`;
      const reach = Math.max(...edge.map(([w]) => w), ...dots.map((d) => Math.abs(d.x - cx) + r));
      const barX = cx - reach - 9;

      const rowW = Math.min(group.nil.length, perRow) * CELL - (CELL - SQUARE);
      const squares = group.nil.map((firm, i): Mark => ({
        firm,
        x: cx - rowW / 2 + (i % perRow) * CELL + SQUARE / 2,
        y: floor + 10 + Math.floor(i / perRow) * CELL + SQUARE / 2,
      }));

      // The longest list of the group, named where the name fits: beside its dot, else above it.
      // The longest of all has the plot's whole width, as nothing else is that high.
      const head1 = dots.find((d) => d.firm === group.largest);
      const [ax, ay] = [head1?.x ?? cx, head1?.y ?? y(group.largest.clients)];
      // Clear of the dot, and of the ring about it if it has one.
      const clear = r + (group.largest.id === POLICY_CONNECT.id ? 9 : 6);
      const beside =
        Math.max(ax, ...dots.filter((d) => Math.abs(d.y - ay) < 9).map((d) => d.x)) + clear;
      const text = `${shortName(group.largest.name)} ${formatCount(group.largest.clients)}`;
      const sub = group.largest.id === POLICY_CONNECT.id && !narrow ? POLICY_CONNECT_IS : "";
      const wide = Math.max(textWidth(text), textWidth(sub));
      const free = group.largest.clients === longest;
      const [lo, hi] = free ? [pad.left, pad.left + plotW] : [x0, x0 + bandW];
      const label: Label =
        beside + wide <= hi
          ? { x: beside, y: ay, anchor: "start", text, sub }
          : free && ax - clear - wide >= lo
            ? { x: ax - clear, y: ay, anchor: "end", text, sub }
            : wide <= hi - lo - 4
              ? {
                  x: Math.min(hi - 2 - wide / 2, Math.max(lo + 2 + wide / 2, ax)),
                  y: ay - r - 11,
                  anchor: "middle",
                  text,
                  sub: "",
                }
              : {
                  x: beside,
                  y: ay,
                  anchor: "start",
                  text: formatCount(group.largest.clients),
                  sub: "",
                };
      const median =
        n === 0 && barX - 8 - textWidth(`median ${formatList(group.median)}`) >= x0 + 2
          ? `median ${formatList(group.median)}`
          : formatList(group.median);
      return { group, x0, cx, dots, violin, barX, squares, label, median };
    });
  });

  /** Whether any dot stands off its number, on a row beside it: the key then says that ties stack. */
  const stacked = $derived(bands.some((b) => b.dots.some((d) => d.y !== y(d.firm.clients))));
  /** Whether the ringed firm is drawn with nothing beside it to say what it is: the key then does. */
  const ringed = $derived(
    bands.some((b) => b.dots.some((d) => d.firm.id === POLICY_CONNECT.id)) &&
      bands.every((b) => b.label.sub === ""),
  );

  // Captions under each violin, on its centre line, in the longest wording that fits every one of
  // them: clear of the next caption, and of the chart's right edge under the last violin.
  const captions = $derived.by(() => {
    const most = Math.min(bandW - 6, bandW - gutter + 2 * pad.right);
    const fit = (texts: readonly string[]): boolean => texts.every((t) => textWidth(t) <= most);
    const naming = groups.map((g) => plural(g.naming.length, "firm"));
    const nil = groups.map(
      (g) => `${formatCount(g.nil.length)} of ${formatCount(g.naming.length + g.nil.length)}`,
    );
    const long = fit(groups.map((g) => g.label));
    const namingLong = fit(naming.map((t) => `${t} naming clients`));
    const nilLong = fit(nil.map((t) => `${t} filed nil`));
    return groups.map((g, n) => ({
      name: long ? g.label : g.short,
      lines: [
        ...(namingLong
          ? [`${naming[n] ?? ""} naming clients`]
          : fit(["naming clients"])
            ? [naming[n] ?? "", "naming clients"]
            : [naming[n] ?? ""]),
        ...(nilLong ? [`${nil[n] ?? ""} filed nil`] : [nil[n] ?? "", "filed nil"]),
      ],
    }));
  });
  const squaresH = $derived(
    Math.max(SQUARE, ...bands.flatMap((b) => b.squares.map((s) => s.y + SQUARE / 2 - floor - 10))),
  );
  const nameY = $derived(floor + 10 + squaresH + 19);
  const titleY = $derived(nameY + Math.max(...captions.map((c) => c.lines.length)) * LINE + 26);
  const height = $derived(titleY + 6);

  // What the pointer is on: a firm's dot or square, else the group whose band it is in.
  let at = $state.raw<
    | { readonly kind: "firm"; readonly mark: Mark; readonly group: Group }
    | { readonly kind: "group"; readonly group: Group; readonly x: number; readonly y: number }
  >();
  const hit = $derived(at !== undefined && groups.includes(at.group) ? at : undefined);
  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    const band = bands[Math.floor((px - pad.left) / bandW)];
    if (band === undefined || px < pad.left) {
      at = undefined;
      return;
    }
    let best: Mark | undefined;
    let gap = 9;
    for (const m of [...band.dots, ...band.squares]) {
      const g = Math.hypot(px - m.x, py - m.y);
      if (g < gap) [best, gap] = [m, g];
    }
    at =
      best === undefined
        ? { kind: "group", group: band.group, x: px, y: py }
        : { kind: "firm", mark: best, group: band.group };
  }

  const filed = (g: Group): number => g.naming.length + g.nil.length;
</script>

<ul class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs" aria-label="Marks">
  <li class="inline-flex items-center gap-1.5">
    <svg width="8" height="8" aria-hidden="true">
      <circle cx="4" cy="4" r="3" fill={NAMED} stroke={ink.mixed} stroke-width="0.75" />
    </svg>
    A firm, at the number of clients it named{stacked
      ? ", stacked where several named as many"
      : ""}
  </li>
  <li class="inline-flex items-center gap-1.5">
    <svg width="18" height="14" aria-hidden="true">
      <ellipse cx="9" cy="7" rx="9" ry="6.5" fill={NAMED} fill-opacity="0.3" />
    </svg>
    How its group is spread, smoothed; every shape is as wide as the others
  </li>
  <li class="inline-flex items-center gap-1.5">
    <svg width="12" height="14" aria-hidden="true">
      <line x1="6" x2="6" y1="1" y2="13" stroke={ink.primary} stroke-width="1.25" />
      <line x1="1" x2="11" y1="8" y2="8" stroke={ink.primary} stroke-width="3" />
    </svg>
    Median, on the middle half of the firms
  </li>
  {#if ringed}
    <li class="inline-flex items-center gap-1.5">
      <svg width="14" height="14" aria-hidden="true">
        <circle cx="7" cy="7" r="3" fill={NAMED} stroke={ink.mixed} stroke-width="0.75" />
        <circle cx="7" cy="7" r="6" fill="none" stroke={ink.primary} stroke-width="1.25" />
      </svg>
      {shortName(POLICY_CONNECT.name)}, {POLICY_CONNECT_IS}
    </li>
  {/if}
  <li class="inline-flex items-center gap-1.5">
    <svg width="8" height="8" aria-hidden="true">
      <rect x="1" y="1" width="6" height="6" fill={ink.hollow} stroke={NIL} stroke-width="1.5" />
    </svg>
    A firm that filed nil
  </li>
</ul>

<div
  class="font-chart relative"
  style:height="{height}px"
  bind:clientWidth={width}
  role="img"
  aria-label="Violin plots of the number of clients each firm named for {formatQuarter(
    books.quarter,
  )}, by {GROUPINGS[grouping].label}: {groups
    .map(
      (g) => `${g.label}, median ${formatList(g.median)} among ${plural(g.naming.length, 'firm')}`,
    )
    .join('; ')}. The table view has every count."
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      <clipPath id="{uid}-plot">
        <rect x="0" y={pad.top - cap} {width} height={height - pad.top + cap} />
      </clipPath>
      <text x="0" y="13" class="axis-title">Clients named on the return, log scale</text>
      {#each TICKS.filter((t) => t <= top) as t (t)}
        <line x1={pad.left} x2={pad.left + plotW} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatCount(t)}</text
        >
      {/each}
      <line x1={pad.left} x2={pad.left + plotW} y1={floor} y2={floor} stroke={ink.axis} />
      <text x={pad.left - 6} y={floor + 10 + SQUARE / 2} dy="0.32em" text-anchor="end" class="tick"
        >0</text
      >

      {#each bands as band (band.group.key)}
        {@const g = band.group}
        <path
          d={band.violin}
          fill={NAMED}
          fill-opacity={hit?.group === g ? 0.42 : 0.3}
          stroke="none"
          clip-path="url(#{uid}-plot)"
        />
        <line
          x1={band.barX}
          x2={band.barX}
          y1={y(g.q1)}
          y2={y(g.q3)}
          stroke={ink.primary}
          stroke-width="1.25"
        />
        <line
          x1={band.barX - 5}
          x2={band.barX + 5}
          y1={y(g.median)}
          y2={y(g.median)}
          stroke={ink.primary}
          stroke-width="3"
        />
        <text
          x={band.barX - 8}
          y={y(g.median)}
          dy="0.34em"
          text-anchor="end"
          class="halo mark-label font-semibold"
          fill={ink.primary}>{band.median}</text
        >
        {#each band.dots as d (d.firm.id)}
          <circle cx={d.x} cy={d.y} {r} fill={NAMED} stroke={ink.mixed} stroke-width="0.75" />
        {/each}
        {#each band.dots.filter((d) => d.firm.id === POLICY_CONNECT.id) as d (d.firm.id)}
          <circle
            cx={d.x}
            cy={d.y}
            r={r + 3}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.25"
          />
        {/each}
        <text
          x={band.label.x}
          y={band.label.y}
          dy="0.34em"
          text-anchor={band.label.anchor}
          class="halo mark-label"
          fill={ink.primary}>{band.label.text}</text
        >
        {#if band.label.sub !== ""}
          <text
            x={band.label.x}
            y={band.label.y + LINE}
            dy="0.34em"
            text-anchor={band.label.anchor}
            class="halo mark-label"
            fill={ink.secondary}>{band.label.sub}</text
          >
        {/if}
        {#each band.squares as s (s.firm.id)}
          <rect
            x={s.x - SQUARE / 2 + 0.75}
            y={s.y - SQUARE / 2 + 0.75}
            width={SQUARE - 1.5}
            height={SQUARE - 1.5}
            fill={ink.hollow}
            stroke={NIL}
            stroke-width="1.5"
          />
        {/each}
      {/each}

      {#each bands as band, n (band.group.key)}
        {@const caption = captions[n]}
        {#if caption}
          <text x={band.cx} y={nameY} text-anchor="middle" class="tick fill-ink font-semibold"
            >{caption.name}</text
          >
          {#each caption.lines as line, i (i)}
            <text x={band.cx} y={nameY + (i + 1) * LINE} text-anchor="middle" class="tick"
              >{line}</text
            >
          {/each}
        {/if}
      {/each}
      <text x={pad.left + plotW / 2} y={titleY} text-anchor="middle" class="axis-title"
        >{GROUPINGS[grouping].axis}</text
      >

      {#if hit?.kind === "firm"}
        <circle
          cx={hit.mark.x}
          cy={hit.mark.y}
          r={r + 3}
          fill="none"
          stroke={ink.primary}
          stroke-width="2"
        />
      {/if}
      <rect
        x="0"
        y="0"
        {width}
        {height}
        fill="transparent"
        role="presentation"
        onpointermove={point}
        onpointerdown={point}
        onpointerleave={() => (at = undefined)}
      />
    </svg>

    {#if hit?.kind === "firm"}
      {@const firm = hit.mark.firm}
      <Tip x={hit.mark.x} y={hit.mark.y} {width} {height}>
        <p class="max-w-64 font-semibold whitespace-normal">{firm.name}</p>
        <dl class="mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 tabular-nums">
          <dt class="text-secondary">Return for {formatQuarter(books.quarter)}</dt>
          <dd class="text-right font-semibold">
            {firm.clients === 0 ? "nil" : plural(firm.clients, "client")}
          </dd>
          <dt class="text-secondary">Registered since</dt>
          <dd class="text-right">{formatDay(firm.registered)}</dd>
          <dt class="text-secondary">Code of conduct</dt>
          <dd class="text-right">{firm.code ? "declared" : "none declared"}</dd>
        </dl>
        {#if firm.id === POLICY_CONNECT.id}
          <p class="mt-1 max-w-64 whitespace-normal text-secondary">
            Runs the secretariats of parliamentary groups
          </p>
        {/if}
      </Tip>
    {:else if hit?.kind === "group"}
      {@const g = hit.group}
      <Tip x={hit.x} y={hit.y} {width} {height}>
        <p class="font-semibold">{GROUPINGS[grouping].tip}{g.label}</p>
        <p class="text-secondary">
          {plural(filed(g), "firm")} filed for {formatQuarter(books.quarter)}
        </p>
        <dl class="mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 tabular-nums">
          <dt class="text-secondary">Named clients</dt>
          <dd class="text-right">{formatCount(g.naming.length)}</dd>
          <dt class="font-semibold">Median list</dt>
          <dd class="text-right font-semibold">{formatList(g.median)}</dd>
          <dt class="text-secondary">Middle half</dt>
          <dd class="text-right">{formatList(g.q1)} to {formatList(g.q3)}</dd>
          <dt class="text-secondary">90th percentile</dt>
          <dd class="text-right">{formatList(g.p90)}</dd>
          <dt class="text-secondary">Named one client</dt>
          <dd class="text-right">{formatCount(g.one)}</dd>
          <dt class="text-secondary">Filed nil</dt>
          <dd class="text-right">
            {formatCount(g.nil.length)}
            <span class="text-secondary">({formatShare(g.nil.length, filed(g))})</span>
          </dd>
        </dl>
        <p class="mt-1 max-w-56 whitespace-normal text-secondary">
          Longest list: {g.largest.name}, {formatCount(g.largest.clients)}
        </p>
      </Tip>
    {/if}
  {/if}
</div>

<style>
  /* A label knocked out of the grid lines and dots behind it. */
  .halo {
    paint-order: stroke;
    stroke: var(--surface);
    stroke-width: 3px;
    stroke-linejoin: round;
  }
</style>
