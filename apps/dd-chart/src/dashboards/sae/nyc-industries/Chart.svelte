<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import {
    formatChange,
    formatCompact,
    formatCount,
    formatMultiple,
    formatSignedCount,
  } from "../format";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { formatGrowth, type NycIndustries, type Part } from "./model";

  let {
    data,
    pointed = $bindable(""),
    group,
  }: {
    data: NycIndustries;
    /** The key of the part under the pointer, here or in the table view. */
    pointed?: string;
    /** The name of a group to pick out, or "". */
    group: string;
  } = $props();

  const M = { top: 22, right: 40, bottom: 40, left: 50 } as const;
  const R = 4.5;
  /** Guide lines at these multiples of the first year's jobs. */
  const GUIDES = [0.1, 0.25, 0.5, 1, 2, 4, 10] as const;
  const FONT = 11;
  const CHAR = 5.9;

  let width = $state(0);
  // Square, so equal multiples are parallel 45° lines.
  const side = $derived(Math.max(0, Math.min(width - M.left - M.right, 640)));
  const height = $derived(M.top + side + M.bottom);
  const [lo, hi] = $derived.by(() => {
    const all = data.parts.flatMap((p) => [p.before, p.after]);
    return [Math.min(...all) / 1.25, Math.max(...all) * 1.25];
  });
  const xs = $derived(scaleLog().domain([lo, hi]).range([0, side]));
  const ys = $derived(scaleLog().domain([lo, hi]).range([side, 0]));
  const ticks = $derived(
    [2e3, 5e3, 1e4, 2e4, 5e4, 1e5, 2e5, 5e5, 1e6].filter((t) => t >= lo && t <= hi),
  );
  const city = $derived.by(() => {
    const at = (year: number) => data.totals.find((t) => t.year === year)?.jobs ?? 0;
    return at(data.last) / Math.max(1, at(data.first));
  });

  /** The visible stretch of y = k·x: it leaves the plot by the top edge for k > 1, else the right. */
  function guide(k: number) {
    const [x0, x1] = [Math.max(lo, lo / k), Math.min(hi, hi / k)];
    return { x1: xs(x0), y1: ys(x0 * k), x2: xs(x1), y2: ys(x1 * k) };
  }

  const cityLine = $derived(guide(city));
  const cityText = $derived(`whole city ${formatChange(city - 1, 0)}`);
  /** Where the city line's label sits: on the line, 70 px in from where it leaves the plot. */
  const cityAt = $derived({ x: cityLine.x2 - 70, y: cityLine.y2 + 70 });
  const dots = $derived(data.parts.map((p) => ({ p, x: xs(p.before), y: ys(p.after) })));

  // Labels, most telling first: the furthest from no change either way, then the biggest changes in
  // jobs. Remainders are not industries, so they go unlabelled. Each label takes the first side of
  // its dot clear of the plot's edge, other labels and other dots, or is left off.
  const labels = $derived.by(() => {
    const named = data.parts.filter((p) => !p.rest);
    const wanted = [
      ...named
        .toSorted(
          (a, b) => Math.abs(Math.log(b.after / b.before)) - Math.abs(Math.log(a.after / a.before)),
        )
        .slice(0, 12),
      ...named
        .toSorted((a, b) => Math.abs(b.after - b.before) - Math.abs(a.after - a.before))
        .slice(0, 6),
    ].filter((p, i, all) => all.indexOf(p) === i);
    interface Box {
      x: number;
      y: number;
      w: number;
      h: number;
    }
    const placed: (Box & {
      p: Part;
      anchor: "start" | "middle" | "end";
      tx: number;
      ty: number;
    })[] = [];
    // The city line's label runs up the line at 45°: a chain of small boxes along it stands in.
    const half = (cityText.length * CHAR) / 2;
    const cityBoxes: Box[] = Array.from({ length: Math.ceil(half / 4) + 1 }, (_, i) => {
      const t = -half + i * 8;
      const [cx, cy] = [cityAt.x + t / Math.SQRT2 - 6, cityAt.y - t / Math.SQRT2 - 6];
      return { x: cx - 5, y: cy - 5, w: 10, h: 10 };
    });
    const hit = (a: Box, b: Box) =>
      a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
    const h = FONT + 2;
    for (const p of wanted) {
      const d = dots.find((q) => q.p === p);
      if (!d) continue;
      const w = p.short.length * CHAR;
      const sides = [
        { x: d.x + R + 4, y: d.y - h / 2, anchor: "start" as const, tx: d.x + R + 4, ty: d.y },
        { x: d.x - R - 4 - w, y: d.y - h / 2, anchor: "end" as const, tx: d.x - R - 4, ty: d.y },
        {
          x: d.x - w / 2,
          y: d.y - R - 2 - h,
          anchor: "middle" as const,
          tx: d.x,
          ty: d.y - R - 2 - h / 2,
        },
        {
          x: d.x - w / 2,
          y: d.y + R + 2,
          anchor: "middle" as const,
          tx: d.x,
          ty: d.y + R + 2 + h / 2,
        },
      ];
      const ok = sides.find(
        (s) =>
          s.x >= 2 &&
          s.x + w <= side - 2 &&
          s.y >= 2 &&
          s.y + h <= side - 2 &&
          ![...placed, ...cityBoxes].some((b) => hit(b, { ...s, w, h })) &&
          !dots.some(
            (q) => q !== d && hit({ x: q.x - R, y: q.y - R, w: 2 * R, h: 2 * R }, { ...s, w, h }),
          ),
      );
      if (ok) placed.push({ ...ok, w, h, p });
    }
    return placed;
  });

  const hovered = $derived(dots.find((d) => d.p.key === pointed));
  function move(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : undefined
    )?.getBoundingClientRect();
    if (!box) return;
    const [x, y] = [e.clientX - box.left - M.left, e.clientY - box.top - M.top];
    let best = { key: "", d: 16 };
    for (const q of dots) {
      const d = Math.hypot(q.x - x, q.y - y);
      if (d < best.d) best = { key: q.p.key, d };
    }
    pointed = best.key;
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      width={M.left + side + M.right}
      {height}
      role="img"
      aria-label="New York City jobs by industry, {data.first} against {data.last}, log scales"
      class="touch-none select-none"
      onpointermove={move}
      onpointerleave={() => (pointed = "")}
    >
      <g transform="translate({M.left},{M.top})">
        {#each ticks as t (t)}
          <text
            x={-6}
            y={ys(t)}
            dy="0.32em"
            text-anchor="end"
            class="text-[11px] tabular-nums"
            fill={ink.secondary}>{formatCompact(t)}</text
          >
          <text
            x={xs(t)}
            y={side + 16}
            text-anchor="middle"
            class="text-[11px] tabular-nums"
            fill={ink.secondary}>{formatCompact(t)}</text
          >
        {/each}
        <text
          x={side / 2}
          y={side + 34}
          text-anchor="middle"
          class="text-[11px]"
          fill={ink.secondary}>Jobs in {data.first} →</text
        >
        <text
          transform="translate({-40},{side / 2}) rotate(-90)"
          text-anchor="middle"
          class="text-[11px]"
          fill={ink.secondary}>Jobs in {data.last} →</text
        >

        {#each GUIDES as k (k)}
          {@const g = guide(k)}
          <line
            {...g}
            stroke={k === 1 ? ink.mixed : ink.axis}
            stroke-width={k === 1 ? 1.25 : 1}
            stroke-dasharray={k === 1 ? undefined : "3 3"}
          />
          <text
            x={k >= 1 ? g.x2 : side + 4}
            y={k >= 1 ? -6 : g.y2}
            dy={k >= 1 ? 0 : "0.32em"}
            text-anchor={k > 1 ? "middle" : "start"}
            class="text-[11px] tabular-nums"
            fill={ink.secondary}>{formatMultiple(k)}</text
          >
        {/each}
        <line {...cityLine} stroke={ink.primary} stroke-width={1.25} stroke-dasharray="6 3" />
        <text
          transform="translate({cityAt.x},{cityAt.y}) rotate(-45)"
          dy="-0.7em"
          text-anchor="middle"
          class="text-[11px]"
          fill={ink.primary}
          stroke={ink.surface}
          stroke-width={3}
          paint-order="stroke">{cityText}</text
        >

        {#each dots as { p, x, y } (p.key)}
          {@const out = group !== "" && p.supersector.group.name !== group}
          {@const colour = out ? ink.axis : p.supersector.group.colour}
          <circle
            cx={x}
            cy={y}
            r={R}
            fill={colour}
            stroke={out ? "none" : ink.surface}
            opacity={out ? 0.6 : 1}
          />
          {#if p.rest}
            <circle cx={x} cy={y} r={2} fill={ink.light} opacity={out ? 0.6 : 1} />
          {/if}
        {/each}

        {#each labels as l (l.p.key)}
          <text
            opacity={group !== "" && l.p.supersector.group.name !== group ? 0.45 : 1}
            x={l.tx}
            y={l.ty}
            dy="0.32em"
            text-anchor={l.anchor}
            class="text-[11px]"
            fill={ink.primary}
            stroke={ink.surface}
            stroke-width={3}
            paint-order="stroke">{l.p.short}</text
          >
        {/each}

        {#if hovered}
          <circle
            cx={hovered.x}
            cy={hovered.y}
            r={R + 2.5}
            fill="none"
            stroke={ink.primary}
            stroke-width={1.5}
          />
        {/if}
      </g>
    </svg>

    {#if hovered}
      {@const { p } = hovered}
      <Tip
        {...beside(M.left + hovered.x, width)}
        top={M.top + hovered.y + (hovered.y < side / 2 ? 12 : -100)}
        title={p.name}
        sub={p.rest ? `${p.supersector.name}: the part BLS does not break out` : p.supersector.name}
        facts={[
          { label: String(data.first), value: formatCount(p.before) },
          { label: String(data.last), value: formatCount(p.after), strong: true },
          {
            label: "Growth",
            value: `${formatGrowth(p.after / p.before)}, ${formatSignedCount(p.after - p.before)} jobs`,
          },
        ]}
      />
    {/if}
  {/if}
</div>
