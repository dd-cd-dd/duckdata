<script lang="ts">
  import { scaleLinear, scaleSqrt } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { shortName } from "../areas";
  import { formatChange, formatCount, formatMonth } from "../format";
  import Tip from "../Tip.svelte";
  import { along, pointing, stepping } from "../ui";
  import type { Against, Metro, Shock } from "./model";

  let { data }: { data: Shock } = $props();

  const M = { top: 12, right: 18, bottom: 44, left: 44 } as const;
  const PANELS: readonly { readonly key: Against; readonly title: string }[] = [
    { key: "fall", title: "Change in jobs, Feb to Apr 2020" },
    { key: "before", title: "Change in jobs, Feb 2015 to Feb 2020" },
  ];
  let width = $state(0);
  /** Side by side above this width, one under the other below it. */
  const wide = $derived(width >= 600);
  const plotH = $derived(wide ? 380 : 280);

  /** A measure's scale, its domain the values' range out to round steps. */
  const scale = (key: Against | "since") => {
    const values = data.metros.map((m) => m[key]);
    return scaleLinear()
      .domain([Math.min(...values), Math.max(...values)])
      .nice(8);
  };
  const ys = $derived(scale("since").range([plotH, 0]));
  // Both x axes are changes, drawn at one scale so the two clouds' slopes compare directly.
  const panels = $derived.by(() => {
    const scaled = PANELS.map((p) => {
      const xs = scale(p.key);
      const [lo = 0, hi = 0] = xs.domain();
      return { ...p, xs, lo, hi };
    });
    const spans = scaled.map(({ lo, hi }) => hi - lo);
    const sides = M.left + M.right;
    const perPoint = wide
      ? (width - 2 * sides) / spans.reduce((a, b) => a + b)
      : (width - sides) / Math.max(...spans);
    return scaled.map((p) => {
      const w = (p.hi - p.lo) * perPoint;
      return { ...p, w, xs: p.xs.range([0, w]) };
    });
  });
  type Panel = (typeof panels)[number];

  const rs = $derived(
    scaleSqrt()
      .domain([0, data.metros[0]?.jobs ?? 1])
      .range([0, wide ? 17 : 13]),
  );
  const radius = (m: Metro): number => Math.max(3, rs(m.jobs));

  /**
   * Labels for the named metros, at 6.2 px a character: right of the dot, else left of it, else
   * nudged up or down a line, and left off where every place meets a label already set.
   */
  const labels = ({ key, xs, w }: Panel) => {
    const placed: { text: string; left: number; right: number; y: number; end: boolean }[] = [];
    for (const m of data.named) {
      const text = shortName(m.name);
      const [x, gap, length] = [xs(m[key]), radius(m) + 3, text.length * 6.2];
      const fit = [0, -12, 12]
        .map((dy) => ys(m.since) + dy)
        .flatMap((y) => [
          { text, left: x + gap, right: x + gap + length, y, end: false },
          { text, left: x - gap - length, right: x - gap, y, end: true },
        ])
        .find(
          ({ left, right, y }) =>
            left >= 4 - M.left &&
            right <= w + M.right &&
            placed.every((p) => p.left > right || p.right < left || Math.abs(p.y - y) > 12),
        );
      if (fit) placed.push(fit);
    }
    return placed;
  };

  let hovered = $state.raw<{ readonly metro: Metro; readonly key: Against }>();
  function move({ key, xs }: Panel, px: number, py: number) {
    let nearest = 16;
    hovered = undefined;
    for (const metro of data.metros) {
      const d =
        Math.hypot(M.left + xs(metro[key]) - px, M.top + ys(metro.since) - py) -
        // Less than the full radius, so a small dot over a big one can still be reached.
        Math.min(4, radius(metro));
      if (d < nearest) [nearest, hovered] = [d, { metro, key }];
    }
  }
  const month = $derived(formatMonth(data.latest));
</script>

<div class="font-chart flex flex-wrap items-baseline gap-x-4">
  <p class="axis-title">
    Change in jobs, February 2020 to {formatMonth(data.latest, true)}{data.latest.preliminary
      ? " (preliminary)"
      : ""}
  </p>
  <p class="tick">
    Shaded: still fewer ({data.metros.filter((m) => m.since < 0).length} of {data.metros.length} metros).
    Line: the trend.
  </p>
</div>
<div class="font-chart {wide ? 'flex' : ''}" bind:clientWidth={width}>
  {#if width > 0}
    {#each panels as panel (panel.key)}
      {@const { key, title, w, xs, lo, hi } = panel}
      {@const { slope, intercept } = data.fits[key]}
      {@const metro = hovered?.key === key ? hovered.metro : undefined}
      <!-- The order the arrow keys take, left to right. -->
      {@const steps = data.metros.toSorted((a, b) => a[key] - b[key])}
      <div class="relative">
        <svg
          width={M.left + w + M.right}
          height={M.top + plotH + M.bottom}
          role="slider"
          tabindex="0"
          aria-label="Scatter of {data.metros
            .length} U.S. metros: change in jobs from February 2020 to {month} against {title}: left and right move between metros, Esc leaves"
          aria-valuemin={1}
          aria-valuemax={steps.length}
          aria-valuenow={metro ? steps.indexOf(metro) + 1 : 1}
          aria-valuetext={metro &&
            `${metro.name}: ${formatChange(metro.since)} to ${month}, ${formatChange(metro[key])} ${key === "fall" ? "Feb to Apr 2020" : "Feb 2015 to Feb 2020"}`}
          class="block touch-pan-y outline-none select-none focus-visible:ring-2 focus-visible:ring-ink/30"
          {...pointing(
            (px, py) => {
              move(panel, px, py);
            },
            () => (hovered = undefined),
          )}
          {...stepping(
            () => metro,
            (x) => (x === 0 ? undefined : along(steps, metro, x)),
            (to) => (hovered = to && { metro: to, key }),
          )}
        >
          <g transform="translate({M.left},{M.top})">
            <rect y={ys(0)} width={w} height={plotH - ys(0)} fill={ink.track} />
            {#each ys.ticks(4) as t (t)}
              <line x2={w} y1={ys(t)} y2={ys(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
              <text x={-6} y={ys(t)} dy="0.32em" text-anchor="end" class="tick"
                >{formatChange(t, 0)}</text
              >
            {/each}
            {#each xs.ticks(4) as t (t)}
              <text x={xs(t)} y={plotH + 16} text-anchor="middle" class="tick"
                >{formatChange(t, 0)}</text
              >
            {/each}
            <text x={w / 2} y={plotH + 40} text-anchor="middle" class="axis-title">{title}</text>
            <line
              x2={w}
              y1={ys(intercept + slope * lo)}
              y2={ys(intercept + slope * hi)}
              stroke={ink.tinted}
            />
            {#each data.metros as m (m.code)}
              <circle
                cx={xs(m[key])}
                cy={ys(m.since)}
                r={radius(m)}
                fill={palette.categorical[0]}
                fill-opacity={data.named.includes(m) ? 1 : 0.6}
                stroke={ink.surface}
                stroke-width="0.5"
              />
            {/each}
            {#each labels(panel) as { text, left, right, y, end } (text)}
              <text
                x={end ? right : left}
                {y}
                dy="0.32em"
                text-anchor={end ? "end" : "start"}
                class="mark-label"
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width={3}
                paint-order="stroke">{text}</text
              >
            {/each}
            {#if hovered}
              <circle
                cx={xs(hovered.metro[key])}
                cy={ys(hovered.metro.since)}
                r={radius(hovered.metro) + 2}
                fill="none"
                stroke={ink.primary}
                stroke-width="2"
              />
            {/if}
          </g>
        </svg>
        {#if metro}
          <Tip
            x={M.left + xs(metro[key])}
            gap={radius(metro) + 12}
            top={M.top + ys(metro.since) - 40}
            title={metro.name}
            sub="{formatCount(metro.jobs)} jobs in February 2020"
            facts={[
              { label: `Feb 2020 to ${month}`, value: formatChange(metro.since), strong: true },
              { label: "Feb to Apr 2020", value: formatChange(metro.fall) },
              { label: "Feb 2015 to Feb 2020", value: formatChange(metro.before) },
            ]}
          />
        {/if}
      </div>
    {/each}
  {/if}
</div>
