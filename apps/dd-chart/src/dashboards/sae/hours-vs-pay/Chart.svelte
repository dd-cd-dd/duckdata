<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { follow } from "../follow.svelte";
  import { formatCount, formatDollars, formatHours, ordinal } from "../format";
  import Tip from "../Tip.svelte";
  import { pointing } from "../ui";
  import type { Point, Scatter } from "./model";

  let { scatter }: { scatter: Scatter } = $props();

  let width = $state(0);
  const id = $props.id();
  // The dot under the pointer or the keyboard's cursor.
  let active = $state.raw<Point>();

  const GAP = 16;
  const cols = $derived(width >= 600 ? 3 : 2);
  const panel = $derived(Math.max(0, (width - GAP * (cols - 1)) / cols));
  const height = $derived(Math.round(Math.min(230, Math.max(150, panel * 0.62))));
  const M = { top: 6, right: 8, bottom: 20, left: 30 } as const;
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

  const key = (p: Point) => `${p.code}/${p.fips}`;

  // The followed state is ringed in every panel, here and in the job share chart.
  function pick() {
    if (active !== undefined) follow.fips = follow.fips === active.fips ? "" : active.fips;
  }

  // Up and down move to the next better or worse paid state in the panel; left and right keep the
  // state and move to the panel before or after that publishes it.
  function step(e: KeyboardEvent) {
    const now = active;
    // Even stays in the panel, odd with the state; the first two step back.
    const arrow = ["ArrowUp", "ArrowLeft", "ArrowDown", "ArrowRight"].indexOf(e.key);
    if (now !== undefined && e.key === "Escape") active = undefined;
    else if (now !== undefined && e.key === "Enter") pick();
    else if (arrow === -1) return;
    else if (now === undefined)
      active = scatter.points.find((p) => p.fips === follow.fips) ?? scatter.points[0];
    else {
      const line = scatter.points.filter((p) =>
        arrow % 2 === 0 ? p.code === now.code : p.fips === now.fips,
      );
      active = line[line.indexOf(now) + (arrow < 2 ? -1 : 1)] ?? now;
    }
    e.preventDefault();
  }
</script>

<p class="font-chart axis-title">Average hourly pay</p>
<div
  bind:clientWidth={width}
  role="grid"
  tabindex="0"
  aria-label="Average weekly hours against average hourly earnings, one panel per industry and one dot per state: up and down move between states in a panel, left and right between panels for one state; Enter follows the state, Esc leaves"
  aria-activedescendant={active === undefined ? undefined : `${id}-${key(active)}`}
  class="font-chart relative grid items-end outline-none focus-visible:ring-2 focus-visible:ring-ink/30"
  style:grid-template-columns="repeat({cols}, minmax(0, 1fr))"
  style:column-gap="{GAP}px"
  style:row-gap="14px"
  onkeydown={step}
  onblur={() => (active = undefined)}
>
  {#if width > 0}
    {#each scatter.industries as industry (industry.code)}
      <div role="row" aria-label={industry.label} class="relative">
        <p class="axis-title mb-0.5 leading-tight">{industry.label}</p>
        <div
          class="relative touch-pan-y"
          class:cursor-pointer={active !== undefined}
          role="presentation"
          onclick={pick}
          {...pointing(
            (px, py) => {
              const away = (p: Point) => Math.hypot(x(p.hours) - px, y(p.hourly) - py);
              active = industry.points
                .filter((p) => away(p) < 14)
                .toSorted((a, b) => away(a) - away(b))[0];
            },
            () => (active = undefined),
          )}
        >
          <svg width={panel} {height} class="block">
            <g aria-hidden="true">
              {#each y.ticks(3) as t (t)}
                <line x1={M.left} x2={panel - M.right} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
                <text x={M.left - 4} y={y(t)} dy="0.32em" text-anchor="end" class="tick">${t}</text>
              {/each}
              {#each x.ticks(3) as t (t)}
                <text x={x(t)} y={height - 4} text-anchor="middle" class="tick">{t}</text>
              {/each}
              <line
                x1={M.left}
                x2={panel - M.right}
                y1={height - M.bottom}
                y2={height - M.bottom}
                stroke={ink.axis}
              />
            </g>
            <!-- Every industry's dots, grey: the shape this panel's cloud sits in. -->
            <g aria-hidden="true">
              {#each scatter.points as p (key(p))}
                <circle cx={x(p.hours)} cy={y(p.hourly)} r="2" fill={ink.axis} fill-opacity="0.6" />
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
                stroke={ink.surface}
                stroke-width="0.75"
              />
            {/each}
            {#each industry.points as p (p.fips)}
              {#if p.fips === active?.fips || p.fips === follow.fips}
                <circle
                  aria-hidden="true"
                  cx={x(p.hours)}
                  cy={y(p.hourly)}
                  r="6.5"
                  fill="none"
                  stroke={ink.primary}
                  stroke-width={p.fips === active?.fips ? 2 : 1}
                />
              {/if}
            {/each}
          </svg>
          {#if active?.code === industry.code}
            <Tip
              x={x(active.hours)}
              top={y(active.hourly) - 24}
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
                  value: `${ordinal(industry.points.indexOf(active) + 1)} of ${String(industry.points.length)} by hourly pay`,
                },
              ]}
            />
          {/if}
        </div>
      </div>
    {/each}
  {/if}
</div>
<p class="font-chart axis-title text-center">Average paid hours a week</p>
