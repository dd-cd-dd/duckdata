<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatPercent } from "../format";
  import { OTHERS } from "../neutral";
  import { pointing } from "../pointer";
  import Tip from "../Tip.svelte";
  import { DIMENSIONS, type Dimension, type Group, type Households } from "./load";

  // `year` is the year drawn solid; the age bands' first year stays dashed and hollow behind it.
  let { households, year }: { households: Households; year: number } = $props();

  /** The two splits traced as paths. */
  const TRACED: Partial<Record<Dimension, string>> = {
    age: palette.categorical[0],
    income: palette.categorical[1],
  };
  const REACH = 22;
  const M = { top: 30, right: 18, bottom: 46, left: 38 } as const;
  let width = $state(0);
  const height = $derived(width < 640 ? 440 : 520);

  // Both axes run to the largest share any group reaches in any year, so scrubbing never rescales.
  const top = (k: "mortgage" | "outright"): number => {
    const shares = households.groups.flatMap((g) => [...g.years.values()].map((t) => t[k]));
    return Math.ceil((Math.max(...shares) + 4) / 10) * 10;
  };
  const x = $derived(scaleLinear([0, top("mortgage")], [M.left, width - M.right]));
  const y = $derived(scaleLinear([0, top("outright")], [height - M.bottom, M.top]));

  /** Each group published in the year shown: where it is, and where it was in its own first year. */
  const dots = $derived(
    households.groups.flatMap((g) => {
      const [then] = g.years.values();
      const now = g.years.get(year);
      if (then === undefined || now === undefined) return [];
      const at = [x(now.mortgage), y(now.outright)] as const;
      return [{ g, then, now, at, from: [x(then.mortgage), y(then.outright)] as const }];
    }),
  );
  type Dot = (typeof dots)[number];
  const age = $derived(dots.filter((d) => d.g.dimension === "age"));
  const income = $derived(dots.filter((d) => d.g.dimension === "income"));

  /** Where a label sits from its dot. */
  const SIDES = {
    left: { dx: -9, dy: 4, anchor: "end" },
    right: { dx: 9, dy: 4, anchor: "start" },
    above: { dx: 0, dy: -9, anchor: "middle" },
    below: { dx: 0, dy: 19, anchor: "middle" },
    belowLeft: { dx: 6, dy: 20, anchor: "end" },
    belowRight: { dx: 2, dy: 19, anchor: "start" },
  } as const;
  /** An age label keeps clear of the path to the next band and of the arrow that ends at its dot. */
  function ageSide({ now, at }: Dot, i: number): keyof typeof SIDES {
    const before = age[i - 1]?.now.mortgage;
    if (before === undefined) return at[0] > M.left + 62 ? "left" : "above";
    if ((age[i + 1]?.now.mortgage ?? 0) > now.mortgage) return "below";
    return before < now.mortgage ? "belowRight" : "right";
  }
  const labelled = $derived([
    ...age.map((d, i) => ({ ...d, ...SIDES[ageSide(d, i)] })),
    ...income.map((d) => ({ ...d, ...SIDES.above })),
    ...dots.filter((d) => d.g.dimension === "all").map((d) => ({ ...d, ...SIDES.belowLeft })),
  ]);

  let hover = $state.raw<Group>();
  const tip = $derived(dots.find((d) => d.g === hover));
  const index = $derived(dots.findIndex((d) => d.g === hover));
  function point(px: number, py: number) {
    let reach = REACH;
    hover = undefined;
    for (const { g, at } of dots) {
      const away = Math.hypot(at[0] - px, at[1] - py);
      if (away < reach) [reach, hover] = [away, g];
    }
  }
  function key(e: KeyboardEvent) {
    if (e.key === "ArrowRight" || e.key === "ArrowDown") hover = dots[(index + 1) % dots.length]?.g;
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp")
      hover = dots.at(Math.max(index, 0) - 1)?.g;
    else if (e.key === "Escape") hover = undefined;
    else return;
    e.preventDefault();
  }
</script>

<!-- A group's move from its own first year; one too short to see gets no arrow. -->
{#snippet move({ from, at }: Dot, color: string | undefined)}
  <circle cx={from[0]} cy={from[1]} r="3" fill={ink.hollow} stroke={color} stroke-width="1.5" />
  {#if Math.hypot(at[0] - from[0], at[1] - from[1]) > 14}
    <line
      x1={from[0]}
      y1={from[1]}
      x2={at[0]}
      y2={at[1]}
      stroke={ink.secondary}
      marker-end="url(#tenure-arrow)"
    />
  {/if}
{/snippet}

<div
  class="font-chart relative focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Share of each household group with a mortgage against the share owning outright"
  aria-valuemin={0}
  aria-valuemax={Math.max(0, dots.length - 1)}
  aria-valuenow={Math.max(0, index)}
  aria-valuetext={tip === undefined
    ? `Household groups in ${String(year)}; arrow keys step through them`
    : `${tip.g.label} (${DIMENSIONS[tip.g.dimension]}), ${String(year)}: ${formatPercent(tip.now.mortgage, 0)} with a mortgage, ${formatPercent(tip.now.outright, 0)} own outright, ${formatPercent(tip.now.renting, 0)} rent`}
  onkeydown={key}
  {...pointing(point, () => (hover = undefined))}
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

      <!-- Axes. -->
      <line x1={x(0)} x2={x(0)} y1={M.top} y2={height - M.bottom} stroke={ink.axis} />
      <line x1={M.left} x2={width - M.right} y1={y(0)} y2={y(0)} stroke={ink.axis} />
      {#each x.ticks(4) as t (t)}
        <text x={x(t)} y={height - M.bottom + 18} text-anchor="middle" class="tick">{t}%</text>
      {/each}
      {#each y.ticks(4) as t (t)}
        <text x={M.left - 6} y={y(t)} dy="0.34em" text-anchor="end" class="tick">{t}%</text>
      {/each}
      <text
        x={(M.left + width - M.right) / 2}
        y={height - 5}
        text-anchor="middle"
        class="axis-title">Own with a mortgage</text
      >
      <text x={0} y={14} class="axis-title">Own outright</text>

      <!-- The context groups; the hovered one's siblings darken. -->
      {#each dots as { g, at } (g.code)}
        {#if g.dimension !== "all" && TRACED[g.dimension] === undefined}
          {@const sibling = hover?.dimension === g.dimension}
          <circle
            cx={at[0]}
            cy={at[1]}
            r={hover === g ? 5 : sibling ? 4 : 3.5}
            fill={hover === g ? ink.primary : sibling ? ink.secondary : ink.axis}
          />
        {/if}
      {/each}

      <!-- Age then (dashed, hollow) and its move to the year shown; then every path before any label. -->
      <polyline
        points={age.map((d) => d.from.join(",")).join(" ")}
        fill="none"
        stroke={TRACED.age}
        stroke-width="1.5"
        stroke-dasharray="4 3"
      />
      {#each age as d (d.g.code)}
        {@render move(d, TRACED.age)}
      {/each}
      {#each [age, income] as ds, i (i)}
        <polyline
          points={ds.map((d) => d.at.join(",")).join(" ")}
          fill="none"
          stroke={i === 0 ? TRACED.age : TRACED.income}
          stroke-width="2"
        />
      {/each}
      {#if tip && tip.g.dimension !== "age"}
        {@render move(tip, ink.secondary)}
      {/if}
      {#each labelled as { g, at, dx, dy, anchor } (g.code)}
        <circle
          cx={at[0]}
          cy={at[1]}
          r={hover === g ? 6.5 : 5}
          fill={TRACED[g.dimension] ?? ink.hollow}
          stroke={g.dimension === "all" ? ink.primary : undefined}
          stroke-width="2"
        />
        <text
          x={at[0] + dx}
          y={at[1] + dy}
          text-anchor={anchor}
          class="mark-label"
          fill={ink.primary}
          paint-order="stroke"
          stroke={ink.surface}
          stroke-width="3">{g.label.replace(" fifth", "")}</text
        >
      {/each}
    </svg>

    {#if tip}
      {@const years = tip.then === tip.now ? [tip.now] : [tip.then, tip.now]}
      <Tip x={tip.at[0]} y={tip.at[1]} {width} {height}>
        <p class="flex items-center gap-1.5 font-semibold">
          <span
            class={[
              "inline-block size-2.5 shrink-0 rounded-full",
              tip.g.dimension === "all" && "border-2",
            ]}
            style:background-color={tip.g.dimension === "all"
              ? ink.hollow
              : (TRACED[tip.g.dimension] ?? OTHERS)}
          ></span>
          {tip.g.label}
        </p>
        <p class="text-secondary">{DIMENSIONS[tip.g.dimension]}</p>
        <table class="mt-1.5 w-full tabular-nums">
          <thead>
            <tr class="text-secondary">
              <th></th>
              {#each years as t (t.year)}
                <th class="pl-3 text-right font-normal last:font-semibold">{t.year}</th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each [["With a mortgage", "mortgage"], ["Own outright", "outright"], ["Rent", "renting"]] as const as [label, k] (k)}
              <tr>
                <td class="text-secondary">{label}</td>
                {#each years as t (t.year)}
                  <td class="pl-3 text-right last:font-semibold">{formatPercent(t[k], 0)}</td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
      </Tip>
    {/if}
  {/if}
</div>
