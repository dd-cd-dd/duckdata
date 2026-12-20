<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatPercent } from "../format";
  import { OTHERS } from "../neutral";
  import Tip from "../Tip.svelte";
  import { DIMENSIONS, type Group, type Households, type Tenure } from "./load";

  // `year` is the year drawn solid; the age bands' first year stays dashed and hollow behind it.
  let { households, year }: { households: Households; year: number } = $props();

  const TRACED = { age: palette.categorical[0], income: palette.categorical[1] } as const;
  const traceColor = (g: Group): string | undefined =>
    g.dimension === "age" ? TRACED.age : g.dimension === "income" ? TRACED.income : undefined;

  let width = $state(0);
  const height = $derived(width < 640 ? 440 : 520);
  const M = { top: 24, right: 18, bottom: 40, left: 34 } as const;
  const first = $derived(households.first);

  // Both axes run to the largest share any group reaches in any year, so scrubbing never rescales.
  const extent = $derived.by(() => {
    let mx = 0;
    let my = 0;
    for (const g of households.groups)
      for (const t of g.years.values()) {
        mx = Math.max(mx, t.mortgage);
        my = Math.max(my, t.outright);
      }
    return { x: Math.ceil((mx + 4) / 10) * 10, y: Math.ceil((my + 4) / 10) * 10 };
  });
  const x = $derived(scaleLinear([0, extent.x], [M.left, width - M.right]));
  const y = $derived(scaleLinear([0, extent.y], [height - M.bottom, M.top]));
  const at = (t: Tenure): readonly [number, number] => [x(t.mortgage), y(t.outright)];

  /** Owners total = 100 less renters: each diagonal is one renter share, clipped to the plot. */
  const diagonals = $derived(
    [80, 60, 40, 20].flatMap((renting) => {
      const owners = 100 - renting;
      const [ax, ay] = owners <= extent.y ? [0, owners] : [owners - extent.y, extent.y];
      const [bx, by] = owners <= extent.x ? [owners, 0] : [extent.x, owners - extent.x];
      if (ax > extent.x || by > extent.y) return [];
      return [{ renting, x1: x(ax), y1: y(ay), x2: x(bx), y2: y(by) }];
    }),
  );

  const context = $derived(households.groups.filter((g) => traceColor(g) === undefined));
  const ageGroups = $derived(households.groups.filter((g) => g.dimension === "age"));
  const path = (gs: readonly Group[], when: number): string =>
    gs
      .flatMap((g) => {
        const t = g.years.get(when);
        return t === undefined ? [] : [at(t).map(String).join(",")];
      })
      .map((p, i) => `${i === 0 ? "M" : "L"}${p}`)
      .join("");
  /**
   * The year's age and income paths, each point with its label: income labels sit above their
   * points; the youngest age band's to its left, clear of its drift arrow; later bands' below where
   * the arc still climbs to the right (so they clear the next segment), else to the right.
   */
  const lines = $derived(
    (["age", "income"] as const).map((d) => {
      const gs = households.groups.filter((g) => g.dimension === d);
      const points = gs.flatMap((g, i) => {
        const t = g.years.get(year);
        if (t === undefined) return [];
        const [px, py] = at(t);
        const next = gs[i + 1]?.years.get(year);
        const side: "left" | "right" | "below" | "above" =
          d === "income"
            ? "above"
            : i === 0
              ? "left"
              : next !== undefined && next.mortgage > t.mortgage
                ? "below"
                : "right";
        return [
          {
            g,
            px,
            py,
            lx: side === "right" ? px + 9 : side === "left" ? px - 9 : px,
            ly: side === "below" ? py + 15 : side === "above" ? py - 9 : py,
            dy: side === "above" ? "0" : "0.34em",
            anchor: side === "right" ? "start" : side === "left" ? "end" : "middle",
          },
        ];
      });
      return { d, color: TRACED[d], points, now: path(gs, year) };
    }),
  );
  /** Each age band's move from the first year to the year shown, in px; short ones get no arrow. */
  const drift = $derived(
    ageGroups.flatMap((g) => {
      const a = g.years.get(first);
      const b = g.years.get(year);
      if (a === undefined || b === undefined) return [];
      const [ax, ay] = at(a);
      const [bx, by] = at(b);
      const len = Math.hypot(bx - ax, by - ay);
      return [{ g, ax, ay, bx, by, len, long: len > 14 }];
    }),
  );
  /** The first year's label goes beside its rightmost point, which sits in open space. */
  const ghostLabel = $derived(
    year === first
      ? undefined
      : drift.reduce<(typeof drift)[number] | undefined>(
          (best, d) => (best === undefined || d.ax > best.ax ? d : best),
          undefined,
        ),
  );

  // Hover: the nearest group in the year shown, within reach.
  let hover = $state.raw<Group>();
  const REACH = 22;
  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const px = e.clientX - box.left;
    const py = e.clientY - box.top;
    let best: Group | undefined;
    let dist = REACH * REACH;
    for (const g of households.groups) {
      const t = g.years.get(year);
      if (t === undefined) continue;
      const [gx, gy] = at(t);
      const d = (gx - px) ** 2 + (gy - py) ** 2;
      if (d < dist) {
        dist = d;
        best = g;
      }
    }
    hover = best;
  }
  const shown = $derived(households.groups.filter((g) => g.years.has(year)));
  function key(e: KeyboardEvent) {
    const n = shown.length;
    const i = hover === undefined ? -1 : shown.indexOf(hover);
    if (e.key === "ArrowRight" || e.key === "ArrowDown") hover = shown[(i + 1) % n];
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") hover = shown[(i - 1 + n) % n];
    else if (e.key === "Escape") hover = undefined;
    else return;
    e.preventDefault();
  }

  /** The hovered group in the year shown and in its own first year (later than `first` for some). */
  const tip = $derived.by(() => {
    if (hover === undefined) return undefined;
    const now = hover.years.get(year);
    if (now === undefined) return undefined;
    const from = Math.min(...hover.years.keys());
    const then = hover.years.get(from);
    if (then === undefined) return undefined;
    const [px, py] = at(now);
    const [tx, ty] = at(then);
    return { g: hover, from, now, then, px, py, tx, ty };
  });
  const valueText = $derived(
    tip === undefined
      ? `Household groups in ${String(year)}; arrow keys step through them`
      : `${tip.g.label} (${DIMENSIONS[tip.g.dimension]}), ${String(year)}: ${formatPercent(tip.now.mortgage, 0)} with a mortgage, ${formatPercent(tip.now.outright, 0)} own outright, ${formatPercent(tip.now.renting, 0)} rent`,
  );
  const allNow = $derived(households.all.get(year));
</script>

<div
  class="font-chart relative outline-none focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Share of each household group with a mortgage against the share owning outright"
  aria-valuemin={0}
  aria-valuemax={Math.max(0, shown.length - 1)}
  aria-valuenow={hover === undefined ? 0 : shown.indexOf(hover)}
  aria-valuetext={valueText}
  onkeydown={key}
  onblur={() => (hover = undefined)}
  onpointermove={point}
  onpointerleave={() => (hover = undefined)}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      <defs>
        <marker
          id="tenure-arrow"
          viewBox="0 0 10 10"
          refX="16"
          refY="5"
          markerWidth="6"
          markerHeight="6"
          orient="auto-start-reverse"
        >
          <path d="M0,1L9,5L0,9Z" fill={ink.secondary} />
        </marker>
      </defs>

      <!-- Axes and the renter diagonals. -->
      <line x1={x(0)} x2={x(0)} y1={M.top} y2={height - M.bottom} stroke={ink.axis} />
      <line x1={M.left} x2={width - M.right} y1={y(0)} y2={y(0)} stroke={ink.axis} />
      {#each x.ticks(8) as t (t)}
        <text
          x={x(t)}
          y={height - M.bottom + 16}
          text-anchor="middle"
          class="fill-secondary text-[11px]">{t}%</text
        >
      {/each}
      {#each y.ticks(7) as t (t)}
        <text
          x={M.left - 6}
          y={y(t)}
          dy="0.34em"
          text-anchor="end"
          class="fill-secondary text-[11px]">{t}%</text
        >
      {/each}
      <text x={width - M.right} y={height - 6} text-anchor="end" class="fill-secondary text-[11px]"
        >own with a mortgage →</text
      >
      <text x={M.left + 6} y={M.top - 8} class="fill-secondary text-[11px]"
        >↑ own outright, no mortgage</text
      >
      {#each diagonals as d (d.renting)}
        <line x1={d.x1} y1={d.y1} x2={d.x2} y2={d.y2} stroke={ink.axis} stroke-dasharray="2 4" />
        <text x={d.x1 + 4} y={d.y1 + 12} class="fill-secondary text-[10px]">{d.renting}% rent</text>
      {/each}

      <!-- Every other group in the year shown; the hovered one's siblings darken. -->
      {#each context as g (g.code)}
        {@const t = g.years.get(year)}
        {#if t}
          <circle
            cx={x(t.mortgage)}
            cy={y(t.outright)}
            r={hover === g ? 5 : hover?.dimension === g.dimension ? 4 : 3.5}
            fill={hover === g
              ? ink.primary
              : hover?.dimension === g.dimension
                ? ink.secondary
                : ink.axis}
            stroke={ink.primary}
            stroke-width="0.5"
          />
        {/if}
      {/each}

      <!-- Age then (dashed, hollow) and its drift to the year shown, labelled at its rightmost point. -->
      <path
        d={path(ageGroups, first)}
        fill="none"
        stroke={ink.primary}
        stroke-width="2.5"
        stroke-dasharray="4 3"
      />
      <path
        d={path(ageGroups, first)}
        fill="none"
        stroke={TRACED.age}
        stroke-width="1.5"
        stroke-dasharray="4 3"
      />
      {#each drift as d (d.g.code)}
        <circle cx={d.ax} cy={d.ay} r="3" fill="none" stroke={ink.primary} stroke-width="3" />
        <circle cx={d.ax} cy={d.ay} r="3" fill={ink.light} stroke={TRACED.age} stroke-width="1.5" />
        {#if d.long}
          <line
            x1={d.ax}
            y1={d.ay}
            x2={d.bx}
            y2={d.by}
            stroke={ink.secondary}
            marker-end="url(#tenure-arrow)"
          />
        {/if}
      {/each}
      {#if ghostLabel}
        <text
          x={ghostLabel.ax + 8}
          y={ghostLabel.ay}
          dy="0.34em"
          class="text-[11px]"
          fill={ink.primary}
          paint-order="stroke"
          stroke={ink.surface}
          stroke-width="3">{first}</text
        >
      {/if}

      <!-- Age and income in the year shown. -->
      {#each lines as l (l.d)}
        <!-- Edged in black, as yellow is faint on the page. -->
        <path d={l.now} fill="none" stroke={ink.primary} stroke-width="3.25" />
        <path d={l.now} fill="none" stroke={l.color} stroke-width="2" />
        {#each l.points as p (p.g.code)}
          <circle
            cx={p.px}
            cy={p.py}
            r={hover === p.g ? 6.5 : 5}
            fill={l.color}
            stroke={ink.primary}
          />
          <text
            x={p.lx}
            y={p.ly}
            dy={p.dy}
            text-anchor={p.anchor}
            class="fill-ink text-[11px]"
            paint-order="stroke"
            stroke={ink.surface}
            stroke-width="3">{p.g.label}</text
          >
        {/each}
      {/each}

      {#if allNow}
        <circle
          cx={x(allNow.mortgage)}
          cy={y(allNow.outright)}
          r="5"
          fill={ink.light}
          stroke={ink.primary}
          stroke-width="2"
        />
        <text
          x={x(allNow.mortgage)}
          y={y(allNow.outright) + 16}
          dy="0.34em"
          text-anchor="middle"
          class="fill-ink text-[11px] font-semibold"
          paint-order="stroke"
          stroke={ink.surface}
          stroke-width="3">All households</text
        >
      {/if}

      <!-- The hovered context group's own drift. -->
      {#if tip && traceColor(tip.g) === undefined && tip.from !== year}
        <circle
          cx={tip.tx}
          cy={tip.ty}
          r="3"
          fill={ink.light}
          stroke={ink.secondary}
          stroke-width="1.5"
        />
        <line
          x1={tip.tx}
          y1={tip.ty}
          x2={tip.px}
          y2={tip.py}
          stroke={ink.secondary}
          marker-end="url(#tenure-arrow)"
        />
      {/if}
    </svg>

    {#if tip}
      <Tip x={tip.px} y={tip.py} {width} {height}>
        <p class="flex items-center gap-1.5 font-semibold">
          <span
            class="inline-block size-2.5 shrink-0 rounded-full border border-ink"
            style:background-color={traceColor(tip.g) ?? OTHERS}
          ></span>
          {tip.g.label}
        </p>
        <p class="text-secondary">{DIMENSIONS[tip.g.dimension]}</p>
        <table class="mt-1.5 w-full tabular-nums">
          <thead>
            <tr class="text-secondary">
              <th class="text-left font-normal"></th>
              <th class="text-right font-normal">{tip.from}</th>
              <th class="text-right font-semibold">{year}</th>
            </tr>
          </thead>
          <tbody>
            {#each [["With a mortgage", "mortgage"], ["Own outright", "outright"], ["Rent", "renting"]] as const as [label, k] (k)}
              <tr>
                <td class="pr-2 text-secondary">{label}</td>
                <td class="text-right">{tip.from === year ? "" : formatPercent(tip.then[k], 0)}</td>
                <td class="text-right font-semibold">{formatPercent(tip.now[k], 0)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </Tip>
    {/if}
  {/if}
</div>
