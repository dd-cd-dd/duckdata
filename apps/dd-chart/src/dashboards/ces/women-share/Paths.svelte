<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { shortName } from "../data";
  import { formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { BASE, type Lines, type Point, type Sector } from "./model";

  // Each supersector's path through (women's share inside it, its share of all jobs), year by year:
  // grey up to BASE, orange after. Across is change inside an industry, up and down is the mix.
  let { lines }: { lines: Lines } = $props();

  const ORANGE = palette.categorical[1];
  /** Names that otherwise find no clear spot on a phone. */
  const NARROW: Readonly<Record<string, string>> = { "10000000": "Mining", "55000000": "Finance" };
  const id = $props.id();
  let width = $state(0);
  const height = 400;
  const [top, bottom, left, right] = [32, 44, 36, 12];
  const xEnd = $derived(width - right);
  const [first, , latest] = $derived(lines.marks);
  const points = $derived(lines.sectors.flatMap((s) => s.points));
  const x = $derived(
    scaleLinear()
      .domain([0, Math.max(...points.map((p) => p.women))])
      .nice(8)
      .range([left, xEnd]),
  );
  const y = $derived(
    scaleLinear()
      .domain([0, Math.max(...points.map((p) => p.jobs))])
      .nice(3)
      .range([height - bottom, top]),
  );
  const trace = (path: readonly Point[]) =>
    `M${path.map((p) => `${x(p.women).toFixed(1)},${y(p.jobs).toFixed(1)}`).join("L")}`;

  /**
   * Each end gets its name beside it: of six spots around the dot, the one that covers the least,
   * the moved-most sectors first. A name or an end dot already there counts for more than any run
   * of path points, and leaving the chart for more still.
   */
  const labels = $derived.by(() => {
    type Box = readonly [x0: number, y0: number, x1: number, y1: number];
    const around = (p: Point, r: number): Box => {
      const [cx, cy] = [x(p.women), y(p.jobs)];
      return [cx - r, cy - r, cx + r, cy + r];
    };
    const taken: { readonly box: Box; readonly cost: number }[] = [
      ...points.map((p) => ({ box: around(p, 6), cost: 1 })),
      ...lines.sectors.map((s) => ({ box: around(s.marks[2], 5), cost: 1000 })),
    ];
    const moved = ({ marks: [, base, end] }: Sector) => Math.abs(end.jobs - base.jobs);
    return lines.sectors
      .toSorted((a, b) => moved(b) - moved(a))
      .map(({ code, name, marks }) => {
        const text = (width < 520 ? NARROW[code] : undefined) ?? shortName(code, name);
        const w = text.length * 5.7;
        const best = (
          [
            ["start", 8, 4],
            ["end", -8, 4],
            ["start", -4, -9],
            ["start", -4, 17],
            ["end", 4, -9],
            ["end", 4, 17],
          ] as const
        )
          .map(([anchor, dx, dy]) => {
            const [lx, ly] = [x(marks[2].women) + dx, y(marks[2].jobs) + dy];
            const x0 = anchor === "start" ? lx - 1 : lx - 1 - w;
            const box: Box = [x0, ly - 11, x0 + w + 2, ly + 2];
            const outside = box[0] < 0 || box[2] > width || box[3] > height - bottom + 4;
            const cost = taken
              .filter(
                ({ box: b }) =>
                  box[0] <= b[2] && box[2] >= b[0] && box[1] <= b[3] && box[3] >= b[1],
              )
              .reduce((sum, t) => sum + t.cost, outside ? 1e6 : 0);
            return { code, text, anchor, x: lx, y: ly, box, cost };
          })
          .reduce((a, b) => (b.cost < a.cost ? b : a));
        taken.push({ box: best.box, cost: 1000 });
        return best;
      });
  });

  /** The path under the pointer or the keyboard, and its nearest year. */
  let active = $state.raw<{ readonly sector: Sector; readonly at: Point }>();
  const clear = () => (active = undefined);
  function point(e: PointerEvent & { readonly currentTarget: Element }) {
    const box = e.currentTarget.getBoundingClientRect();
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    const near = lines.sectors
      .flatMap((sector) =>
        sector.points.map((at) => ({
          sector,
          at,
          d: Math.hypot(x(at.women) - px, y(at.jobs) - py),
        })),
      )
      .reduce((a, b) => (b.d < a.d ? b : a));
    active = near.d < 20 ? near : undefined;
  }
  function key(e: KeyboardEvent) {
    const steps: Readonly<Record<string, number>> = {
      ArrowRight: 1,
      ArrowDown: 1,
      ArrowLeft: -1,
      ArrowUp: -1,
    };
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    const i = lines.sectors.findIndex((s) => s === active?.sector) + step;
    const sector = lines.sectors[Math.max(0, Math.min(lines.sectors.length - 1, i))];
    if (sector) active = { sector, at: sector.marks[2] };
  }
  const describe = (p: Point) =>
    `${formatPercent(p.women)} women · ${formatPercent(p.jobs)} of all jobs`;
</script>

<div bind:clientWidth={width} class="font-chart relative">
  <div
    class="mb-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-secondary"
    aria-hidden="true"
  >
    <span class="inline-flex items-center gap-1.5"
      ><svg width="22" height="8"
        ><line x1="1" x2="21" y1="4" y2="4" stroke={ink.mixed} stroke-width="1.5" /><circle
          cx="4"
          cy="4"
          r="2.5"
          fill={ink.hollow}
          stroke={ink.mixed}
          stroke-width="1.5"
        /></svg
      >{first.year} to {BASE}</span
    >
    <span class="inline-flex items-center gap-1.5"
      ><svg width="22" height="8"
        ><line x1="1" x2="21" y1="4" y2="4" stroke={ORANGE} stroke-width="2.5" /><circle
          cx="18"
          cy="4"
          r="3.5"
          fill={ORANGE}
        /></svg
      >{BASE} to {latest.year}</span
    >
  </div>
  <svg
    {width}
    {height}
    role="listbox"
    aria-activedescendant={active && `${id}-${active.sector.code}`}
    aria-label="Each supersector's women's share against its share of all jobs, {first.year} to {latest.year}; arrow keys step through the supersectors"
    class="block touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    tabindex="0"
    onpointerdown={point}
    onpointermove={point}
    onpointercancel={clear}
    onpointerleave={(e) => {
      if (e.pointerType !== "touch") clear();
    }}
    onkeydown={key}
    onblur={clear}
  >
    <g class="tick">
      {#each y.ticks(3) as t (t)}
        <line x1={left} x2={xEnd} y1={y(t)} y2={y(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
        <text x={left - 6} y={y(t) + 4} text-anchor="end">{Math.round(t * 100)}%</text>
      {/each}
      {#each x.ticks(width < 520 ? 4 : 8) as t (t)}
        <text x={x(t)} y={height - bottom + 16} text-anchor="middle">{Math.round(t * 100)}%</text>
      {/each}
    </g>
    <text x={(left + xEnd) / 2} y={height - 4} text-anchor="middle" class="axis-title"
      >Women's share of the sector's jobs</text
    >
    <text x="0" y="12" class="axis-title">Sector's share of all jobs</text>

    {#each lines.sectors as s (s.code)}
      {@const [start, base, end] = s.marks}
      <g
        opacity={active && active.sector !== s ? 0.2 : 1}
        role="option"
        id="{id}-{s.code}"
        aria-selected={active?.sector === s}
        aria-label="{s.name}: {s.marks.map((p) => `${String(p.year)}, ${describe(p)}`).join('; ')}"
        fill="none"
        stroke-width={1.5}
        stroke-linejoin="round"
      >
        <path d={trace(s.points.filter((p) => p.year <= BASE))} stroke={ink.mixed} />
        <path
          d={trace(s.points.filter((p) => p.year >= BASE))}
          stroke={ORANGE}
          stroke-width={2.5}
        />
        <circle
          cx={x(start.women)}
          cy={y(start.jobs)}
          r={2.5}
          fill={ink.hollow}
          stroke={ink.mixed}
        />
        <circle cx={x(base.women)} cy={y(base.jobs)} r={3} fill={ink.mixed} />
        <circle cx={x(end.women)} cy={y(end.jobs)} r={4} fill={ORANGE} />
      </g>
    {/each}
    <g class="mark-label" fill={ink.primary}>
      {#each labels as l (l.code)}
        <text
          x={l.x}
          y={l.y}
          text-anchor={l.anchor}
          opacity={active && active.sector.code !== l.code ? 0.25 : 1}
          paint-order="stroke"
          stroke={ink.surface}
          stroke-width={3}>{l.text}</text
        >
      {/each}
    </g>
    {#if active}
      <circle cx={x(active.at.women)} cy={y(active.at.jobs)} r={4} fill={ink.primary} />
    {/if}
  </svg>

  {#if active}
    {@const { sector, at } = active}
    {@const cy = y(at.jobs)}
    <Tip
      title={sector.name}
      facts={[...new Set([...sector.marks, at])]
        .sort((a, b) => a.year - b.year)
        .map((p) => ({ label: String(p.year), value: describe(p), strong: p === at }))}
      width={288}
      at={{
        x: x(at.women),
        within: width,
        // Below the point, past the key's own height, or above it: never over it.
        ...(cy < height / 2 ? { top: cy + 36 } : { bottom: height - cy + 12 }),
      }}
    />
  {/if}
</div>
