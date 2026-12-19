<script lang="ts">
  import { scaleLog, scaleSqrt } from "d3-scale";
  import { ink, plotly } from "../../../palette";
  import { formatChange, formatDollars, formatJobs, formatK, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import { FRAME, NAMED, SIDES, type Occupation, type Sector, type Side } from "./load";

  let {
    sectors,
    side,
    who,
  }: {
    sectors: Readonly<Record<Side, Sector>>;
    side: Side;
    /** The public side as a noun: "government", "federal government". */
    who: string;
  } = $props();

  const sector = $derived(sectors[side]);
  const occupations = $derived(sector.occupations);
  const MORE = plotly.diverging[9];
  const LESS = plotly.diverging[1];

  let width = $state(0);
  const narrow = $derived(width < 720);
  const height = $derived(narrow ? 400 : 460);
  const pad = { top: 10, right: 14, bottom: 40, left: 50 } as const;

  // Both frames hold still across sides. Gaps run −50% to +100% bar a dozen occupations of a few
  // thousand jobs, which sit on the edge (FRAME), so the slope through the middle has room.
  const x = $derived(
    scaleLog()
      .domain([30_000, 450_000])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const y = $derived(
    scaleLog()
      .domain(FRAME)
      .range([height - pad.bottom, pad.top])
      .clamp(true),
  );
  const maxJobs = $derived(
    Math.max(...SIDES.flatMap((o) => sectors[o.value].occupations.map((p) => p.publicJobs))),
  );
  const r = $derived(
    scaleSqrt()
      .domain([0, maxJobs])
      .range([0, narrow ? 15 : 20]),
  );
  const radius = (o: Occupation): number => Math.max(1.6, r(o.publicJobs));

  const xTicks = $derived(
    narrow
      ? [30e3, 50e3, 100e3, 200e3, 400e3]
      : [30e3, 40e3, 50e3, 70e3, 100e3, 150e3, 200e3, 300e3, 400e3],
  );
  const Y_TICKS = [0.5, 0.67, 0.8, 1, 1.25, 1.5, 2] as const;

  // Largest first, so a small dot is never hidden under a big one.
  const dots = $derived(
    occupations
      .map((o) => ({ o, cx: x(o.privateMedian), cy: y(o.ratio), r: radius(o) }))
      .toSorted((a, b) => b.r - a.r),
  );

  // The chosen side's running median in black; the levels of government not chosen in grey behind
  // it, named at their right end. All government is never a grey line: it is mostly local.
  const path = (s: Sector): string =>
    s.trend
      .map((p, i) => `${i === 0 ? "M" : "L"}${x(p.pay).toFixed(1)},${y(p.ratio).toFixed(1)}`)
      .join("");
  const others = $derived(
    SIDES.filter((o) => o.value !== side && o.value !== "government").flatMap((o) => {
      const s = sectors[o.value];
      const end = s.trend.at(-1);
      return end ? [{ side: o.value, d: path(s), x: x(end.pay), y: y(end.ratio) }] : [];
    }),
  );

  // Direct labels for the NAMED occupations on this side, in NAMED's order; one that would overlap
  // a label already placed, or run off the plot, is left to the tooltip.
  const labels = $derived.by(() => {
    const byCode = new Map(occupations.map((o) => [o.code, o]));
    // The crossover's and the grey lines' labels are placed first.
    const placed: { x0: number; x1: number; y0: number; y1: number }[] = [
      ...others.map((o) => ({
        x0: o.x,
        x1: o.x + 4 + textWidth(o.side, 11),
        y0: o.y - 7,
        y1: o.y + 7,
      })),
      ...(sector.crossover === undefined
        ? []
        : [
            {
              x0: x(sector.crossover) - 5,
              x1:
                x(sector.crossover) + 6 + textWidth(`crosses at ${formatK(sector.crossover)}`, 11),
              y0: y(1) - 20,
              y1: y(1) + 5,
            },
          ]),
    ];
    const out: { o: Occupation; text: string; x: number; y: number; anchor: "start" | "end" }[] =
      [];
    for (const [code, text] of NAMED) {
      const o = byCode.get(code);
      if (o === undefined || out.length >= (narrow ? 5 : 9)) continue;
      const [cx, cy, rr] = [x(o.privateMedian), y(o.ratio), radius(o)];
      const w = textWidth(`${text} ${formatChange(o.ratio)}`, 11);
      const right = cx + rr + 3 + w <= width - pad.right;
      const lx = right ? cx + rr + 3 : cx - rr - 3;
      const box = { x0: right ? lx : lx - w, x1: right ? lx + w : lx, y0: cy - 7, y1: cy + 7 };
      if (
        box.x0 < pad.left ||
        placed.some((b) => b.x0 < box.x1 && box.x0 < b.x1 && b.y0 < box.y1 && box.y0 < b.y1)
      )
        continue;
      placed.push(box);
      out.push({ o, text, x: lx, y: cy, anchor: right ? "start" : "end" });
    }
    return out;
  });

  // The occupation under the pointer (nearest dot edge within 24px) or the keyboard.
  // Held by code, so the same occupation stays pointed at when the side changes, if it is there.
  let pointed = $state("");
  const at = $derived(occupations.find((o) => o.code === pointed));
  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    let best: { o: Occupation; d: number } | undefined;
    for (const d of dots) {
      const gap = Math.max(0, Math.hypot(d.cx - px, d.cy - py) - d.r);
      if (gap <= 24 && (best === undefined || gap < best.d)) best = { o: d.o, d: gap };
    }
    pointed = best?.o.code ?? "";
  }
  function key(e: KeyboardEvent) {
    const list = occupations;
    const i = at === undefined ? -1 : list.indexOf(at);
    if (e.key === "ArrowRight" || e.key === "ArrowUp")
      pointed = list[Math.min(list.length - 1, i + 1)]?.code ?? "";
    else if (e.key === "ArrowLeft" || e.key === "ArrowDown")
      pointed = list[Math.max(0, i < 0 ? 0 : i - 1)]?.code ?? "";
    else if (e.key === "Home") pointed = list[0]?.code ?? "";
    else if (e.key === "End") pointed = list.at(-1)?.code ?? "";
    else if (e.key === "Escape") pointed = "";
    else return;
    e.preventDefault();
  }

  const tip = $derived(
    at === undefined
      ? undefined
      : { o: at, cx: x(at.privateMedian), cy: y(at.ratio), r: radius(at) },
  );
</script>

<div
  class="font-chart relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-[#191919]"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Occupations by private median pay and {who}'s pay against it"
  aria-valuemin={0}
  aria-valuemax={occupations.length - 1}
  aria-valuenow={at === undefined ? 0 : occupations.indexOf(at)}
  aria-valuetext={at === undefined
    ? "Left and right step through occupations by private pay"
    : `${at.name}: ${who} median ${formatDollars(at.publicMedian)}, private ${formatDollars(at.privateMedian)}, ${formatChange(at.ratio)}`}
  onkeydown={key}
  onblur={() => (pointed = "")}
>
  {#if width > 0}
    <svg
      {width}
      {height}
      class="block select-none"
      aria-hidden="true"
      onpointermove={point}
      onpointerleave={() => (pointed = "")}
    >
      {#each Y_TICKS as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 1 ? ink.secondary : ink.hairline}
        />
        <text
          x={pad.left - 6}
          y={y(t)}
          dy="0.32em"
          text-anchor="end"
          class={["text-[11px] tabular-nums", t === 1 ? "fill-[#191919]" : "fill-[#666]"]}
          >{t === 1 ? "same" : formatChange(t)}</text
        >
      {/each}
      {#each xTicks as t (t)}
        <line x1={x(t)} x2={x(t)} y1={pad.top} y2={height - pad.bottom} stroke={ink.hairline} />
        <text
          x={x(t)}
          y={height - pad.bottom + 15}
          text-anchor="middle"
          class="fill-[#666] text-[11px] tabular-nums">{formatK(t)}</text
        >
      {/each}
      <text x={width - pad.right} y={height - 4} text-anchor="end" class="fill-[#666] text-[11px]"
        >Private employers' median annual pay for the occupation (log scale) →</text
      >
      <text x={pad.left + 6} y={pad.top + 11} class="fill-[#191919] text-[11px] font-medium"
        >↑ {who} pays more</text
      >
      <text
        x={pad.left + 6}
        y={height - pad.bottom - 6}
        class="fill-[#191919] text-[11px] font-medium">↓ private employers pay more</text
      >

      {#each dots as d (d.o.code)}
        <circle
          cx={d.cx}
          cy={d.cy}
          r={d.r}
          fill={d.o.ratio >= 1 ? MORE : LESS}
          fill-opacity={at === undefined || at === d.o ? 0.55 : 0.3}
          stroke={ink.surface}
          stroke-width="1"
        />
      {/each}

      {#each others as o (o.side)}
        <path d={o.d} fill="none" stroke={ink.mixed} stroke-width="1.5" stroke-linejoin="round" />
        <text
          x={o.x + 4}
          y={o.y}
          dy="0.32em"
          class="fill-[#666] stroke-white stroke-[3px] text-[11px] [paint-order:stroke]"
          >{o.side}</text
        >
      {/each}
      <path
        d={path(sector)}
        fill="none"
        stroke={ink.surface}
        stroke-width="5"
        stroke-linejoin="round"
      />
      <path
        d={path(sector)}
        fill="none"
        stroke={ink.primary}
        stroke-width="2"
        stroke-linejoin="round"
        stroke-linecap="round"
      />
      {#if sector.crossover !== undefined}
        {@const cx = x(sector.crossover)}
        <circle {cx} cy={y(1)} r="4.5" fill={ink.primary} stroke={ink.surface} stroke-width="2" />
        <text
          x={cx + 6}
          y={y(1) - 9}
          class="fill-[#191919] stroke-white stroke-[3px] text-[11px] font-medium [paint-order:stroke]"
          >crosses at {formatK(sector.crossover)}</text
        >
      {/if}

      {#each labels as l (l.o.code)}
        <text
          x={l.x}
          y={l.y}
          dy="0.32em"
          text-anchor={l.anchor}
          class="fill-[#4d4d4d] stroke-white stroke-[3px] text-[11px] [paint-order:stroke]"
          >{l.text}
          <tspan class="fill-[#191919] font-medium">{formatChange(l.o.ratio)}</tspan></text
        >
      {/each}

      {#if tip}
        <circle
          cx={tip.cx}
          cy={tip.cy}
          r={tip.r + 1.5}
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
        />
      {/if}
    </svg>
    {#if tip}
      {@const left = tip.cx > width / 2}
      {@const below = tip.cy < height / 2}
      <Tip
        left={left ? undefined : tip.cx + tip.r + 10}
        right={left ? width - tip.cx + tip.r + 10 : undefined}
        top={below ? tip.cy : undefined}
        bottom={below ? undefined : height - tip.cy}
      >
        <p class="font-semibold">{tip.o.name}</p>
        <p class="mt-1">
          <span class="font-semibold tabular-nums">{formatChange(tip.o.ratio)}</span>
          <span class="text-[#666]">{who} against private, median pay</span>
        </p>
        <table class="mt-1 w-full tabular-nums">
          <thead class="text-[#666]">
            <tr
              ><th></th><th class="text-right font-normal">Median</th><th
                class="text-right font-normal">Jobs</th
              ></tr
            >
          </thead>
          <tbody>
            <tr>
              <td>{SIDES.find((o) => o.value === side)?.label ?? who}</td>
              <td class="text-right">{formatDollars(tip.o.publicMedian)}</td>
              <td class="text-right">{formatJobs(tip.o.publicJobs)}</td>
            </tr>
            <tr>
              <td>Private</td>
              <td class="text-right">{formatDollars(tip.o.privateMedian)}</td>
              <td class="text-right">{formatJobs(tip.o.privateJobs)}</td>
            </tr>
          </tbody>
        </table>
      </Tip>
    {/if}
  {/if}
</div>
