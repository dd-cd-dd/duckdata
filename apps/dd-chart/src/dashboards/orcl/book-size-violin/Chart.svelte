<script lang="ts">
  // Four violins on one log axis, hand-drawn. A firm that named clients is a dot at the length of
  // its list, inside the smoothed shape of its group; a firm that filed nil is a square in the zero
  // band beneath, as zero has no place on a log axis. Every shape is cut at its group's shortest and
  // longest list and drawn on one scale, so its area is its number of firms. Across each lies its
  // median (the heavy line), and down its middle a bar from one quartile to the other; behind them
  // all runs the median of every firm naming clients, the number in the section's title. A violin, its
  // squares and its caption share one centre line.
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { COLOUR, LOG_TICKS, POLICY_CONNECT, logTicks, tint } from "../data";
  import { formatCount, formatDay, formatQuarter, plural, textWidth } from "../format";
  import Annotation from "../Annotation.svelte";
  import Key, { type KeyItem } from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import ZeroBand, { SQUARE as ZERO_SQUARE, SQUARE_STEP as ZERO_STEP } from "../ZeroBand.svelte";
  import { spreadAt, type Books, type Filer, type Group } from "./load";

  let { books }: { books: Books } = $props();

  const KEY: readonly KeyItem[] = [
    {
      label: "A firm",
      colour: COLOUR.named,
      mark: "dot",
      gloss: "A firm, at the number of clients it named; firms on one number stand side by side",
    },
    {
      label: "Group's spread",
      colour: tint(COLOUR.named),
      gloss:
        "The group's firms, smoothed along the log axis and cut at its shortest and longest list; the area of a shape follows its number of firms",
    },
    {
      label: "Median",
      colour: COLOUR.reference,
      mark: "line",
      gloss:
        "The heavy line across a shape is its group's median list; the bar down its middle runs over the middle half of its firms. The line behind all four is the median of every firm naming clients",
    },
    { label: "Nil return", colour: COLOUR.nil, gloss: "A firm that filed a nil return" },
  ];

  /**
   * The side of a nil square and the step from one to the next, as ZeroBand draws them. Through
   * Number, as the linter reads no type from a component's module.
   */
  const SQUARE = Number(ZERO_SQUARE);
  const SQUARE_STEP = Number(ZERO_STEP);
  const pad = { left: 30, right: 4, top: 30 } as const;
  /** From one line of a caption to the next. */
  const LINE = 15;
  /** The widest half of any shape, in px, where there is room to spare. */
  const HALF = 170;
  /** How near the pointer must be to a firm's mark to name it. */
  const REACH = 14;
  /** What the three numbers under a violin are on a phone, said once at their left. */
  const HEADS = ["naming", "median", "nil"] as const;

  let width = $state(0);
  const groups = $derived(books.groups);
  const narrow = $derived(width < 560);
  const r = $derived(narrow ? 2 : 3.5);
  /** From one dot to the next: their outlines stay a pixel apart. */
  const pitch = $derived(2 * r + 1);
  /** No shape is thinner than a dot it holds. */
  const least = $derived(r + 1.5);
  /** The width of the bar over a group's middle half: thinner than a dot, so it shows between rows. */
  const bar = $derived(narrow ? 1.5 : 2);
  const plotH = $derived(narrow ? 258 : 310);
  const top = $derived(LOG_TICKS.find((t) => t >= books.overall.largest) ?? 1000);
  const y = $derived(
    scaleLog()
      .domain([1, top])
      .range([pad.top + plotH, pad.top]),
  );
  const plotW = $derived(Math.max(1, width - pad.left - pad.right));

  /** A firm's mark, in px of the chart's box. */
  interface Mark {
    readonly firm: Filer;
    readonly group: Group;
    readonly x: number;
    readonly y: number;
  }
  interface Caption {
    readonly name: string;
    readonly lines: readonly string[];
  }
  /** One violin where it stands: its band of the plot, its centre line, its dots and its outline. */
  interface Band {
    readonly group: Group;
    readonly w: number;
    readonly cx: number;
    readonly dots: readonly Mark[];
    readonly path: string;
    /** The bottom of its outline, and its half-width at its widest and at any length of list. */
    readonly foot: number;
    readonly reach: number;
    readonly halfAt: (clients: number) => number;
  }

  const sum = (values: readonly number[]): number => values.reduce((a, b) => a + b, 0);
  const filed = (g: Group): number => g.naming.length + g.nil.length;
  const room = (c: Caption): number =>
    Math.max(textWidth(c.name) * 1.1, ...c.lines.map(textWidth)) + 8;

  /**
   * The firms of one violin about `cx`. Those on one number stand in a row centred on it, or in
   * rows above and below it where one row would leave the shape and the next number is far enough
   * off not to be mistaken for. The group's shortest list has nothing beneath it but the zero band,
   * so its first row stands on its line and the rest pile up from there, the fullest at the bottom:
   * none reads as fewer. A row too full for its width closes up, every other dot a little off the
   * line so that they still clear each other. The fullest numbers are seated first; higher up,
   * where the numbers close in on each other, a dot that would touch one already seated stands a
   * little off its line or moves sideways to the nearest free place. Where none is left inside the
   * shape the dots close up, and the last resort is the place farthest from every other dot.
   */
  function swarm(group: Group, cx: number, halfAt: (clients: number) => number): Mark[] {
    const placed: Mark[] = [];
    /** Where a dot wanted `prefer` px from the centre line on the level `cy` goes: x and y. */
    const seat = (
      prefer: number,
      cy: number,
      half: number,
      give: readonly number[],
    ): [number, number] => {
      for (const tight of [1, 0.85, 0.7, 0.55]) {
        const gap = tight * pitch;
        for (const shift of give) {
          const near = placed.flatMap((p): [number, number][] => {
            const dy = Math.abs(p.y - cy - shift);
            return dy < gap ? [[p.x - cx, Math.sqrt(gap * gap - dy * dy)]] : [];
          });
          const [x] = [prefer, ...near.flatMap(([at, reach]) => [at - reach, at + reach])]
            .filter(
              (c) =>
                Math.abs(c) <= half + 1e-6 &&
                near.every(([at, reach]) => Math.abs(c - at) >= reach - 1e-6),
            )
            .toSorted(
              (a, b) => Math.abs(a - prefer) - Math.abs(b - prefer) || Math.abs(a) - Math.abs(b),
            );
          if (x !== undefined) return [x, cy + shift];
        }
      }
      const clear = (at: number): number =>
        Math.min(...placed.map((p) => Math.hypot(p.x - cx - at, p.y - cy)));
      const steps = Math.max(1, Math.ceil(2 * half));
      const [best = 0] = Array.from({ length: steps + 1 }, (_, i) => -half + (i * 2 * half) / steps)
        .map((at): [number, number] => [at, clear(at)])
        .toSorted(
          ([a, far], [b, further]) => further - far || Math.abs(a - prefer) - Math.abs(b - prefer),
        )
        .map(([at]) => at);
      return [best, cy];
    };
    const shortest = group.naming[0]?.clients ?? 1;
    const levels = [...new Set(group.naming.map((f) => f.clients))]
      .map((clients) => ({ clients, tied: group.naming.filter((f) => f.clients === clients) }))
      .toSorted((a, b) => b.tied.length - a.tied.length || a.clients - b.clients);
    for (const { clients, tied } of levels) {
      const level = y(clients);
      const half = Math.max(0, halfAt(clients) - r - 1);
      const fits = Math.floor((2 * half) / pitch) + 1;
      // A dot may stand off its number by a third of the way to the next one, and no more.
      const above = (level - y(clients + 1)) / 3;
      const up = clients === shortest;
      const third = up ? above : Math.min(above, (y(clients - 1) - level) / 3);
      const off = up ? third : 2 * third;
      const rows = Math.min(1 + Math.floor(off / pitch), Math.ceil(tied.length / fits));
      const most = Math.ceil(tied.length / rows);
      tied.forEach((firm, i) => {
        const row = Math.floor(i / most);
        const here = Math.min(most, tied.length - row * most);
        const step = here > fits ? (2 * half) / (here - 1) : pitch;
        // What a single row that has closed up takes of that third, every other dot.
        const lift =
          rows === 1 && step < pitch ? Math.min(off, Math.sqrt(pitch ** 2 - step ** 2)) : 0;
        const place = i % most;
        const cy =
          level - (up ? row : row - (rows - 1) / 2) * pitch - ((place % 2) - (up ? 0 : 0.5)) * lift;
        // A dot in a plain single row has the third to give yet.
        const give = rows > 1 || lift > 0 ? [0] : up ? [0, -third] : [0, third, -third];
        const [x, at] = seat((place - (here - 1) / 2) * step, cy, half, give);
        placed.push({ firm, group, x: cx + x, y: at });
      });
    }
    return placed;
  }

  /** Where everything stands at this width. */
  const layout = $derived.by(() => {
    const peaks = groups.map((g) => Math.max(0, ...g.spread.map((s) => s.firms)));
    // Between two shapes at their widest, for a median to be written in.
    const gap = narrow ? 8 : 28;
    const cap = HALF / Math.max(1e-9, ...peaks);
    const longMedian = (g: Group): string => `median ${formatCount(g.median)}`;
    // Under a violin: its years and its firms, in full or in short. On a phone the words would
    // set the width of three violins of the four, so they stand once, left of a small table.
    const sets: readonly (readonly Caption[])[] = narrow
      ? [
          groups.map((g) => ({
            name: g.short,
            lines: [formatCount(g.naming.length), formatCount(g.median), formatCount(g.nil.length)],
          })),
        ]
      : [
          groups.map((g) => ({
            name: g.label,
            lines: [
              `${plural(g.naming.length, "firm")} naming clients`,
              `${formatCount(g.nil.length)} of ${formatCount(filed(g))} filed nil`,
            ],
          })),
          groups.map((g) => ({
            name: g.short,
            lines: [
              `${formatCount(g.naming.length)} naming`,
              `${formatCount(g.nil.length)} of ${formatCount(filed(g))} nil`,
            ],
          })),
        ];

    // The median of every firm naming clients: a rule behind the shapes, labelled at its right end.
    const ruleY = y(books.overall.median);
    const ruleLong = `${plural(books.overall.naming, "firm")} naming clients: median ${formatCount(books.overall.median)}`;
    const ruleShort = `median ${formatCount(books.overall.median)}`;
    // The list lengths its label lies beside, just above the rule.
    const beside = [2, 7, 12, 17].map((up) => y.invert(ruleY - up));

    /**
     * The four violins, with `lead` px kept clear at the left of the plot, `tail` at its right and
     * `aside` right of the first violin, on top of what falls to it anyway.
     */
    const arrange = (lead: number, tail: number, aside: number) => {
      const wide = plotW - lead - tail - aside;
      // The scale of all four shapes (px of half-width per firm per tenfold step) and the width of
      // each one's band: the shape at its widest, the gap and room for its caption, whichever is
      // more, with what is left over shared out. So the gaps are even, not the centres.
      const solve = (captions: readonly Caption[]) => {
        const need = (k: number): number[] =>
          groups.map((_, n) =>
            Math.max(
              room(captions[n] ?? { name: "", lines: [] }),
              2 * Math.max(k * (peaks[n] ?? 0), least) + gap,
            ),
          );
        let [low, high] = [0, cap];
        if (sum(need(high)) <= wide) low = high;
        else
          for (let i = 0; i < 40; i++) {
            const mid = (low + high) / 2;
            if (sum(need(mid)) <= wide) low = mid;
            else high = mid;
          }
        const widths = need(low);
        const spare = Math.max(0, wide - sum(widths)) / Math.max(1, groups.length);
        return { k: low, widths: widths.map((w) => w + spare), captions };
      };
      // The longest captions that do not cost the shapes much of their width.
      const solved = sets.map(solve);
      const tight = solved.at(-1) ?? solve([]);
      const { k, widths, captions } = solved.find((s) => s.k >= 0.85 * tight.k) ?? tight;

      let x0 = pad.left + lead;
      const bands = groups.map((group, n): Band => {
        const w = widths[n] ?? 0;
        const cx = x0 + w / 2;
        x0 += w + (n === 0 ? aside : 0);
        const halfAt = (clients: number): number =>
          Math.max(k * spreadAt(group.spread, Math.log10(clients)), least);
        const dots = swarm(group, cx, halfAt);

        // The outline: flat under the lowest dots, as no list is shorter than the group's shortest,
        // and rounded over the dot of its longest list.
        const [low, high] = [group.naming[0]?.clients ?? 1, group.largest.clients];
        const edge = (group.spread.length > 0 ? group.spread.map((s) => 10 ** s.at) : [low]).map(
          (clients): [number, number] => [halfAt(clients), y(clients)],
        );
        const foot = Math.max(y(low), ...dots.map((d) => d.y)) + least;
        const [w0 = least] = edge[0] ?? [];
        const [w1 = least, y1 = y(high)] = edge.at(-1) ?? [];
        const path = `M${String(cx - w0)},${String(foot)}${edge
          .map(([half, at]) => `L${String(cx - half)},${String(at)}`)
          .join("")}A${String(w1)},${String(w1)} 0 0 1 ${String(cx + w1)},${String(y1)}${edge
          .toReversed()
          .map(([half, at]) => `L${String(cx + half)},${String(at)}`)
          .join("")}L${String(cx + w0)},${String(foot)}Z`;

        const reach = Math.max(...edge.map(([half]) => half));
        return { group, w, cx, dots, path, foot, reach, halfAt };
      });

      // Right of the last violin, level with the rule's label: what is clear of its shape and dots.
      const last = bands.at(-1);
      const free =
        last === undefined
          ? 0
          : pad.left +
            plotW -
            Math.max(
              ...beside.map((clients) => last.cx + last.halfAt(clients)),
              ...last.dots
                .filter((d) => d.y > ruleY - 17 - r && d.y < ruleY - 2 + r)
                .map((d) => d.x + r),
            ) -
            6;
      return { k, bands, captions, free, lead, tail, aside };
    };

    // A median beside its line: the number, or written out, and where either begins.
    const label = (b: Band, long: boolean): string =>
      long ? longMedian(b.group) : formatCount(b.group.median);
    const begins = (b: Band, long: boolean): number =>
      b.cx - b.halfAt(b.group.median) - 6 - textWidth(label(b, long)) * 1.1;
    // What the bar down a violin is, said once in a bracket right of the first: its lines, and how
    // far it would run into the second violin or its median. Nought or less, it fits.
    const noteLines = (g: Group): string[] => [
      "middle half",
      `${formatCount(g.q1)} to ${formatCount(g.q3)}`,
    ];
    const noteEnd = (first: Band): number =>
      first.cx + first.reach + 16 + Math.max(...noteLines(first.group).map(textWidth));
    const noteLack = ([first, second]: readonly Band[], long: boolean): number =>
      first === undefined
        ? Infinity
        : noteEnd(first) +
          10 -
          (second === undefined ? width : Math.min(second.cx - second.reach, begins(second, long)));

    // On a phone the table under the plot says what the numbers are. Wider, the first violin
    // stands far enough in for its median to be written out, clear of the axis's own numbers: it
    // says the word for the three after it.
    const leadLack = ([first]: readonly Band[]): number =>
      first === undefined ? 0 : Math.max(0, pad.left - 4 - begins(first, true));
    let base = arrange(narrow ? 6 : 0, 0, 0);
    for (let i = 0; i < 4 && !narrow && leadLack(base.bands) > 0; i++)
      base = arrange(base.lead + leadLack(base.bands) + 1, 0, 0);
    // Then, where the plot can spare the width without thinning a shape, the bracket gets its room
    // and the rule's label is written in full: both, or the bracket alone, or the label alone. Room
    // made in one place is taken from every band alike, so each is topped up until all three hold.
    const n = groups.length;
    const settle = (noted: boolean, full: boolean): typeof base | undefined => {
      let at = base;
      for (let i = 0; i < 8; i++) {
        const lead = leadLack(at.bands);
        const aside = noted ? Math.max(0, noteLack(at.bands, false)) : 0;
        const tail = full ? Math.max(0, textWidth(ruleLong) - at.free) : 0;
        if (lead + aside + tail === 0) return at;
        at = arrange(
          at.lead + lead + (lead > 0 ? 1 : 0),
          at.tail + (tail * 2 * n) / (2 * n - 1) + (tail > 0 ? 1 : 0),
          at.aside + (aside * n) / (n - 1) + (aside > 0 ? 1 : 0),
        );
        if (at.k < base.k - 1e-9) return undefined;
      }
      return undefined;
    };
    const arranged =
      narrow || n < 2
        ? base
        : (settle(true, true) ?? settle(true, false) ?? settle(false, true) ?? base);
    const { bands, captions, lead, tail } = arranged;
    const rule = {
      y: ruleY,
      x: pad.left + plotW,
      text: arranged.free >= textWidth(ruleLong) ? ruleLong : ruleShort,
    };

    // Every median is written out where each clears the violin before it, unless that costs the
    // bracket its place: then only the first is.
    const roomy =
      !narrow &&
      bands.every((b, n) => {
        const before = bands[n - 1];
        return (
          begins(b, true) >= (before === undefined ? pad.left - 4 : before.cx + before.reach + 6)
        );
      });
    const every = roomy && (noteLack(bands, true) <= 0 || noteLack(bands, false) > 0);
    const [first] = bands;
    const medians = bands.map((b, n) => ({
      x: b.cx - b.halfAt(b.group.median) - 6,
      y: y(b.group.median),
      half: b.halfAt(b.group.median),
      text: label(b, every || (!narrow && n === 0 && begins(b, true) >= pad.left - 4)),
    }));
    const note =
      narrow || first === undefined || noteLack(bands, every) > 0
        ? undefined
        : {
            x: first.cx + first.reach + 8,
            lines: noteLines(first.group),
            y1: y(first.group.q3),
            y2: y(first.group.q1),
          };

    // Under the plot: the zero band, deep enough for the group with the most rows of squares.
    const floor = Math.max(...bands.map((b) => b.foot)) + 9;
    const squares = bands.map((b) => {
      const fits = Math.max(1, Math.floor((b.w - 8 + SQUARE_STEP - SQUARE) / SQUARE_STEP));
      const rows = Math.ceil(b.group.nil.length / fits);
      const most = Math.ceil(b.group.nil.length / Math.max(1, rows));
      const rowW = most * SQUARE_STEP - (SQUARE_STEP - SQUARE);
      return b.group.nil.map((firm, i): Mark => ({
        firm,
        group: b.group,
        x: b.cx - rowW / 2 + (i % most) * SQUARE_STEP + SQUARE / 2,
        y: floor + 6 + Math.floor(i / most) * SQUARE_STEP + SQUARE / 2,
      }));
    });
    const zeroH = Math.max(SQUARE, ...squares.flat().map((s) => s.y + SQUARE / 2 - floor - 6)) + 12;

    // The one firm named on the chart: beside its dot where the name fits, else on its other side.
    const pc = bands.flatMap((b) => b.dots).find((d) => d.firm.id === POLICY_CONNECT.id);
    const pcText = pc === undefined ? "" : `${pc.firm.short} ${formatCount(pc.firm.clients)}`;
    const name =
      pc === undefined
        ? undefined
        : pc.x + r + 9 + textWidth(pcText) <= width
          ? { x: pc.x + r + 9, y: pc.y, anchor: "start" as const, text: pcText, at: pc }
          : { x: pc.x - r - 9, y: pc.y, anchor: "end" as const, text: pcText, at: pc };

    // On a phone the table and the axis title stand a little closer, to keep the chart in its height.
    const nameY = floor + zeroH + (narrow ? 16 : 19);
    const titleY =
      nameY + Math.max(...captions.map((c) => c.lines.length)) * LINE + (narrow ? 22 : 25);
    return {
      bands,
      captions,
      heads: narrow ? HEADS : [],
      medians,
      rule,
      lead,
      tail,
      floor,
      zeroH,
      squares,
      name,
      note,
      nameY,
      titleY,
      height: titleY + 6,
    };
  });

  // The firm under the pointer or the finger: the nearest mark within reach.
  const marks = $derived([...layout.bands.flatMap((b) => b.dots), ...layout.squares.flat()]);
  let at = $state<string>();
  const hit = $derived(marks.find((m) => m.firm.id === at));
  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    let best: Mark | undefined;
    let gap = REACH;
    for (const m of marks) {
      const g = Math.hypot(px - m.x, py - m.y);
      if (g < gap) [best, gap] = [m, g];
    }
    at = best?.firm.id;
  }
</script>

<div class="font-chart space-y-3">
  <Key label="Marks" items={KEY} />
  <div
    class="relative"
    style:height="{layout.height}px"
    bind:clientWidth={width}
    role="img"
    aria-label="Violin plots of the number of clients each firm named for {formatQuarter(
      books.quarter,
    )}, by the year the firm registered: {groups
      .map(
        (g) =>
          `${g.label}, ${plural(g.naming.length, 'firm')} naming clients with a median of ${formatCount(g.median)}, ${formatCount(g.nil.length)} filing nil`,
      )
      .join('; ')}. Among all {plural(
      books.overall.naming,
      'firm',
    )} naming clients the median is {formatCount(
      books.overall.median,
    )}. The table view has every firm."
  >
    {#if width > 0}
      <svg {width} height={layout.height} class="block select-none" aria-hidden="true">
        <text x="0" y="13" class="axis-title">Clients named on the return (log scale)</text>
        <line
          x1={pad.left}
          x2={pad.left + plotW}
          y1={layout.rule.y}
          y2={layout.rule.y}
          stroke={COLOUR.reference}
        />
        {#each layout.bands as band (band.group.key)}
          <path
            d={band.path}
            fill={tint(COLOUR.named)}
            stroke={tint(COLOUR.named)}
            stroke-width="2"
            stroke-linejoin="round"
          />
        {/each}
        {#each logTicks(top) as t (t)}
          <line x1={pad.left} x2={pad.left + plotW} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
          <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
            >{formatCount(t)}</text
          >
        {/each}
        <ZeroBand
          x={pad.left}
          y={layout.floor}
          width={plotW}
          height={layout.zeroH}
          squares={layout.squares.flat()}
        />

        {#each layout.bands as band, n (band.group.key)}
          {@const median = layout.medians[n]}
          {@const caption = layout.captions[n]}
          {#if median}
            <line
              x1={band.cx - median.half}
              x2={band.cx + median.half}
              y1={median.y}
              y2={median.y}
              stroke={COLOUR.reference}
              stroke-width="2.25"
            />
          {/if}
          <rect
            x={band.cx - bar / 2}
            y={y(band.group.q3)}
            width={bar}
            height={Math.max(0, y(band.group.q1) - y(band.group.q3))}
            fill={COLOUR.reference}
          />
          {#each band.dots as d (d.firm.id)}
            <circle
              cx={d.x}
              cy={d.y}
              {r}
              fill={COLOUR.named}
              stroke={ink.secondary}
              stroke-width="0.6"
            />
          {/each}
          {#if median}
            <text
              x={median.x}
              y={median.y}
              dy="0.34em"
              text-anchor="end"
              class="halo mark-label font-semibold"
              fill={ink.primary}>{median.text}</text
            >
          {/if}
          {#if caption}
            <text
              x={band.cx}
              y={layout.nameY}
              text-anchor="middle"
              class="tick fill-ink font-semibold">{caption.name}</text
            >
            {#each caption.lines as line, i (i)}
              <text x={band.cx} y={layout.nameY + (i + 1) * LINE} text-anchor="middle" class="tick"
                >{line}</text
              >
            {/each}
          {/if}
        {/each}
        {#each layout.heads as head, i (head)}
          <text x="0" y={layout.nameY + (i + 1) * LINE} class="tick">{head}</text>
        {/each}
        <text
          x={pad.left + layout.lead + (plotW - layout.lead - layout.tail) / 2}
          y={layout.titleY}
          text-anchor="middle"
          class="axis-title">Year the firm registered</text
        >
        <text
          x={layout.rule.x}
          y={layout.rule.y - 5}
          text-anchor="end"
          class="halo mark-label"
          fill={ink.primary}>{layout.rule.text}</text
        >

        {#if layout.name}
          <circle
            cx={layout.name.at.x}
            cy={layout.name.at.y}
            r={r + 3}
            fill="none"
            stroke={COLOUR.policyConnect}
            stroke-width="2"
          />
          <text
            x={layout.name.x}
            y={layout.name.y}
            dy="0.34em"
            text-anchor={layout.name.anchor}
            class="halo mark-label"
            fill={ink.primary}>{layout.name.text}</text
          >
        {/if}
        {#if layout.note}
          <Annotation
            x={layout.note.x + 8}
            y={layout.note.y1 + 14}
            text={layout.note.lines}
            span={{ x1: layout.note.x, y1: layout.note.y1, x2: layout.note.x, y2: layout.note.y2 }}
          />
        {/if}

        {#if hit}
          {#if hit.firm.clients === 0}
            <rect
              x={hit.x - SQUARE / 2 - 2.5}
              y={hit.y - SQUARE / 2 - 2.5}
              width={SQUARE + 5}
              height={SQUARE + 5}
              fill="none"
              stroke={ink.primary}
              stroke-width="1.5"
            />
          {:else}
            <circle
              cx={hit.x}
              cy={hit.y}
              r={r + (hit.firm.id === POLICY_CONNECT.id ? 6 : 2.5)}
              fill="none"
              stroke={ink.primary}
              stroke-width="1.5"
            />
          {/if}
        {/if}
        <rect
          x="0"
          y="0"
          {width}
          height={layout.height}
          fill="transparent"
          role="presentation"
          onpointermove={point}
          onpointerdown={point}
          onpointerleave={(e) => {
            // A finger leaves as it lifts: what it tapped stays named until the next tap.
            if (e.pointerType === "mouse") at = undefined;
          }}
        />
      </svg>

      {#if hit}
        {@const firm = hit.firm}
        <Tip x={hit.x} y={hit.y} {width} height={layout.height}>
          <TipRows
            title={firm.short}
            rows={[
              firm.clients === 0
                ? {
                    label: `Return for ${formatQuarter(books.quarter)}`,
                    value: "nil",
                    colour: COLOUR.nil,
                  }
                : {
                    label: `Clients named, ${formatQuarter(books.quarter)}`,
                    value: formatCount(firm.clients),
                    colour: COLOUR.named,
                  },
              { label: "Registered on", value: formatDay(firm.registered) },
              { label: "Its group", value: hit.group.label },
              { label: "Group's median list", value: formatCount(hit.group.median) },
              {
                label: "Group's middle half",
                value: `${formatCount(hit.group.q1)} to ${formatCount(hit.group.q3)}`,
              },
            ]}
          />
        </Tip>
      {/if}
    {/if}
  </div>
</div>

<style>
  /* A label knocked out of the grid lines and shapes behind it. */
  .halo {
    paint-order: stroke;
    stroke: var(--surface);
    stroke-width: 3px;
    stroke-linejoin: round;
  }
</style>
