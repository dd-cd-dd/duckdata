<script lang="ts">
  // Four violins on one log axis, hand-drawn. A firm that named clients is a dot at the length of
  // its list, inside the smoothed shape of its group; a firm that filed nil is a square in the zero
  // band beneath. The shapes share one scale, so a shape's area follows its number of firms.
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { COLOUR, POLICY_CONNECT, SQUARE, SQUARE_STEP, groupBy, logTicks, tint } from "../data";
  import { formatCount, formatDay, formatQuarter, plural } from "../format";
  import ArrowKeys from "../ArrowKeys.svelte";
  import Key, { type KeyItem } from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipText } from "../TipRows.svelte";
  import ZeroBand from "../ZeroBand.svelte";
  import type { Books, Filer, Group } from "./load";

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
      label: "Median and middle half",
      colour: COLOUR.reference,
      mark: "line",
      gloss:
        "Line across a shape: the group's median. Bar down it: the middle half of its firms. Long line: the median of all firms naming clients",
    },
    { label: "Nil return", colour: COLOUR.nil, gloss: "A firm that filed a nil return" },
  ];

  const pad = { left: 30, right: 4, top: 30 } as const;
  /** From one line of a caption to the next. */
  const LINE = 15;
  /** The widest half of any shape, in px, where there is room to spare. */
  const HALF = 170;
  /** How near the pointer must be to a firm's mark to name it. */
  const REACH = 14;
  /** The smoothing, in log10 units: wide enough that the whole numbers 1, 2 and 3 run together. */
  const BANDWIDTH = 0.18;
  const STEPS = 120;

  let width = $state(0);
  const narrow = $derived(width < 640);
  const plotW = $derived(Math.max(1, width - pad.left - pad.right));
  const plotH = $derived(narrow ? 258 : 310);
  const r = $derived(narrow ? 2 : 3.5);
  /** From one dot to the next: their outlines stay a pixel apart. */
  const pitch = $derived(2 * r + 1);
  /** No shape is thinner than a dot it holds. */
  const least = $derived(r + 1.5);
  const largest = $derived(books.all.naming.at(-1)?.clients ?? 1);
  const top = $derived(logTicks(1000).find((t) => t >= largest) ?? largest);
  const y = $derived(
    scaleLog()
      .domain([1, top])
      .range([pad.top + plotH, pad.top]),
  );
  const floor = $derived(y(1) + least + 9);

  /** A firm's mark, in px of the chart's box. */
  interface Mark {
    readonly firm: Filer;
    readonly group: Group;
    readonly x: number;
    readonly y: number;
  }

  /**
   * The dots of one violin about `cx`. Firms on one number stand in a row centred on it, or in rows
   * where one would leave the shape: about the number, or up from it for the shortest list, which
   * has only the zero band beneath. The fullest numbers go first; a later dot that would touch one
   * already there moves sideways, or off its line by up to a third of the way to the next number.
   */
  function swarm(group: Group, cx: number, halfAt: (clients: number) => number): Mark[] {
    const placed: Mark[] = [];
    const levels = [...groupBy(group.naming, (f) => f.clients)];
    for (const [clients, tied] of levels.toSorted(([, a], [, b]) => b.length - a.length)) {
      // Two dots fit side by side even in the neck of a shape.
      const half = Math.max(pitch / 2, halfAt(clients) - r - 1);
      const third = (y(clients) - y(clients + 1)) / 3;
      const up = clients === group.naming[0]?.clients;
      const rows = Math.min(
        1 + Math.floor(((up ? 1 : 2) * third) / pitch),
        Math.ceil(tied.length / (Math.floor((2 * half) / pitch) + 1)),
      );
      const most = Math.ceil(tied.length / rows);
      tied.forEach((firm, i) => {
        const row = Math.floor(i / most);
        const last = Math.min(most, tied.length - row * most) - 1;
        // A row too full for the shape closes up.
        const step = Math.min(pitch, (2 * half) / Math.max(1, last));
        const want = cx + ((i % most) - last / 2) * step;
        const line = y(clients) - (up ? row : row - (rows - 1) / 2) * pitch;
        const shifts = rows > 1 ? [0] : up ? [0, -third] : [0, third, -third];
        const [free] = [step, 0.7 * step].flatMap((gap) =>
          shifts.flatMap((shift) => {
            const near = placed.flatMap((p) => {
              const dy = Math.abs(p.y - line - shift);
              return dy < gap ? [{ x: p.x, reach: Math.sqrt(gap ** 2 - dy ** 2) }] : [];
            });
            return [want, ...near.flatMap((p) => [p.x - p.reach, p.x + p.reach])]
              .filter(
                (x) =>
                  Math.abs(x - cx) <= half + 1e-6 &&
                  near.every((p) => Math.abs(x - p.x) >= p.reach - 1e-6),
              )
              .toSorted((a, b) => Math.abs(a - want) - Math.abs(b - want))
              .slice(0, 1)
              .map((x) => ({ x, y: line + shift }));
          }),
        );
        placed.push({ firm, group, ...(free ?? { x: want, y: line }) });
      });
    }
    return placed;
  }

  /** The outline of each violin: a Gaussian kernel density of its lists on the log axis. */
  const shapes = $derived(
    books.groups.map((group) => {
      const logs = group.naming.map((f) => Math.log10(f.clients));
      const kernel = (off: number): number => Math.exp(-0.5 * (off / BANDWIDTH) ** 2);
      // Reflected at one client, below which there is no list, so the many firms there still count.
      const density = (clients: number): number => {
        const at = Math.log10(clients);
        return logs.reduce((sum, v) => sum + kernel(at - v) + kernel(at + v), 0);
      };
      const [low = 0, high = 0] = [logs[0], logs.at(-1)];
      const steps = Array.from(
        { length: STEPS + 1 },
        (_, i) => 10 ** (low + ((high - low) * i) / STEPS),
      );
      return { group, density, steps, peak: Math.max(...steps.map(density)) };
    }),
  );
  /** One scale for all the shapes, and what they leave of the plot as even gaps between them. */
  const fit = $derived.by(() => {
    const total = 2 * shapes.reduce((sum, s) => sum + s.peak, 0);
    const k = Math.min(
      HALF / Math.max(...shapes.map((s) => s.peak)),
      Math.max(0, plotW - shapes.length * (narrow ? 24 : 40)) / total,
    );
    return { k, gap: (plotW - k * total) / shapes.length };
  });
  /** Whether the gaps have room for words beside the medians. */
  const roomy = $derived(fit.gap >= 120);

  const bands = $derived.by(() => {
    let left = pad.left;
    return shapes.map(({ group, density, steps, peak }) => {
      const w = 2 * fit.k * peak + fit.gap;
      const cx = left + w / 2;
      left += w;
      const halfAt = (clients: number): number => Math.max(fit.k * density(clients), least);
      const side = (sign: 1 | -1): string[] =>
        steps.map((c) => `${String(cx + sign * halfAt(c))},${String(y(c))}`);
      const [low = 1, high = 1] = [steps[0], steps.at(-1)];
      const [foot, cap] = [String(y(low) + least), String(halfAt(high))];
      const most = Math.max(1, Math.floor((w - 8) / SQUARE_STEP));
      const inRow = Math.ceil(group.nil.length / Math.ceil(group.nil.length / most));
      return {
        group,
        cx,
        half: halfAt(group.median),
        dots: swarm(group, cx, halfAt),
        // Flat under the lowest dots and rounded over the highest.
        path: `M${String(cx - halfAt(low))},${foot}L${side(-1).join("L")}A${cap},${cap} 0 0 1 ${side(1).toReversed().join("L")}L${String(cx + halfAt(low))},${foot}Z`,
        squares: group.nil.map((firm, i): Mark => ({
          firm,
          group,
          x: cx + ((i % inRow) - (inRow - 1) / 2) * SQUARE_STEP,
          y: floor + 6 + Math.floor(i / inRow) * SQUARE_STEP + SQUARE / 2,
        })),
      };
    });
  });
  const dots = $derived(bands.flatMap((b) => b.dots));
  const squares = $derived(bands.flatMap((b) => b.squares));
  const policyConnect = $derived(dots.find((d) => d.firm.id === POLICY_CONNECT.id));
  /** The bottom of the zero band, deep enough for the group with the most rows of squares. */
  const zero = $derived(Math.max(floor + SQUARE, ...squares.map((s) => s.y + SQUARE / 2)) + 6);
  /** The baseline of the groups' names, and the chart's height. */
  const nameY = $derived(zero + 17);
  const height = $derived(nameY + (narrow ? 3 : 2) * LINE + 30);

  // The firm under the pointer or the finger: the nearest mark within reach.
  let at = $state<string>();
  const hit = $derived([...dots, ...squares].find((m) => m.firm.id === at));
  /** A column a group: the longest list first, equal ones from the left, the nil returns last. */
  const columns = $derived(
    bands.map((b) => [
      ...b.dots.toSorted((p, q) => q.firm.clients - p.firm.clients || p.y - q.y || p.x - q.x),
      ...b.squares,
    ]),
  );
  const tip = ({ firm, group }: Mark): TipText => ({
    title: firm.short,
    rows: [
      {
        label: `Clients named, ${formatQuarter(books.quarter)}`,
        value: firm.clients === 0 ? "nil return" : formatCount(firm.clients),
        colour: firm.clients === 0 ? COLOUR.nil : COLOUR.named,
      },
      { label: "Registered on", value: formatDay(firm.registered) },
      { label: "Its group", value: group.label },
      { label: "Group's median list", value: formatCount(group.median) },
      {
        label: "Group's middle half",
        value: `${formatCount(group.q1)} to ${formatCount(group.q3)}`,
      },
    ],
  });
  function point(e: PointerEvent) {
    const away = (m: Mark): number => Math.hypot(e.offsetX - m.x, e.offsetY - m.y);
    const [nearest] = [...dots, ...squares]
      .filter((m) => away(m) < REACH)
      .toSorted((a, b) => away(a) - away(b));
    at = nearest?.firm.id;
  }
</script>

<div class="font-chart space-y-3">
  <Key label="Marks" items={KEY} />
  <div class="relative" style:height="{height}px" bind:clientWidth={width}>
    {#if width > 0}
      <svg {width} {height} class="block select-none" aria-hidden="true">
        <text x="0" y="13" class="axis-title">Clients named on the return (log scale)</text>
        <line
          x1={pad.left}
          x2={pad.left + plotW}
          y1={y(books.all.median)}
          y2={y(books.all.median)}
          stroke={COLOUR.reference}
        />
        {#each bands as band (band.group.from)}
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
        <ZeroBand x={pad.left} y={floor} width={plotW} height={zero - floor} {squares} />

        {#each bands as { group, cx, half, dots } (group.from)}
          <line
            x1={cx - half}
            x2={cx + half}
            y1={y(group.median)}
            y2={y(group.median)}
            stroke={COLOUR.reference}
            stroke-width="2.25"
          />
          <line
            x1={cx}
            x2={cx}
            y1={y(group.q3)}
            y2={y(group.q1)}
            stroke={COLOUR.reference}
            stroke-width={narrow ? 1.5 : 2}
          />
          {#each dots as d (d.firm.id)}
            <circle
              cx={d.x}
              cy={d.y}
              {r}
              fill={COLOUR.named}
              stroke={ink.secondary}
              stroke-width="0.6"
            />
          {/each}
          <text
            x={cx - half - 6}
            y={y(group.median)}
            dy="0.34em"
            text-anchor="end"
            class="halo mark-label font-semibold"
            fill={ink.primary}>{roomy ? "median " : ""}{formatCount(group.median)}</text
          >
          <text x={cx} y={nameY} text-anchor="middle" class="tick fill-ink font-semibold"
            >{narrow ? group.short : group.label}</text
          >
          {#each narrow ? [group.naming.length, group.median, group.nil.length].map(formatCount) : [`${formatCount(group.naming.length)} naming clients`, `${formatCount(group.nil.length)} of ${formatCount(group.naming.length + group.nil.length)} filed nil`] as line, i (i)}
            <text x={cx} y={nameY + (i + 1) * LINE} text-anchor="middle" class="tick">{line}</text>
          {/each}
        {/each}
        <!-- On a phone the captions are a small table, its row heads said once at the left. -->
        {#each narrow ? ["naming", "median", "nil"] : [] as head, i (head)}
          <text x="0" y={nameY + (i + 1) * LINE} class="tick">{head}</text>
        {/each}
        <text x={pad.left + plotW / 2} y={height - 6} text-anchor="middle" class="axis-title"
          >Year the firm registered</text
        >
        <text
          x={pad.left + plotW}
          y={y(books.all.median) - 5}
          text-anchor="end"
          class="halo mark-label"
          fill={ink.primary}
          >{roomy
            ? `${formatCount(books.all.naming.length)} naming clients: median `
            : "all: "}{formatCount(books.all.median)}</text
        >

        {#if policyConnect}
          <circle
            cx={policyConnect.x}
            cy={policyConnect.y}
            r={r + 3}
            fill="none"
            stroke={COLOUR.policyConnect}
            stroke-width="2"
          />
          <text
            x={policyConnect.x + r + 9}
            y={policyConnect.y}
            dy="0.34em"
            class="halo mark-label"
            fill={ink.primary}
            >{policyConnect.firm.short} {formatCount(policyConnect.firm.clients)}</text
          >
        {/if}

        {#if hit}
          {@const ring = hit.firm.clients === 0 ? SQUARE / 2 + 2.5 : r + 2.5}
          <rect
            x={hit.x - ring}
            y={hit.y - ring}
            width={2 * ring}
            height={2 * ring}
            rx={hit.firm.clients === 0 ? 0 : ring}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
          />
        {/if}
        <rect
          {width}
          {height}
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

      <ArrowKeys
        label="Violin plots of the number of clients each firm named for {formatQuarter(
          books.quarter,
        )}, by the year the firm registered: {books.groups
          .map(
            (g) =>
              `${g.label}, ${plural(g.naming.length, 'firm')} naming clients with a median of ${formatCount(g.median)}, ${formatCount(g.nil.length)} filing nil`,
          )
          .join(
            '; ',
          )}. Up and down arrows move between a group's firms, left and right between groups; the table view has every firm."
        lines={columns}
        upright
        along={(m: Mark) => m.y}
        at={hit}
        choose={(m: Mark | undefined) => (at = m?.firm.id)}
        {tip}
      />
      {#if hit}
        <Tip x={hit.x} y={hit.y} {width} {height}>
          <TipRows {...tip(hit)} />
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
