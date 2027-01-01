<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { formatCompact, formatCount, formatMultiple, formatSignedCount } from "../format";
  import Tip from "../Tip.svelte";
  import { along, pointing, stepping } from "../ui";
  import { formatGrowth, type NycIndustries, type Part } from "./model";

  let {
    data,
    pointed = $bindable(""),
    group,
  }: {
    data: NycIndustries;
    /** The code of the part under the pointer or the keyboard's cursor, here or in the table view. */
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
    Array.from({ length: 10 }, (_, i) => 5e3 * (side < 400 ? 4 : 2) ** i).filter(
      (t) => t >= lo && t <= hi,
    ),
  );
  const city = $derived.by(() => {
    const at = (year: number) => data.totals.find((t) => t.year === year)?.jobs ?? 0;
    return at(data.last) / at(data.first);
  });

  /** The visible stretch of y = k·x: it leaves the plot by the top edge for k > 1, else the right. */
  function guide(k: number) {
    const [x0, x1] = [Math.max(lo, lo / k), Math.min(hi, hi / k)];
    return { x1: xs(x0), y1: ys(x0 * k), x2: xs(x1), y2: ys(x1 * k) };
  }

  const cityLine = $derived(guide(city));
  const dots = $derived(data.parts.map((p) => ({ p, x: xs(p.before), y: ys(p.after) })));

  // Names for the picked group, else for the two that grew and shrank the most, the furthest from no
  // change first. Remainders are not industries, so they go unlabelled. Each label takes the first
  // side of its dot clear of the plot's edge, other labels and other dots, or is left off.
  const labels = $derived.by(() => {
    const named = group === "" ? [data.groups[0]?.name, data.groups.at(-1)?.name] : [group];
    const wanted = dots
      .filter(({ p }) => !p.rest && named.includes(p.group.name))
      .toSorted((a, b) => Math.abs(Math.log(b.p.growth)) - Math.abs(Math.log(a.p.growth)));
    const h = TEXT.markLabel + 2;
    const placed: { p: Part; x: number; y: number; w: number; dx: -1 | 0 | 1 }[] = [];
    for (const d of wanted) {
      const w = d.p.short.length * CHAR;
      const sides = [
        { dx: 1, dy: 0 },
        { dx: -1, dy: 0 },
        { dx: 0, dy: -1 },
        { dx: 0, dy: 1 },
      ] as const;
      const clear = sides
        .map(({ dx, dy }) => ({
          ...{ p: d.p, w, dx },
          x: d.x + dx * (R + 4 + w / 2),
          y: d.y + dy * (R + 2 + h / 2),
        }))
        .find(
          ({ x, y }) =>
            Math.min(x, side - x) >= w / 2 + 2 &&
            Math.min(y, side - y) >= h / 2 + 2 &&
            !placed.some((l) => Math.abs(l.x - x) < (l.w + w) / 2 && Math.abs(l.y - y) < h) &&
            !dots.some(
              (q) => q !== d && Math.abs(q.x - x) < R + w / 2 && Math.abs(q.y - y) < R + h / 2,
            ),
        );
      if (clear && placed.length < 6) placed.push(clear);
    }
    return placed;
  });

  const hovered = $derived(dots.find((d) => d.p.code === pointed));
  // The order the arrow keys take, left to right.
  const steps = $derived(dots.toSorted((a, b) => a.x - b.x || a.y - b.y));
  function move(px: number, py: number) {
    const [x, y] = [px - M.left, py - M.top];
    let best = { code: "", d: 16 };
    for (const q of dots) {
      const d = Math.hypot(q.x - x, q.y - y);
      if (d < best.d) best = { code: q.p.code, d };
    }
    pointed = best.code;
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      width={M.left + side + M.right}
      {height}
      role="slider"
      tabindex="0"
      aria-label="New York City jobs by industry, {data.first} against {data.last}, log scales: left and right move between industries, Esc leaves"
      aria-valuemin={1}
      aria-valuemax={steps.length}
      aria-valuenow={hovered ? steps.indexOf(hovered) + 1 : 1}
      aria-valuetext={hovered &&
        `${hovered.p.name}: ${formatCount(hovered.p.before)} jobs in ${String(data.first)}, ${formatCount(hovered.p.after)} in ${String(data.last)}`}
      class="block touch-pan-y outline-none select-none focus-visible:ring-2 focus-visible:ring-ink/30"
      {...pointing(move, () => (pointed = ""))}
      {...stepping(
        () => hovered,
        (x) => (x === 0 ? undefined : along(steps, hovered, x)),
        (to) => (pointed = to?.p.code ?? ""),
      )}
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
        <text x={cityLine.x2} y={cityLine.y2 - 6} text-anchor="end" class="tick"
          >City {formatGrowth(city)}</text
        >

        {#each dots as { p, x, y } (p.code)}
          <g opacity={group === "" || p.group.name === group ? 1 : 0.2}>
            <circle cx={x} cy={y} r={R} fill={p.group.colour} stroke={ink.surface} />
            {#if p.rest}
              <circle cx={x} cy={y} r={2} fill={ink.hollow} />
            {/if}
          </g>
        {/each}

        {#each labels as l (l.p.code)}
          <text
            x={l.x - (l.dx * l.w) / 2}
            y={l.y}
            dy="0.32em"
            text-anchor={l.dx === 0 ? "middle" : l.dx > 0 ? "start" : "end"}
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
        x={M.left + hovered.x}
        top={M.top + hovered.y}
        title={p.name}
        sub={p.rest
          ? `${p.supersector}: the rest, not published back to ${String(data.first)}`
          : p.supersector}
        facts={[
          { label: String(data.first), value: formatCount(p.before) },
          { label: String(data.last), value: formatCount(p.after), strong: true },
          {
            label: "Growth",
            value: `${formatGrowth(p.growth)}, ${formatSignedCount(p.after - p.before)} jobs`,
          },
        ]}
      />
    {/if}
  {/if}
</div>
