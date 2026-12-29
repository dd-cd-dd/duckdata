<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink, palette } from "../../../palette";
  import { formatCount, formatPercent } from "../format";
  import { swarm } from "../stats";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import type { Dot, Metro, Specialisation } from "./model";

  let { data }: { data: Specialisation } = $props();

  let width = $state(0);
  const id = $props.id();
  // The metro under the pointer or the keyboard's cursor, and the strip it was found in.
  let active = $state.raw<{ readonly metro: Metro; readonly strip: number }>();

  const DOMAIN = [0.002, 0.5] as const;
  const TICKS = [0.005, 0.01, 0.02, 0.04, 0.08, 0.16, 0.32];
  /** The axis title's line, over the top ticks. */
  const TITLE = 22;
  const AXIS = 18;
  const HEAD = 20;
  const GAP = 10;
  const PAD = 10;
  const wide = $derived(width >= 640);
  const r = $derived(wide ? 2.5 : 2);
  const x = $derived(
    scaleLog()
      .domain(DOMAIN)
      .range([PAD, width - PAD])
      .clamp(true),
  );
  const DOT = palette.categorical[0];
  /** The readout's height with every line it can have, two of them wrapped. */
  const READOUT = 160;

  /** Each strip laid out: its dots placed, its top, the centre line of its swarm, its top metro's name. */
  const layout = $derived.by(() => {
    let top = TITLE + AXIS;
    return data.strips.map((strip, i) => {
      const xs = strip.dots.map((d) => x(d.share));
      const ys = swarm(xs, r * 1.6);
      // The top strip is tall enough for the readout in the corner beside it.
      const floor = i === 0 ? READOUT / 2 : TEXT.markLabel + r + 4;
      const half = Math.max(floor, ...ys.map((y) => Math.abs(y) + r + 2));
      const head = top;
      const mid = top + HEAD + half;
      top = mid + half + GAP;
      const placed = strip.dots.map((dot, i) => ({ dot, x: xs[i] ?? 0, y: mid + (ys[i] ?? 0) }));
      return { strip, head, mid, half, placed, label: outlier(placed) };
    });
  });
  const height = $derived((layout.at(-1)?.mid ?? AXIS) + (layout.at(-1)?.half ?? 0) + AXIS);

  /**
   * The name of a strip's highest share, at about 0.5 em a character: right of its dot, above it,
   * left of it, higher above or below, the first place inside the chart that covers no dot, or none at all.
   */
  function outlier(placed: readonly { dot: Dot; x: number; y: number }[]) {
    const p = placed.at(-1);
    if (p === undefined) return undefined;
    const text = p.dot.metro.short;
    const w = text.length * TEXT.markLabel * 0.5;
    const centred = Math.max(0, Math.min(width - w, p.x - w / 2));
    return [
      { text, x0: p.x + r + 4, y: p.y + 4 },
      { text, x0: centred, y: p.y - r - 4 },
      { text, x0: p.x - r - 4 - w, y: p.y + 4 },
      { text, x0: centred, y: p.y - r - 12 },
      { text, x0: centred, y: p.y + r + 12 },
    ].find(
      ({ x0, y }) =>
        x0 >= 0 &&
        x0 + w <= width &&
        placed.every((d) => d.x + r < x0 || d.x - r > x0 + w || d.y + r < y - 9 || d.y - r > y + 2),
    );
  }

  function point(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : null
    )?.getBoundingClientRect();
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    let best: { metro: Metro; strip: number; d: number } | undefined;
    for (const [s, l] of layout.entries()) {
      if (py < l.head || py > l.mid + l.half + GAP) continue;
      for (const p of l.placed) {
        const d = (p.x - px) ** 2 + (p.y - py) ** 2;
        if (d < (best?.d ?? 144)) best = { metro: p.dot.metro, strip: s, d };
      }
    }
    active = best && { metro: best.metro, strip: best.strip };
  }

  function key(e: KeyboardEvent) {
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    const strip = active?.strip ?? 0;
    const dots = data.strips[strip]?.dots ?? [];
    const at = active === undefined ? -1 : dots.findIndex((d) => d.metro === active?.metro);
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      const next = dots[at < 0 ? dots.length - 1 : at + (e.key === "ArrowLeft" ? -1 : 1)];
      if (next !== undefined) active = { metro: next.metro, strip };
    } else if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      const to = strip + (e.key === "ArrowUp" ? -1 : 1);
      const there = data.strips[to];
      if (there === undefined) {
        e.preventDefault();
        return;
      }
      // The same metro where it publishes the sector, else the one nearest its rank there.
      const metro =
        active !== undefined && there.dots.some((d) => d.metro === active?.metro)
          ? active.metro
          : there.dots[Math.round(((at < 0 ? 0 : at) / dots.length) * there.dots.length)]?.metro;
      if (metro !== undefined) active = { metro, strip: to };
    } else return;
    e.preventDefault();
  }

  const unpublished = $derived(
    active === undefined ? 0 : data.strips.length - active.metro.shares.size,
  );
  /** The readout's widest, Tip's max-w-80. */
  const TIP_WIDTH = 320;
  /**
   * The readout sits in the empty corner left of the top strip, where it never covers the profile
   * it describes; where that corner is too narrow, below the hovered strip beside the dot.
   */
  const tip = $derived.by(() => {
    if (active === undefined) return undefined;
    const l = layout[active.strip];
    const p = l?.placed.find((p) => p.dot.metro === active?.metro);
    const first = layout[0];
    if (l === undefined || p === undefined || first === undefined) return undefined;
    const corner = (first.placed[0]?.x ?? 0) - PAD - 16 >= TIP_WIDTH;
    const below = l.mid + l.half + 4;
    return {
      dot: p.dot,
      strip: l.strip,
      place: corner
        ? { left: PAD, top: first.head + HEAD + 4 }
        : {
            ...beside(p.x, width, 14),
            // Above the hovered strip where below would run off the chart's foot.
            top: below + READOUT <= height ? below : Math.max(0, l.head - READOUT - 4),
          },
    };
  });
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="listbox"
      aria-label="Each supersector's share of jobs in every metro, one strip per supersector: arrow keys move between metros and strips, Esc leaves"
      aria-activedescendant={active === undefined
        ? undefined
        : `${id}-${String(active.strip)}-${active.metro.code}`}
      tabindex="0"
      class="block outline-none focus-visible:ring-2 focus-visible:ring-ink/30"
      onpointermove={point}
      onpointerleave={() => (active = undefined)}
      onkeydown={key}
      onblur={() => (active = undefined)}
    >
      <text x="0" y="12" aria-hidden="true" class="axis-title">Share of the metro's jobs</text>
      {#each TICKS as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={TITLE + AXIS - 4}
          y2={height - AXIS + 4}
          stroke={ink.hairline}
        />
        {#each [TITLE + AXIS - 7, height - 4] as y (y)}
          <text aria-hidden="true" x={x(t)} {y} text-anchor="middle" class="tick"
            >{formatPercent(t, t < 0.01 ? 1 : 0)}</text
          >
        {/each}
      {/each}
      {#each layout as l, s (l.strip.sector)}
        {@const st = l.strip.states}
        <text
          x="0"
          y={l.head + 14}
          class="axis-title"
          paint-order="stroke"
          stroke={ink.surface}
          stroke-width="3">{l.strip.label}</text
        >
        <rect
          x={x(st.low.share)}
          y={l.mid - l.half}
          width={x(st.high.share) - x(st.low.share)}
          height={l.half * 2}
          fill={ink.track}
        />
        <g role="group" aria-label={l.strip.label} opacity={active === undefined ? 1 : 0.3}>
          {#each l.placed as p (p.dot.metro.code)}
            <circle
              role="option"
              id="{id}-{s}-{p.dot.metro.code}"
              aria-selected={active?.metro === p.dot.metro && active.strip === s}
              aria-label="{p.dot.metro.name}: {formatPercent(p.dot.share)}"
              cx={p.x}
              cy={p.y}
              {r}
              fill={DOT}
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
        {#if active === undefined}
          {#if l.label !== undefined}
            <text
              aria-hidden="true"
              x={l.label.x0}
              y={l.label.y}
              class="mark-label"
              fill={ink.primary}
              paint-order="stroke"
              stroke={ink.surface}
              stroke-width="3">{l.label.text}</text
            >
          {/if}
        {:else}
          {@const p = l.placed.find((p) => p.dot.metro === active?.metro)}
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
    {#if tip !== undefined && active !== undefined}
      <Tip
        {...tip.place}
        title={active.metro.name}
        sub="{formatCount(active.metro.total)} jobs{unpublished === 0
          ? ''
          : ` · publishes ${String(data.strips.length - unpublished)} of ${String(data.strips.length)} supersectors`}"
        facts={[
          { label: tip.strip.label, value: formatPercent(tip.dot.share), strong: true },
          { label: "Median metro", value: formatPercent(tip.strip.median) },
          {
            label: "States",
            value: `${tip.strip.states.low.name} ${formatPercent(tip.strip.states.low.share)} to ${tip.strip.states.high.name} ${formatPercent(tip.strip.states.high.share)}`,
          },
        ]}
      />
    {/if}
  {/if}
</div>
