<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { GROUPS, type Group, type Year } from "./load";
  import YearSlider from "./YearSlider.svelte";

  // Each group's years joined in order through (delinquency, charge-off), on one shared scale, so
  // the big banks' loop and the rest's are drawn to the same size. Arrowheads on the long segments
  // give the direction of travel.
  let { years, active = $bindable() }: { years: readonly Year[]; active: Year | undefined } =
    $props();

  let width = $state(0);
  const height = 440;
  const [top, bottom, left, right] = [30, 46, 40, 16];
  const xEnd = $derived(Math.max(left + 1, width - right));
  const all = $derived(years.flatMap((d) => GROUPS.map((g) => d[g.key])));
  const x = $derived(
    scaleLinear()
      .domain([0, Math.max(...all.map((r) => r.delinquency))])
      .nice(7)
      .range([left, xEnd]),
  );
  const chargeOffs = $derived(all.map((r) => r.chargeOff));
  const y = $derived(
    scaleLinear()
      .domain([Math.min(0, ...chargeOffs), Math.ceil(Math.max(...chargeOffs))])
      .range([height - bottom, top]),
  );
  const at = (d: Year, g: Group["key"]) => [x(d[g].delinquency), y(d[g].chargeOff)] as const;

  /**
   * The big banks' years that stand clear of the years either side, each label on the left of the
   * direction of travel: the outside of a loop that runs clockwise. The tooltip names the rest.
   */
  const labels = $derived(
    years.flatMap((d, i) => {
      const [before, after] = [years[i - 1], years[i + 1]];
      if (before === undefined || after === undefined) return [];
      const [[px, py], [x0, y0], [x1, y1]] = [
        at(d, "large"),
        at(before, "large"),
        at(after, "large"),
      ];
      if (Math.min(Math.hypot(px - x0, py - y0), Math.hypot(x1 - px, y1 - py)) < 50) return [];
      const far = Math.hypot(x1 - x0, y1 - y0) || 1;
      const [ux, uy] = [(y1 - y0) / far, (x0 - x1) / far];
      const anchor = ux > 0.4 ? "start" : ux < -0.4 ? "end" : "middle";
      return [{ year: d.year, x: px + ux * 10, y: py + uy * 16, anchor }];
    }),
  );
  // The first and the latest year sit in the crowd near zero, so a line leads to each one's label.
  const ends = $derived(
    [
      { d: years[0], dx: 50, dy: -24 },
      { d: years.at(-1), dx: -12, dy: -50 },
    ].flatMap(({ d, ...to }) =>
      d === undefined ? [] : [{ year: d.year, xy: at(d, "large"), ...to }],
    ),
  );

  function nearest(px: number, py: number) {
    const distance = (d: Year) =>
      Math.min(...GROUPS.map((g) => Math.hypot(at(d, g.key)[0] - px, at(d, g.key)[1] - py)));
    const [best] = years.toSorted((a, b) => distance(a) - distance(b));
    return best !== undefined && distance(best) < 24 ? best : undefined;
  }
  // Beside the big banks' point; on a phone above or below it, as there is no room beside it.
  function tip(d: Year) {
    const [px, py] = at(d, "large");
    return [px, width >= 500 ? py : py < height / 2 ? py + 60 : py - 60] as const;
  }
</script>

<YearSlider
  {years}
  bind:active
  bind:width
  {height}
  label="Delinquency rate against charge-off rate, year by year"
  {nearest}
  {tip}
>
  {#each y.ticks(3) as t (t)}
    <line x1={left} x2={xEnd} y1={y(t)} y2={y(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
    <text x={left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick">{t}%</text>
  {/each}
  <line x1={left} x2={left} y1={top} y2={height - bottom} stroke={ink.axis} />
  {#each x.ticks(7) as t (t)}
    <text x={x(t)} y={height - bottom + 18} text-anchor="middle" class="tick">{t}%</text>
  {/each}
  <text x={(left + xEnd) / 2} y={height - 5} text-anchor="middle" class="axis-title"
    >Delinquent</text
  >
  <text x={0} y={14} class="axis-title">Charged off, annual rate</text>
  {#each GROUPS as g (g.key)}
    {@const points = years.map((d) => at(d, g.key))}
    <polyline
      points={points.join(" ")}
      fill="none"
      stroke={g.color}
      stroke-width={2}
      stroke-linejoin="round"
    />
    {#each points as [x1, y1], i (i)}
      {@const [x0, y0] = points[i - 1] ?? [x1, y1]}
      {@const angle = (Math.atan2(y1 - y0, x1 - x0) * 180) / Math.PI}
      {#if Math.hypot(x1 - x0, y1 - y0) >= 36}
        <path
          d="M-4.5,-4L4,0L-4.5,4Z"
          transform="translate({(x0 + x1) / 2} {(y0 + y1) / 2}) rotate({angle})"
          fill={g.color}
        />
      {/if}
    {/each}
  {/each}
  {#each ends as { year, xy: [px, py], dx, dy } (year)}
    <line x1={px} y1={py} x2={px + dx} y2={py + dy} stroke={ink.mixed} />
    <text x={px + dx} y={py + dy - 4} text-anchor="middle" class="mark-label" fill={ink.primary}
      >{year}</text
    >
  {/each}
  {#each GROUPS as g (g.key)}
    {#each years as d (d.year)}
      <circle
        cx={at(d, g.key)[0]}
        cy={at(d, g.key)[1]}
        r={active === d ? 5.5 : d === years.at(-1) ? 4 : 2.75}
        fill={g.color}
        stroke={active === d ? ink.primary : "none"}
        stroke-width="1.5"
      />
    {/each}
  {/each}
  {#each labels as l (l.year)}
    <text x={l.x} y={l.y} dy="0.32em" text-anchor={l.anchor} class="mark-label" fill={ink.primary}
      >{l.year}</text
    >
  {/each}
</YearSlider>
