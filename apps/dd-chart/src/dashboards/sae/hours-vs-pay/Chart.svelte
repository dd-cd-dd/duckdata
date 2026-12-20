<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatCount, formatDollars, formatHours, ordinal } from "../format";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import type { Point, Scatter } from "./model";

  let {
    scatter,
    followed = "",
  }: {
    scatter: Scatter;
    /** The chosen state's fips, or "": its dot is ringed in every panel. */
    followed?: string;
  } = $props();

  let width = $state(0);
  const id = $props.id();
  // The dot under the pointer or the keyboard's cursor.
  let active = $state.raw<Point>();

  const font = 10;
  const GAP = 16;
  const cols = $derived(width >= 600 ? 3 : 2);
  const panel = $derived(Math.max(0, (width - GAP * (cols - 1)) / cols));
  const height = $derived(Math.round(Math.min(230, Math.max(150, panel * 0.62))));
  const M = { top: 6, right: 8, bottom: 18, left: 30 } as const;
  const extent = (values: readonly number[]): [number, number] => [
    Math.min(...values),
    Math.max(...values),
  ];
  // One pair of scales for every panel, so a cloud's place can be compared across them.
  const x = $derived(
    scaleLinear()
      .domain(extent(scatter.points.map((p) => p.hours)))
      .nice()
      .range([M.left, panel - M.right]),
  );
  const y = $derived(
    scaleLinear()
      .domain(extent(scatter.points.map((p) => p.hourly)))
      .nice()
      .range([height - M.bottom, M.top]),
  );

  const shown = $derived(active?.fips ?? followed);
  const shownName = $derived(scatter.states.find((s) => s.fips === shown)?.name ?? "");
  const key = (p: Point) => `${p.code}/${p.fips}`;
  const ladder = (fips: string): Point[] => scatter.points.filter((p) => p.fips === fips);

  function point(e: PointerEvent, code: string) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : null
    )?.getBoundingClientRect();
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    let best: Point | undefined;
    let distance = 14;
    for (const p of scatter.industries.find((i) => i.code === code)?.points ?? []) {
      const d = Math.hypot(x(p.hours) - px, y(p.hourly) - py);
      if (d < distance) [best, distance] = [p, d];
    }
    active = best;
  }

  // Up and down move to the next better or worse paid state in the panel; left and right keep the
  // state and move to the panel before or after that publishes it.
  function step(e: KeyboardEvent) {
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    if (!["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)) return;
    e.preventDefault();
    const now = active;
    if (now === undefined) {
      active = scatter.points.find((p) => p.fips === followed) ?? scatter.points[0];
      return;
    }
    if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      const own = scatter.industries.find((i) => i.code === now.code);
      active = own?.points[now.rank - 1 + (e.key === "ArrowUp" ? -1 : 1)] ?? now;
      return;
    }
    const steps = ladder(now.fips);
    active = steps[steps.indexOf(now) + (e.key === "ArrowLeft" ? -1 : 1)] ?? now;
  }
</script>

<div
  bind:clientWidth={width}
  role="grid"
  tabindex="0"
  aria-label="Average weekly hours against average hourly earnings, one panel per industry and one dot per state: up and down move between states in a panel, left and right between panels for one state; Esc leaves"
  aria-activedescendant={active === undefined ? undefined : `${id}-${key(active)}`}
  class="font-chart relative grid outline-none focus-visible:ring-2 focus-visible:ring-ink/30"
  style:grid-template-columns="repeat({cols}, minmax(0, 1fr))"
  style:column-gap="{GAP}px"
  style:row-gap="14px"
  onkeydown={step}
  onblur={() => (active = undefined)}
>
  {#if width > 0}
    {#each scatter.industries as industry (industry.code)}
      {@const ringed = industry.points.find((p) => p.fips === shown)}
      <div role="row" aria-label={industry.label} class="relative">
        <p class="truncate text-[13px] leading-tight font-medium">{industry.label}</p>
        <p class="mb-0.5 truncate text-xs text-secondary tabular-nums">
          {#if shownName === ""}
            median {formatHours(industry.hours)} h, {formatDollars(industry.hourly)} · {industry
              .points.length} states
          {:else if ringed === undefined}
            {shownName}: not published
          {:else}
            <span class="text-ink"
              >{formatHours(ringed.hours)} h, {formatDollars(ringed.hourly)}</span
            >
            · {ordinal(ringed.rank)} of {ringed.of} by pay
          {/if}
        </p>
        <div
          class="relative"
          role="presentation"
          onpointermove={(e) => {
            point(e, industry.code);
          }}
          onpointerleave={() => (active = undefined)}
        >
          <svg width={panel} {height} class="block">
            <g aria-hidden="true" font-size={font} fill={ink.secondary}>
              {#each y.ticks(4) as t (t)}
                <line x1={M.left} x2={panel - M.right} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
                <text x={M.left - 4} y={y(t)} dy="0.32em" text-anchor="end">${t}</text>
              {/each}
              {#each x.ticks(5) as t (t)}
                <text x={x(t)} y={height - 4} text-anchor="middle">{t}h</text>
              {/each}
              <line
                x1={M.left}
                x2={panel - M.right}
                y1={height - M.bottom}
                y2={height - M.bottom}
                stroke={ink.axis}
              />
            </g>
            <!-- Every other industry's dots, grey: the shape this panel's cloud sits in. -->
            <g aria-hidden="true">
              {#each scatter.points as p (key(p))}
                {#if p.code !== industry.code}
                  <circle
                    cx={x(p.hours)}
                    cy={y(p.hourly)}
                    r="2"
                    fill={ink.axis}
                    fill-opacity="0.6"
                  />
                {/if}
              {/each}
            </g>
            {#each industry.points as p (p.fips)}
              <circle
                id="{id}-{key(p)}"
                role="gridcell"
                aria-label="{p.state}: {formatHours(p.hours)} hours, {formatDollars(
                  p.hourly,
                )} an hour"
                cx={x(p.hours)}
                cy={y(p.hourly)}
                r="3.5"
                fill={palette.categorical[0]}
                stroke={ink.primary}
                stroke-width="0.75"
              />
            {/each}
            <!-- Each panel names its best and worst paid state per hour. -->
            <g aria-hidden="true" font-size={font} fill={ink.secondary} pointer-events="none">
              {#each [industry.points[0], industry.points.at(-1)] as p (p?.fips)}
                {#if p !== undefined}
                  {@const right = x(p.hours) < panel - M.right - 24}
                  <text
                    x={x(p.hours) + (right ? 6 : -6)}
                    y={y(p.hourly)}
                    dy="0.32em"
                    text-anchor={right ? "start" : "end"}
                    paint-order="stroke"
                    stroke={ink.surface}
                    stroke-width="3"
                    stroke-linejoin="round">{p.postal}</text
                  >
                {/if}
              {/each}
            </g>
            {#if ringed !== undefined}
              <!-- A white ring, as one in black is lost among the dots' own outlines. -->
              <g aria-hidden="true" pointer-events="none" stroke={ink.primary}>
                <circle
                  cx={x(ringed.hours)}
                  cy={y(ringed.hourly)}
                  r="6.5"
                  fill={ink.light}
                  stroke-width={ringed === active ? 2 : 1}
                />
                <circle
                  cx={x(ringed.hours)}
                  cy={y(ringed.hourly)}
                  r="3.5"
                  fill={palette.categorical[0]}
                  stroke-width="0.75"
                />
              </g>
            {/if}
          </svg>
          {#if active?.code === industry.code}
            <Tip
              {...beside(x(active.hours), panel)}
              top={Math.max(0, y(active.hourly) - 24)}
              title={active.state}
              sub={industry.label}
              facts={[
                {
                  label: "Hours",
                  value: `${formatHours(active.hours)} (median ${formatHours(industry.hours)})`,
                },
                {
                  label: "Per hour",
                  value: `${formatDollars(active.hourly)} (median ${formatDollars(industry.hourly)})`,
                  strong: true,
                },
                { label: "Per week", value: `$${formatCount(active.weekly)}` },
                {
                  label: "Rank",
                  value: `${ordinal(active.rank)} of ${String(active.of)} by hourly pay`,
                },
              ]}
            />
          {/if}
        </div>
      </div>
    {/each}
  {/if}
</div>
