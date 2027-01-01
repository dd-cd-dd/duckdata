<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { formatDollars, formatPercent } from "../format";
  import { MARKED } from "../marked.svelte";
  import { scrub } from "../scrub";
  import { textWidth } from "../text";
  import Tip from "../Tip.svelte";
  import { CAMPS, kept, MEASURES, rate, share, type Area, type Insurance } from "./load";

  // Left: each state's taxable share of private wages in the first and the latest year, one line
  // per state, darker the more of its share it lost. Right: what employers paid per $100 of
  // wages, nationally, every year, with the years private jobs fell shaded.
  let {
    data,
    mark = "",
  }: {
    data: Insurance;
    /** The two-digit FIPS code of a state to keep marked on the slope, "" for none. */
    mark?: string;
  } = $props();

  const { first, last } = $derived(data.us);
  const pct = (v: number) => formatPercent(v, 1);
  const cents = (v: number) => formatDollars(v, 2);
  const HEIGHT = 360;
  const top = 28;

  /** The slope's lines, the US last so that it is on top. */
  const areas = $derived([...data.states, data.us]);
  const marked = $derived(data.states.find((s) => mark !== "" && s.code.startsWith(mark)));
  let slopeWidth = $state(0);
  const slopeLeft = 40;
  /** The right margin holds the labels: the US, and the marked state's name. */
  const slopeRight = $derived(
    Math.max(
      slopeLeft + 80,
      slopeWidth - 20 - textWidth(marked?.name ?? "US", TEXT.markLabel, 600),
    ),
  );
  const sy = $derived(
    scaleLinear()
      .domain([0, Math.max(...areas.flatMap((a) => [share(a.first), share(a.last)]))])
      .range([HEIGHT - 12, top + 8]),
  );
  /** The US label stays level with its line; the marked state's keeps clear of it. */
  const labels = $derived.by(() => {
    const us = sy(share(last));
    if (marked === undefined) return [{ name: "US", y: us }];
    const own = sy(share(marked.last));
    const y = Math.abs(own - us) < 14 ? us + (own >= us ? 14 : -14) : own;
    return [
      { name: "US", y: us },
      { name: marked.name, y },
    ];
  });
  const color = (a: Area) =>
    a === data.us
      ? ink.primary
      : a === marked
        ? MARKED
        : (CAMPS.find((c) => kept(a) >= c.from) ?? CAMPS[2]).color;

  let picked = $state.raw<Area>();
  /** Picks the line nearest above or below the pointer. */
  function point(e: PointerEvent & { readonly currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const across = (e.clientX - box.left - slopeLeft) / (slopeRight - slopeLeft);
    const f = Math.max(0, Math.min(1, across));
    const gap = (a: Area) =>
      Math.abs(sy(share(a.first) * (1 - f) + share(a.last) * f) - (e.clientY - box.top));
    picked = areas.reduce((best, a) => (gap(a) < gap(best) ? a : best));
  }
  function key(e: KeyboardEvent) {
    const i = areas.findIndex((a) => a === picked);
    const steps: Readonly<Record<string, number>> = {
      ArrowUp: Math.max(0, i - 1),
      ArrowDown: Math.min(areas.length - 1, i + 1),
      Home: 0,
      End: areas.length - 1,
    };
    const to = steps[e.key];
    if (to === undefined) return;
    e.preventDefault();
    picked = areas[to];
  }

  let rateWidth = $state(0);
  const rateLeft = 46;
  const rateBottom = HEIGHT - 24;
  // Clamped, so that the shading of the first and the last year stops at the plot's edge.
  const rx = $derived(
    scaleLinear()
      .domain([first.year, last.year])
      .range([rateLeft, Math.max(rateLeft + 80, rateWidth - 16)])
      .clamp(true),
  );
  const ry = $derived(
    scaleLinear()
      .domain([0, Math.max(...data.nation.map(rate))])
      .range([rateBottom, top])
      .nice(5),
  );
  let year = $state<number>();
  const tax = $derived(data.nation.find((t) => t.year === year));
</script>

<div class="font-chart grid gap-6 md:grid-cols-[3fr_2fr]">
  <figure class="min-w-0">
    <figcaption class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <span class="axis-title">Taxable share of private wages, by state</span>
      <span class="flex flex-wrap items-center gap-x-3 gap-y-1 mark-label text-secondary">
        Kept of its {first.year} share:
        {#each CAMPS as c (c.label)}
          <span class="inline-flex items-center gap-1.5">
            <span class="on-white rounded-[2px] px-0.5 py-[5px]" aria-hidden="true">
              <span class="block h-0.5 w-5" style:background={c.color}></span>
            </span>
            {c.label}
          </span>
        {/each}
      </span>
    </figcaption>
    <div bind:clientWidth={slopeWidth} class="relative">
      {#if slopeWidth > 0}
        <svg
          width={slopeWidth}
          height={HEIGHT}
          role="listbox"
          aria-label="States: taxable share of private wages in {first.year} and {last.year}"
          aria-activedescendant={picked && `ui-${picked.code}`}
          tabindex="0"
          class="block touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
          onpointerdown={point}
          onpointermove={point}
          onpointerleave={(e) => e.pointerType !== "touch" && (picked = undefined)}
          onpointercancel={() => (picked = undefined)}
          onkeydown={key}
          onfocus={() => (picked ??= areas[0])}
          onblur={() => (picked = undefined)}
        >
          {#each sy.ticks(4) as t (t)}
            <text x={slopeLeft - 11} y={sy(t) + 4} text-anchor="end" class="tick"
              >{formatPercent(t)}</text
            >
          {/each}
          <text x={slopeLeft} y={14} text-anchor="middle" class="tick">{first.year}</text>
          <text x={slopeRight} y={14} text-anchor="middle" class="tick">{last.year}</text>
          <!-- The ramp's blues are lost on a dark figure. The field is wide enough for the picked line's ends. -->
          <g class="on-white">
            <rect
              x={slopeLeft - 7}
              y={top}
              width={slopeRight - slopeLeft + 14}
              height={sy(0) - top}
              fill={ink.surface}
            />
            {#each areas as a (a.code)}
              {@const strong = a === data.us || a === marked}
              <line
                id="ui-{a.code}"
                role="option"
                aria-selected={a === picked}
                aria-label="{a.name}: {pct(share(a.first))} to {pct(share(a.last))}"
                x1={slopeLeft}
                x2={slopeRight}
                y1={sy(share(a.first))}
                y2={sy(share(a.last))}
                stroke={color(a)}
                stroke-width={a === picked ? 3 : strong ? 2.5 : 1.5}
                stroke-opacity={picked === undefined || a === picked || strong ? 1 : 0.25}
              />
            {/each}
            <!-- Drawn again, above the other lines and edged, as orange is pale on white. -->
            {#if marked}
              <path
                d="M{slopeLeft},{sy(share(marked.first))} L{slopeRight},{sy(share(marked.last))}"
                stroke={ink.primary}
                stroke-width="4.5"
              />
              <use href="#ui-{marked.code}" />
            {/if}
            {#if picked}
              {#each [{ cx: slopeLeft, t: picked.first }, { cx: slopeRight, t: picked.last }] as { cx, t } (cx)}
                <circle
                  {cx}
                  cy={sy(share(t))}
                  r={4}
                  fill={color(picked)}
                  stroke={ink.surface}
                  stroke-width={2}
                />
              {/each}
            {/if}
          </g>
          {#each labels as { name, y } (name)}
            <text x={slopeRight + 11} y={y + 4} class="mark-label font-semibold" fill={ink.primary}
              >{name}</text
            >
          {/each}
        </svg>
        {#if picked}
          {@const { first, last } = picked}
          {@const high = sy((share(first) + share(last)) / 2) < HEIGHT / 2}
          <Tip
            title={picked.name}
            left={(slopeLeft + slopeRight) / 2 - 144}
            top={high ? undefined : top + 4}
            bottom={high ? 12 : undefined}
            width={288}
          >
            <div class="mt-1 grid grid-cols-[1fr_auto_auto] gap-x-3 text-right tabular-nums">
              <span class="col-start-2 text-secondary">{first.year}</span>
              <span class="text-secondary">{last.year}</span>
              {#each MEASURES as { label, show } (label)}
                <span class="text-left text-secondary">{label}</span>
                <span>{show(first)}</span>
                <span class="font-semibold">{show(last)}</span>
              {/each}
              <span class="col-span-2 text-left text-secondary">Taxable share kept</span>
              <span class="font-semibold">{pct(kept(picked))}</span>
            </div>
          </Tip>
        {/if}
      {/if}
    </div>
  </figure>

  <figure class="min-w-0">
    <figcaption class="axis-title">
      US employers' UI contributions per $100 of private wages
    </figcaption>
    <div bind:clientWidth={rateWidth} class="relative">
      {#if rateWidth > 0}
        <svg
          width={rateWidth}
          height={HEIGHT}
          aria-label="Year: contributions per $100 of private wages"
          aria-valuetext="{year ?? last.year}: {cents(rate(tax ?? last))}"
          class="block touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
          {...scrub(rx, [first.year, last.year], year, (y) => (year = y))}
        >
          {#each data.fell as y (y)}
            {@const x = rx(y - 0.5)}
            <rect
              {x}
              width={rx(y + 0.5) - x}
              y={top}
              height={rateBottom - top}
              fill={ink.wash}
              shape-rendering="crispEdges"
            />
          {/each}
          {#if data.fell[0] !== undefined}
            <text
              x={rx(data.fell[0] - 0.5) + 4}
              y={top + 12}
              class="mark-label"
              fill={ink.secondary}>private jobs fell</text
            >
          {/if}
          {#each ry.ticks(5) as t (t)}
            <text x={rateLeft - 8} y={ry(t) + 4} text-anchor="end" class="tick">{cents(t)}</text>
          {/each}
          {#each rx.ticks(rateWidth > 420 ? 6 : 3) as t (t)}
            <text x={rx(t)} y={HEIGHT - 6} text-anchor="middle" class="tick">{t}</text>
          {/each}
          <polyline
            points={data.nation.map((t) => [rx(t.year), ry(rate(t))].join()).join(" ")}
            fill="none"
            stroke={ink.primary}
            stroke-width={2}
            stroke-linejoin="round"
          />
          {#if tax}
            {@const x = rx(tax.year)}
            <line
              x1={x}
              x2={x}
              y1={top}
              y2={rateBottom}
              stroke={ink.primary}
              stroke-opacity={0.35}
            />
            <circle cx={x} cy={ry(rate(tax))} r={4} fill={ink.primary} />
          {/if}
        </svg>
        {#if tax}
          {@const x = rx(tax.year)}
          <Tip
            title={String(tax.year)}
            sub={data.fell.includes(tax.year) ? "Private jobs fell" : undefined}
            facts={[
              { label: "Paid per $100 of wages", value: cents(rate(tax)), strong: true },
              { label: "Share of wages taxable", value: pct(share(tax)) },
              {
                label: "Paid per $100 taxable",
                value: cents((100 * tax.contributions) / tax.taxable),
              },
            ]}
            left={x > rateWidth / 2 ? x - 236 : x + 12}
            top={24}
            width={224}
          />
        {/if}
      {/if}
    </div>
  </figure>
</div>
