<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { change, ink } from "../../../palette";
  import { formatDollars, formatPercent } from "../format";
  import { MARKED } from "../marked.svelte";
  import Tip from "../Tip.svelte";
  import { kept, peaks, rate, share, taxablePerJob, type Insurance, type State } from "./load";

  // Left: each state's taxable share of private wages in the first and the latest year, one line
  // per state, coloured by how much of its share it kept. Right: what employers paid per $100 of
  // wages, nationally, every year, with the years private jobs fell shaded.
  let {
    data,
    mark = "",
  }: {
    data: Insurance;
    /** The two-digit FIPS code of a state to keep marked on the slope, "" for none. */
    mark?: string;
  } = $props();

  const first = $derived(data.nation[0]);
  const last = $derived(data.nation.at(-1));
  const pct = (v: number) => formatPercent(v, 1);
  const cents = (v: number) => formatDollars(v, 2);

  // Slope: the kept share (latest / first), blue where it fell and green where it rose, as far
  // each way: in doublings, stopped at one. The ramp starts where a line has 3:1 on white, without
  // its pale middle, and stops short of its dark ends, which the black US line would be lost among.
  const tint = (doublings: number): string =>
    change(Math.sign(doublings || 1) * (5.5 + 3 * Math.min(1, Math.abs(doublings))));
  /** The white field's room around the slopes. */
  const PAD = 6;

  let slopeWidth = $state(0);
  const SLOPE_H = 360;
  const [top, bottom] = [28, 12];
  const slopeLeft = 40;
  const slopeRight = $derived(Math.max(slopeLeft + 80, slopeWidth - 150));
  const sy = $derived(
    scaleLinear()
      .domain([
        0,
        Math.max(...data.states.map((s) => Math.max(share(s.first), share(s.last)))) + 0.02,
      ])
      .range([SLOPE_H - bottom, top]),
  );
  /** The marked state and where its label sits: clear of the US label, which stays put. */
  const markedState = $derived.by(() => {
    const s = mark === "" ? undefined : data.states.find((t) => t.code.startsWith(mark));
    if (s === undefined || last === undefined) return undefined;
    const [own, us] = [sy(share(s.last)), sy(share(last))];
    return { s, y: Math.abs(own - us) < 12 ? us + (own >= us ? 12 : -12) : own };
  });
  let picked = $state<string | undefined>(undefined);
  const pickedState = $derived(data.states.find((s) => s.code === picked));
  function pointSlope(e: PointerEvent) {
    if (!(e.currentTarget instanceof Element)) return;
    const box = e.currentTarget.getBoundingClientRect();
    const f = Math.max(
      0,
      Math.min(1, (e.clientX - box.left - slopeLeft) / (slopeRight - slopeLeft)),
    );
    const v = sy.invert(e.clientY - box.top);
    let best: State | undefined;
    for (const s of data.states) {
      const at = share(s.first) + f * (share(s.last) - share(s.first));
      if (
        best === undefined ||
        Math.abs(at - v) <
          Math.abs(share(best.first) + f * (share(best.last) - share(best.first)) - v)
      )
        best = s;
    }
    picked = best?.code;
  }
  function keySlope(e: KeyboardEvent) {
    const i = data.states.findIndex((s) => s.code === picked);
    const to = e.key === "ArrowDown" ? i + 1 : e.key === "ArrowUp" ? i - 1 : undefined;
    if (to === undefined) return;
    e.preventDefault();
    picked = data.states[Math.max(0, Math.min(data.states.length - 1, to))]?.code;
  }
  /** Named at the right end: the top and bottom state and the steepest fall. */
  const named = $derived.by(() => {
    const steepest = [...data.states].sort((a, b) => kept(a) - kept(b))[0];
    return new Set([data.states[0]?.code, data.states.at(-1)?.code, steepest?.code]);
  });

  // Rate: contributions per $100 of private wages, US, every year.
  let rateWidth = $state(0);
  const RATE_H = 360;
  const rateLeft = 40;
  const rateRight = $derived(Math.max(rateLeft + 80, rateWidth - 16));
  const rx = $derived(
    scaleLinear()
      .domain([first?.year ?? 0, last?.year ?? 1])
      .range([rateLeft, rateRight]),
  );
  const ry = $derived(
    scaleLinear()
      .domain([0, Math.max(...data.nation.map(rate)) * 1.15])
      .range([RATE_H - 24, top])
      .nice(),
  );
  const peaked = $derived(peaks(data.nation));
  /** Runs of consecutive years in which private jobs fell, as first and last year. */
  const spells = $derived(
    data.fell.reduce<[number, number][]>((runs, y) => {
      const run = runs.at(-1);
      if (run?.[1] === y - 1) run[1] = y;
      else runs.push([y, y]);
      return runs;
    }, []),
  );
  let year = $state<number | undefined>(undefined);
  const yearTax = $derived(data.nation.find((t) => t.year === year));
  function pointRate(e: PointerEvent) {
    if (!(e.currentTarget instanceof Element)) return;
    const box = e.currentTarget.getBoundingClientRect();
    year = Math.max(
      first?.year ?? 0,
      Math.min(last?.year ?? 0, Math.round(rx.invert(e.clientX - box.left))),
    );
  }
  function keyRate(e: KeyboardEvent) {
    const from = year ?? last?.year ?? 0;
    const to = e.key === "ArrowLeft" ? from - 1 : e.key === "ArrowRight" ? from + 1 : undefined;
    if (to === undefined) return;
    e.preventDefault();
    year = Math.max(first?.year ?? 0, Math.min(last?.year ?? 0, to));
  }
  const ratePath = $derived(
    data.nation
      .map((t, i) => `${i === 0 ? "M" : "L"}${rx(t.year).toFixed(1)},${ry(rate(t)).toFixed(1)}`)
      .join(""),
  );
</script>

<div class="font-chart grid gap-6 md:grid-cols-[3fr_2fr]">
  <figure class="min-w-0">
    <figcaption class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <span class="text-sm font-semibold">Taxable share of private wages, by state</span>
      <span class="flex items-center gap-2 text-xs text-secondary">
        halved
        <span
          class="h-3 w-14 border border-ink"
          style:background="linear-gradient(to right, {tint(-1)}, {tint(-0.001)})"
          aria-hidden="true"
        ></span>
        held
        <span
          class="h-3 w-14 border border-ink"
          style:background="linear-gradient(to right, {tint(0)}, {tint(1)})"
          aria-hidden="true"
        ></span>
        doubled
      </span>
    </figcaption>
    <div bind:clientWidth={slopeWidth} class="relative">
      {#if slopeWidth > 0 && first !== undefined && last !== undefined}
        <svg
          width={slopeWidth}
          height={SLOPE_H}
          role="listbox"
          aria-label="States: taxable share of private wages in {first.year} and {last.year}"
          aria-activedescendant={picked === undefined ? undefined : `ui-${picked}`}
          tabindex="0"
          class="block touch-none outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
          onpointermove={pointSlope}
          onpointerleave={() => (picked = undefined)}
          onkeydown={keySlope}
          onfocus={() => (picked ??= data.states[0]?.code)}
          onblur={() => (picked = undefined)}
        >
          <g font-size={11} fill={ink.secondary} class="tabular-nums">
            {#each sy.ticks(4) as t (t)}
              <text x={slopeLeft - PAD - 5} y={sy(t) + 4} text-anchor="end">{formatPercent(t)}</text
              >
            {/each}
            <text x={slopeLeft} y={14} text-anchor="middle" font-weight={600} fill={ink.primary}
              >{first.year}</text
            >
            <text x={slopeRight} y={14} text-anchor="middle" font-weight={600} fill={ink.primary}
              >{last.year}</text
            >
          </g>
          <rect
            class="on-white"
            x={slopeLeft - PAD}
            y={top - PAD}
            width={slopeRight - slopeLeft + 2 * PAD}
            height={SLOPE_H - bottom - top + 2 * PAD}
            fill={ink.surface}
          />
          {#each data.states as s (s.code)}
            <line
              id="ui-{s.code}"
              role="option"
              aria-selected={s.code === picked}
              aria-label="{s.name}: {pct(share(s.first))} to {pct(share(s.last))}"
              x1={slopeLeft}
              x2={slopeRight}
              y1={sy(share(s.first))}
              y2={sy(share(s.last))}
              stroke={tint(Math.log2(kept(s)))}
              stroke-width={1.5}
              stroke-opacity={picked === undefined || picked === s.code ? 1 : 0.25}
            />
          {/each}
          <line
            class="on-white"
            x1={slopeLeft}
            x2={slopeRight}
            y1={sy(share(first))}
            y2={sy(share(last))}
            stroke={ink.primary}
            stroke-width={2.5}
          />
          <g font-size={11} fill={ink.primary}>
            <text x={slopeRight + PAD + 5} y={sy(share(last)) + 4} font-weight={600}
              >US {pct(share(last))}</text
            >
            {#each data.states.filter((s) => named.has(s.code) && (markedState === undefined || Math.abs(sy(share(s.last)) - markedState.y) >= 12)) as s (s.code)}
              <text x={slopeRight + PAD + 5} y={sy(share(s.last)) + 4}
                >{s.name} {pct(share(s.last))}</text
              >
            {/each}
          </g>
          {#if markedState !== undefined}
            {@const { s, y } = markedState}
            <!-- Yellow has too little contrast on white, so it is edged in black. -->
            {#each [{ stroke: ink.primary, w: 4.5 }, { stroke: MARKED, w: 2.5 }] as line (line.w)}
              <line
                x1={slopeLeft}
                x2={slopeRight}
                y1={sy(share(s.first))}
                y2={sy(share(s.last))}
                stroke={line.stroke}
                stroke-width={line.w}
              />
            {/each}
            <text
              x={slopeRight + PAD + 5}
              y={y + 4}
              font-size={11}
              font-weight={600}
              fill={ink.primary}
              stroke={ink.surface}
              stroke-width={3}
              paint-order="stroke">{s.name} {pct(share(s.last))}</text
            >
          {/if}
          {#if pickedState !== undefined}
            {@const s = pickedState}
            <line
              class="on-white"
              x1={slopeLeft}
              x2={slopeRight}
              y1={sy(share(s.first))}
              y2={sy(share(s.last))}
              stroke={ink.primary}
              stroke-width={2}
            />
            {#each [{ cx: slopeLeft, v: share(s.first) }, { cx: slopeRight, v: share(s.last) }] as { cx, v } (cx)}
              <circle
                class="on-white"
                {cx}
                cy={sy(v)}
                r={4}
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width={2}
              />
            {/each}
          {/if}
        </svg>
        {#if pickedState !== undefined}
          {@const s = pickedState}
          <Tip
            title={s.name}
            left={Math.max(0, (slopeLeft + slopeRight) / 2 - 144)}
            top={sy((share(s.first) + share(s.last)) / 2) < SLOPE_H / 2 ? SLOPE_H - 128 : top + 4}
            width="w-72"
          >
            <div class="mt-1 grid grid-cols-[1fr_auto_auto] gap-x-3 tabular-nums">
              <span></span>
              <span class="text-right text-secondary">{s.first.year}</span>
              <span class="text-right text-secondary">{s.last.year}</span>
              <span class="text-secondary">Taxable share</span>
              <span class="text-right">{pct(share(s.first))}</span>
              <span class="text-right font-semibold">{pct(share(s.last))}</span>
              <span class="text-secondary">Taxable wages per job</span>
              <span class="text-right">{formatDollars(taxablePerJob(s.first))}</span>
              <span class="text-right font-semibold">{formatDollars(taxablePerJob(s.last))}</span>
              <span class="text-secondary">Paid per $100 of wages</span>
              <span class="text-right">{cents(rate(s.first))}</span>
              <span class="text-right font-semibold">{cents(rate(s.last))}</span>
            </div>
          </Tip>
        {/if}
      {/if}
    </div>
  </figure>

  <figure class="min-w-0">
    <figcaption class="text-sm font-semibold">
      US employers' UI contributions per $100 of private wages
    </figcaption>
    <div bind:clientWidth={rateWidth} class="relative">
      {#if rateWidth > 0 && first !== undefined && last !== undefined}
        <svg
          width={rateWidth}
          height={RATE_H}
          role="slider"
          aria-label="Year: contributions per $100 of private wages"
          aria-valuemin={first.year}
          aria-valuemax={last.year}
          aria-valuenow={year ?? last.year}
          aria-valuetext="{year ?? last.year}: {cents(rate(yearTax ?? last))}"
          tabindex="0"
          class="block touch-none outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
          onpointermove={pointRate}
          onpointerleave={() => (year = undefined)}
          onkeydown={keyRate}
          onfocus={() => (year ??= last.year)}
          onblur={() => (year = undefined)}
        >
          {#each spells as [from, to] (from)}
            <rect
              x={Math.max(rateLeft, rx(from - 0.5))}
              width={Math.min(rateRight, rx(to + 0.5)) - Math.max(rateLeft, rx(from - 0.5))}
              y={top}
              height={RATE_H - 24 - top}
              fill={ink.wash}
            />
          {/each}
          {#if data.fell[0] !== undefined}
            <text
              x={Math.max(rateLeft, rx(data.fell[0] - 0.5)) + 4}
              y={top + 12}
              font-size={11}
              fill={ink.secondary}>private jobs fell</text
            >
          {/if}
          <g font-size={11} fill={ink.secondary} class="tabular-nums">
            {#each ry.ticks(4) as t (t)}
              <text x={rateLeft - 8} y={ry(t) + 4} text-anchor="end">{cents(t)}</text>
            {/each}
            {#each rx.ticks(rateWidth > 420 ? 6 : 3) as t (t)}
              <text x={rx(t)} y={RATE_H - 6} text-anchor="middle">{t}</text>
            {/each}
          </g>
          <path
            d={ratePath}
            fill="none"
            stroke={ink.primary}
            stroke-width={2}
            stroke-linejoin="round"
          />
          <g font-size={11} fill={ink.primary}>
            {#each peaked as p (p.year)}
              <circle cx={rx(p.year)} cy={ry(rate(p))} r={4} fill={ink.primary} />
              <text x={rx(p.year)} y={ry(rate(p)) - 10} text-anchor="middle"
                >{cents(rate(p))} in {p.year}</text
              >
            {/each}
            <circle cx={rx(last.year)} cy={ry(rate(last))} r={4} fill={ink.primary} />
            <text x={rx(last.year)} y={ry(rate(last)) - 10} text-anchor="end"
              >{cents(rate(last))}</text
            >
          </g>
          {#if yearTax !== undefined}
            <line
              x1={rx(yearTax.year)}
              x2={rx(yearTax.year)}
              y1={top}
              y2={RATE_H - 24}
              stroke={ink.primary}
              stroke-opacity={0.35}
            />
            <circle cx={rx(yearTax.year)} cy={ry(rate(yearTax))} r={4} fill={ink.primary} />
          {/if}
        </svg>
        {#if yearTax !== undefined}
          {@const cx = rx(yearTax.year)}
          <Tip
            title={String(yearTax.year)}
            sub={data.fell.includes(yearTax.year) ? "Private jobs fell" : undefined}
            facts={[
              { label: "Paid per $100 of wages", value: cents(rate(yearTax)), strong: true },
              { label: "Share of wages taxable", value: pct(share(yearTax)) },
              {
                label: "Paid per $100 taxable",
                value: cents((100 * yearTax.contributions) / yearTax.taxable),
              },
            ]}
            left={cx > rateWidth / 2 ? cx - 236 : cx + 12}
            top={24}
            width="w-56"
          />
        {/if}
      {/if}
    </div>
  </figure>
</div>
