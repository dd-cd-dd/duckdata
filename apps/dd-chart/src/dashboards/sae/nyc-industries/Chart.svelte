<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { formatCompact, formatCount, formatMultiple, formatSignedCount } from "../format";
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

  const M = { top: 50, right: 34, bottom: 44, left: 42 } as const;
  const R = 4.5;
  /** Guide lines at these multiples of the first year's jobs. */
  const GUIDES = [0.1, 1, 10] as const;
  const CHAR = 6;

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
  // Each tick double the last, or four times it on a phone.
  const ticks = $derived(
    (side < 400 ? [5e3, 2e4, 8e4, 3.2e5] : [5e3, 1e4, 2e4, 4e4, 8e4, 1.6e5, 3.2e5]).filter(
      (t) => t >= lo && t <= hi,
    ),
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
  const dots = $derived(data.parts.map((p) => ({ p, x: xs(p.before), y: ys(p.after) })));

  // Names for the title's two groups, the furthest from no change either way first. Remainders are
  // not industries, so they go unlabelled. Each label takes the first side of its dot clear of the
  // plot's edge, other labels and other dots, or is left off.
  const labels = $derived.by(() => {
    const wanted = data.parts
      .filter(
        ({ rest, supersector: { group } }) =>
          !rest && (group.name === "Education and health" || group.name === "Manufacturing"),
      )
      .toSorted(
        (a, b) => Math.abs(Math.log(b.after / b.before)) - Math.abs(Math.log(a.after / a.before)),
      )
      .slice(0, 6);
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
    const hit = (a: Box, b: Box) =>
      a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
    const h = TEXT.markLabel + 2;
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
          !placed.some((b) => hit(b, { ...s, w, h })) &&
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
          <text x={-6} y={ys(t)} dy="0.32em" text-anchor="end" class="tick">{formatCompact(t)}</text
          >
          <text x={xs(t)} y={side + 16} text-anchor="middle" class="tick">{formatCompact(t)}</text>
        {/each}
        <text x={side / 2} y={side + 40} text-anchor="middle" class="axis-title"
          >Jobs in {data.first}</text
        >
        <text x={-M.left} y={12 - M.top} class="axis-title">Jobs in {data.last}</text>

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
            class="tick">{formatMultiple(k)}</text
          >
        {/each}
        <line {...cityLine} stroke={ink.primary} stroke-width={1.25} stroke-dasharray="6 3" />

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
            <circle cx={x} cy={y} r={2} fill={ink.hollow} opacity={out ? 0.6 : 1} />
          {/if}
        {/each}

        {#each labels as l (l.p.key)}
          <text
            opacity={group !== "" && l.p.supersector.group.name !== group ? 0.45 : 1}
            x={l.tx}
            y={l.ty}
            dy="0.32em"
            text-anchor={l.anchor}
            class="mark-label"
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
