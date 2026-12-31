<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { MARKED, marked } from "../marked.svelte";
  import { formatChange, formatCount, formatPercent } from "../format";
  import { scrub } from "../scrub";
  import Tip from "../Tip.svelte";
  import { HEIGHT, WIDTH, type Comparison, type County, type Figure } from "./load";
  import { BARS, DOWN, SPLIT, UP, binColor, type Model } from "./model";

  // The map and its legend, a histogram of the same counties by the same colour classes. Pointing
  // at a county names it and marks its bar; pointing at a bar picks out its counties on the map.
  let { comparison, model }: { comparison: Comparison; model: Model } = $props();

  let width = $state(0);
  const mapHeight = $derived((width * HEIGHT) / WIDTH);
  /** The index of the county under the pointer, and where the pointer is on the map. */
  let pointed = $state.raw<{ i: number; x: number; y: number }>();
  /** The histogram bar under the pointer or the keyboard. */
  let bar = $state<number>();
  const county = $derived(
    pointed && bar === undefined ? comparison.counties[pointed.i] : undefined,
  );

  function point(e: PointerEvent & { readonly currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const i = e.target instanceof SVGPathElement ? Number(e.target.dataset["i"]) : NaN;
    pointed = { i, x: e.clientX - box.left, y: e.clientY - box.top };
  }
  const figure = (f: Figure) =>
    typeof f === "number" ? formatCount(f) : f === "withheld" ? "withheld" : "no figure";
  const whyNone = ({ id, from, to }: County) =>
    from === "withheld" || to === "withheld"
      ? "Withheld to protect employers' confidentiality."
      : id.startsWith("09")
        ? "Connecticut now reports nine planning regions instead of its counties."
        : "The census does not list this county in every year.";

  // The histogram's geometry, in pixels of its own width.
  const [top, base] = [30, 114];
  const histWidth = $derived(Math.min(width, 640));
  const unit = $derived(histWidth / BARS);
  const x = $derived(scaleLinear([0, BARS - 1], [unit / 2, histWidth - unit / 2]));
  const y = $derived(scaleLinear([0, Math.max(1, ...model.bins)], [base, top]));
  /** Where colour class `k` starts, counted from zero. */
  const xOfEdge = (k: number) => (1 + (k + DOWN) * SPLIT) * unit;
  const zero = $derived(xOfEdge(0));

  /** An edge `k` classes from zero: "+20%", "−2.5%". */
  const edge = (k: number) => formatChange(k * model.step).replace(".0%", "%");
  const describe = (i: number) =>
    `${formatCount(model.bins[i] ?? 0)} of ${formatCount(model.binOf.size)} counties ${
      i === 0
        ? `fell more than ${formatPercent(DOWN * model.step)}`
        : i === BARS - 1
          ? `grew ${formatPercent(UP * model.step)} or more`
          : `changed ${edge((i - 1) / SPLIT - DOWN)} to ${edge(i / SPLIT - DOWN)}`
    }`;
</script>

<!-- A tap keeps its tooltip until the next press anywhere. -->
<svelte:window onpointerdowncapture={() => (pointed = undefined)} />

<div bind:clientWidth={width} class="space-y-2 font-chart">
  <div class="relative">
    <svg
      viewBox="0 0 {WIDTH} {HEIGHT}"
      class="block h-auto w-full"
      role="img"
      aria-label="Map of US counties coloured by change in jobs from {comparison.from} to {comparison.to}"
      onpointerdown={point}
      onpointermove={point}
      onpointerleave={(e) => {
        if (e.pointerType !== "touch") pointed = undefined;
      }}
    >
      <defs>
        <pattern
          id="cjc-none"
          width="4"
          height="4"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(45)"
        >
          <rect width="4" height="4" fill={ink.surface} />
          <line x1="0" y1="0" x2="0" y2="4" stroke={ink.mixed} stroke-width="1.2" />
        </pattern>
      </defs>
      <g stroke={ink.surface} stroke-width="0.25" stroke-linejoin="round">
        {#each comparison.counties as c, i (c.id)}
          {@const bin = model.binOf.get(c.id)}
          <path
            d={c.d}
            data-i={i}
            fill={bar !== undefined && bin !== bar
              ? ink.track
              : bin === undefined
                ? "url(#cjc-none)"
                : binColor(bin)}
          />
        {/each}
      </g>
      <g fill="none" stroke-linejoin="round" pointer-events="none">
        <path d={comparison.borders} stroke={ink.surface} />
        <path
          d={comparison.states.get(marked.state)}
          stroke={MARKED}
          vector-effect="non-scaling-stroke"
          stroke-width="2"
        />
        <path d={county?.d} stroke={ink.primary} stroke-width="1.5" />
      </g>
    </svg>
    {#if pointed && county}
      {@const below = pointed.y > mapHeight / 2}
      <Tip
        title={county.name}
        facts={[
          { label: `Jobs in ${String(comparison.from)}`, value: figure(county.from) },
          { label: `Jobs in ${String(comparison.to)}`, value: figure(county.to) },
          ...(county.change === undefined
            ? []
            : [{ label: "Change", value: formatChange(county.change), strong: true }]),
        ]}
        note={county.change === undefined ? whyNone(county) : undefined}
        left={pointed.x + 14}
        top={below ? undefined : pointed.y + 14}
        bottom={below ? mapHeight - pointed.y + 14 : undefined}
      />
    {/if}
  </div>

  {#if width > 0}
    <div class="relative">
      <svg
        width={histWidth}
        height={base + 40}
        class="block touch-pan-y overflow-visible outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
        aria-label="Counties by change in jobs, coloured as on the map"
        aria-valuetext={describe(bar ?? BARS - 1)}
        {...scrub(x, [0, BARS - 1], bar, (i) => (bar = i))}
      >
        <text x={zero - 6} y={12} text-anchor="end" class="mark-label" fill={ink.primary}
          >{formatCount(model.fewer)} counties lost jobs</text
        >
        <text x={zero + 6} y={12} class="mark-label" fill={ink.primary}
          >{formatCount(model.binOf.size - model.fewer)} did not</text
        >
        <line x1={zero} x2={zero} y1={2} y2={base} stroke={ink.primary} />
        {#each model.bins as n, i (i)}
          <!-- A wider gap sets the end bars apart: they hold everything past the scale. -->
          {@const gap = i === 0 || i === BARS - 1 ? 8 : 2}
          <rect
            x={i * unit + (i === 0 ? 1 : gap - 1)}
            y={y(n)}
            width={unit - gap}
            height={base - y(n)}
            fill={binColor(i)}
            stroke={i === bar || (county && i === model.binOf.get(county.id))
              ? ink.primary
              : "none"}
            stroke-width="2"
          />
        {/each}
        <line x1={0} x2={histWidth} y1={base} y2={base} stroke={ink.axis} />
        {#each Array.from({ length: DOWN + UP - 1 }, (_, j) => j - DOWN + 1) as k (k)}
          {#if histWidth >= 480 || k % 2 === 0}
            <text x={xOfEdge(k)} y={base + 16} text-anchor="middle" class="tick">{edge(k)}</text>
          {/if}
        {/each}
        <text x={0} y={base + 16} class="tick">&lt; {edge(-DOWN)}</text>
        <text x={histWidth} y={base + 16} text-anchor="end" class="tick">≥ {edge(UP)}</text>
        <text x={histWidth / 2} y={base + 34} text-anchor="middle" class="axis-title"
          >Number of counties by change in jobs, {comparison.from} to {comparison.to}</text
        >
      </svg>
      {#if bar !== undefined}
        <Tip title={describe(bar)} left={bar * unit} bottom={base + 44} />
      {/if}
    </div>
  {/if}
</div>
