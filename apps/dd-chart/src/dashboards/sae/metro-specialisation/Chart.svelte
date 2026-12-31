<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { shortName } from "../areas";
  import { formatCount, formatPercent, ordinal } from "../format";
  import { swarm } from "../stats";
  import Tip from "../Tip.svelte";
  import { pointing } from "../ui";
  import type { Area, Specialisation } from "./model";

  let { data }: { data: Specialisation } = $props();

  let width = $state(0);
  const id = $props.id();
  // The metro under the pointer or the keyboard's cursor, and the strip it was found in.
  let active = $state.raw<{ readonly metro: Area; readonly strip: number }>();

  const TICKS = [0.005, 0.01, 0.02, 0.04, 0.08, 0.16, 0.32];
  /** Down to the first strip: the axis title's line, then the top ticks'. */
  const TOP = 40;
  /** The bottom ticks' line. */
  const AXIS = 18;
  /** A strip's name's line. */
  const HEAD = 20;
  const GAP = 10;
  const PAD = 10;
  const r = $derived(width >= 640 ? 2.5 : 2);
  const x = $derived.by(() => {
    const shares = data.strips.flatMap((s) => s.dots.map((d) => d.share));
    return scaleLog()
      .domain([Math.min(...shares), Math.max(...shares)])
      .range([PAD, width - PAD]);
  });

  /** Each strip laid out: its dots placed, its top, and the centre line and half height of its swarm. */
  const layout = $derived.by(() => {
    let top = TOP;
    return data.strips.map((strip) => {
      const xs = strip.dots.map((d) => x(d.share));
      const ys = swarm(xs, r * 1.6);
      const half = Math.max(...ys.map(Math.abs)) + r + 2;
      const head = top;
      const mid = top + HEAD + half;
      top = mid + half + GAP;
      const placed = strip.dots.map((dot, i) => ({ dot, x: xs[i] ?? 0, y: mid + (ys[i] ?? 0) }));
      return { strip, head, mid, half, placed };
    });
  });
  const height = $derived((layout.at(-1)?.mid ?? 0) + (layout.at(-1)?.half ?? 0) + AXIS);

  /** The nearest dot within 12px. */
  function point(px: number, py: number) {
    let best = 144;
    active = undefined;
    for (const [strip, l] of layout.entries())
      for (const p of l.placed) {
        const d = (p.x - px) ** 2 + (p.y - py) ** 2;
        if (d < best) [best, active] = [d, { metro: p.dot.area, strip }];
      }
  }

  function key(e: KeyboardEvent) {
    const across = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    const down = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
    if (across === 0 && down === 0 && (e.key !== "Escape" || active === undefined)) return;
    e.preventDefault();
    if (e.key === "Escape") {
      active = undefined;
      return;
    }
    // The first arrow starts at the top strip's highest metro.
    const { metro, strip } = active ?? { metro: undefined, strip: 0 };
    const dots = data.strips[strip]?.dots ?? [];
    const at = dots.findIndex((d) => d.area === metro);
    const to = data.strips[strip + down]?.dots ?? [];
    const next =
      metro === undefined
        ? dots.at(-1)
        : down === 0
          ? dots[at + across]
          : // The same metro where it publishes the sector, else the one about its rank there.
            (to.find((d) => d.area === metro) ?? to[Math.floor((at / dots.length) * to.length)]);
    if (next !== undefined)
      active = { metro: next.area, strip: metro === undefined ? 0 : strip + down };
  }

  /** The most height the readout needs, and its widest, Tip's max-w-80. */
  const READOUT = { height: 160, width: 320 };
  /**
   * The readout sits beside the top strip, right of the strips' names, where it covers no dot; where
   * that is too narrow, below the hovered strip, or above it where below would run off the foot.
   */
  const tip = $derived.by(() => {
    const l = active && layout[active.strip];
    const at = l?.placed.findIndex((p) => p.dot.area === active?.metro) ?? -1;
    const p = l?.placed[at];
    if (l === undefined || p === undefined) return undefined;
    const below = l.mid + l.half + 4;
    const place =
      (layout[0]?.placed[0]?.x ?? 0) >= 220 + READOUT.width + 16
        ? { x: 220, gap: 0, top: TOP }
        : { x: p.x, top: below + READOUT.height <= height ? below : l.head - READOUT.height - 4 };
    const { area, share } = p.dot;
    const { label, dots, median, low, high } = l.strip;
    const [published, all] = [area.shares.size, data.strips.length];
    return {
      ...place,
      title: area.name,
      sub: `${formatCount(area.total)} jobs${published === all ? "" : ` · publishes ${String(published)} of ${String(all)} industry groups`}`,
      facts: [
        { label, value: formatPercent(share), strong: true },
        { label: "Rank", value: `${ordinal(dots.length - at)} of ${String(dots.length)} metros` },
        { label: "Median metro", value: formatPercent(median) },
        { label: "Lowest state", value: `${low.area.name} ${formatPercent(low.share)}` },
        { label: "Highest state", value: `${high.area.name} ${formatPercent(high.share)}` },
      ],
    };
  });
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="listbox"
      aria-label="Each industry group's share of jobs in every metro, one strip per group: arrow keys move between metros and strips, Esc leaves"
      aria-activedescendant={active === undefined
        ? undefined
        : `${id}-${String(active.strip)}-${active.metro.code}`}
      tabindex="0"
      class="block touch-pan-y outline-none focus-visible:ring-2 focus-visible:ring-ink/30"
      {...pointing(point, () => (active = undefined))}
      onkeydown={key}
      onblur={() => (active = undefined)}
    >
      <text x="0" y="12" aria-hidden="true" class="axis-title">Share of the metro's jobs</text>
      {#each TICKS as t (t)}
        <line x1={x(t)} x2={x(t)} y1={TOP - 4} y2={height - AXIS + 4} stroke={ink.hairline} />
        {#each [TOP - 7, height - 4] as y (y)}
          <text aria-hidden="true" x={x(t)} {y} text-anchor="middle" class="tick"
            >{formatPercent(t, t < 0.01 ? 1 : 0)}</text
          >
        {/each}
      {/each}
      {#each layout as l, s (l.strip.sector)}
        {@const { low, high } = l.strip}
        {@const top = l.strip.dots.at(-1)}
        <text
          x="0"
          y={l.head + 14}
          class="axis-title"
          paint-order="stroke"
          stroke={ink.surface}
          stroke-width="3">{l.strip.label}</text
        >
        {#if top !== undefined}
          <text
            aria-hidden="true"
            x={width}
            y={l.head + 14}
            text-anchor="end"
            class="mark-label"
            fill={ink.primary}
            paint-order="stroke"
            stroke={ink.surface}
            stroke-width="3">Highest: {shortName(top.area.name)}</text
          >
        {/if}
        <rect
          x={x(low.share)}
          y={l.mid - l.half}
          width={x(high.share) - x(low.share)}
          height={l.half * 2}
          fill={ink.track}
        />
        <g role="group" aria-label={l.strip.label} opacity={active === undefined ? 1 : 0.3}>
          {#each l.placed as p (p.dot.area.code)}
            <circle
              role="option"
              id="{id}-{s}-{p.dot.area.code}"
              aria-selected={active?.metro === p.dot.area && active.strip === s}
              aria-label="{p.dot.area.name}: {formatPercent(p.dot.share)}"
              cx={p.x}
              cy={p.y}
              {r}
              fill={palette.categorical[0]}
              stroke={ink.surface}
              stroke-width="0.5"
            />
          {/each}
        </g>
        <line
          x1={x(l.strip.median)}
          x2={x(l.strip.median)}
          y1={l.mid - l.half}
          y2={l.mid + l.half}
          stroke={ink.primary}
          stroke-width="1.5"
        />
        {#if active !== undefined}
          {@const p = l.placed.find((p) => p.dot.area === active?.metro)}
          {#if p !== undefined}
            {@const right = p.x + 40 < width}
            <circle
              cx={p.x}
              cy={p.y}
              r={r + 1.5}
              fill={ink.hollow}
              stroke={ink.primary}
              stroke-width="1.5"
            />
            <text
              aria-hidden="true"
              x={right ? p.x + r + 4 : p.x - r - 4}
              y={p.y}
              dy="0.35em"
              text-anchor={right ? "start" : "end"}
              class="mark-label"
              font-weight={s === active.strip ? 600 : 400}
              fill={ink.primary}
              paint-order="stroke"
              stroke={ink.surface}
              stroke-width="3">{formatPercent(p.dot.share)}</text
            >
          {/if}
        {/if}
      {/each}
    </svg>
    {#if tip !== undefined}
      <Tip {...tip} />
    {/if}
  {/if}
</div>
