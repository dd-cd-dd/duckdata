<script lang="ts">
  import { scaleLog, scaleSqrt } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { LESS, MORE } from "../data";
  import { formatChange, formatDollars, formatJobs, formatK, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import { SIDES, type Sector, type Side } from "./load";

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
  const Who = $derived(who.charAt(0).toUpperCase() + who.slice(1));

  let width = $state(0);
  const narrow = $derived(width < 720);
  const height = $derived(narrow ? 420 : 480);
  const pad = { top: 26, right: 14, bottom: 44, left: 50 } as const;
  /** Inside the field's edges, so the dots at the scales' ends are whole on it. */
  const INSET = 8;

  // Both frames hold still across sides. The few gaps beyond FRAME sit on its edge as hollow dots,
  // so the slope through the middle has room.
  const FRAME = [0.45, 2.25] as const;
  const every = $derived(Object.values(sectors).flatMap((s) => s.occupations));
  const pays = $derived(every.map((o) => o.privateMedian));
  const x = $derived(
    scaleLog()
      .domain([Math.min(...pays) / 1.05, Math.max(...pays) * 1.05])
      .range([pad.left + INSET, width - pad.right - INSET]),
  );
  const y = $derived(
    scaleLog()
      .domain(FRAME)
      .range([height - pad.bottom - INSET, pad.top + INSET])
      .clamp(true),
  );
  const r = $derived(
    scaleSqrt()
      .domain([0, Math.max(...every.map((o) => o.publicJobs))])
      .range([0, narrow ? 15 : 20]),
  );

  const X_TICKS = [50e3, 100e3, 200e3, 400e3];
  const Y_TICKS = [0.5, 1, 1.5, 2];

  // Largest first, so a small dot is never hidden under a big one.
  const dots = $derived(
    occupations
      .map((o) => {
        const beyond = o.ratio < FRAME[0] || o.ratio > FRAME[1];
        return {
          o,
          beyond,
          cx: x(o.privateMedian),
          cy: y(o.ratio),
          r: Math.max(beyond ? 3 : 1.6, r(o.publicJobs)),
          color: o.ratio === 1 ? ink.mixed : o.ratio > 1 ? MORE : LESS,
        };
      })
      .toSorted((a, b) => b.r - a.r),
  );

  // The chosen side's running median in black; the levels of government not chosen in grey behind
  // it, named at their right end. All government is never a grey line: it is mostly local.
  const path = (s: Sector): string =>
    s.trend
      .map((p, i) => `${i === 0 ? "M" : "L"}${x(p.pay).toFixed(1)},${y(p.ratio).toFixed(1)}`)
      .join("");
  const others = $derived(
    SIDES.filter((o) => o.value !== side && o.value !== "government").flatMap(({ value }) => {
      const [end, own] = [sectors[value].trend.at(-1), sector.trend.at(-1)];
      if (end === undefined || own === undefined) return [];
      const [ex, ey] = [x(end.pay), y(end.ratio)];
      // A name that would land on the black line's end goes below it, or past it on a phone.
      const onOwn = Math.abs(y(own.ratio) - ey) < 12 && x(own.pay) > ex;
      return [
        {
          d: path(sectors[value]),
          text: value,
          x: 4 + (onOwn && narrow ? x(own.pay) : ex),
          y: onOwn && !narrow ? ey + 14 : ey,
          fill: "fill-secondary",
        },
      ];
    }),
  );

  // Big public employers, named on every side so that they can be followed from one to the next, in
  // priority order: a name that would overlap one already placed is left to the tooltip.
  const NAMED = [
    ["33-2011", "Firefighters"],
    ["33-3051", "Police officers"],
    ["25-2021", "Elementary teachers"],
    ["29-1141", "Registered nurses"],
  ] as const;
  const labels = $derived.by(() => {
    const placed: { text: string; x: number; y: number; fill: string }[] = [...others];
    for (const [code, text] of NAMED) {
      const d = dots.find((dot) => dot.o.code === code);
      if (d === undefined) continue;
      const from = d.cx + d.r + 3;
      const to = from + textWidth(text, TEXT.markLabel);
      const clear = placed.every(
        (l) =>
          Math.abs(l.y - d.cy) >= 14 ||
          l.x >= to ||
          l.x + textWidth(l.text, TEXT.markLabel) <= from,
      );
      if (clear && to <= width - pad.right)
        placed.push({ text, x: from, y: d.cy, fill: "fill-ink" });
    }
    return placed;
  });

  // The occupation under the pointer (nearest dot edge within 24px, the smallest where dots
  // overlap) or the keyboard. Held by code, so it stays pointed at when the side changes.
  let pointed = $state("");
  const at = $derived(dots.find((d) => d.o.code === pointed));
  function point(e: PointerEvent & { currentTarget: Element }) {
    const box = e.currentTarget.getBoundingClientRect();
    let nearest = 24;
    pointed = "";
    for (const d of dots) {
      const gap = Math.hypot(d.cx - e.clientX + box.left, d.cy - e.clientY + box.top) - d.r;
      if (gap > nearest) continue;
      nearest = Math.max(0, gap);
      pointed = d.o.code;
    }
  }
  function key(e: KeyboardEvent) {
    const i = occupations.findIndex((o) => o.code === pointed);
    const last = occupations.length - 1;
    const to = new Map([
      ["ArrowRight", i + 1],
      ["ArrowUp", i + 1],
      ["ArrowLeft", i - 1],
      ["ArrowDown", i - 1],
      ["Home", 0],
      ["End", last],
    ]).get(e.key);
    if (e.key === "Escape") pointed = "";
    if (to === undefined) return;
    pointed = occupations[Math.min(last, Math.max(0, to))]?.code ?? "";
    e.preventDefault();
  }
</script>

<div
  class="font-chart relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Occupations by private median pay and {who}'s pay against it"
  aria-valuemin={0}
  aria-valuemax={occupations.length - 1}
  aria-valuenow={at === undefined ? 0 : occupations.indexOf(at.o)}
  aria-valuetext={at === undefined
    ? "Left and right step through occupations by private pay"
    : `${at.o.name}: ${who} median ${formatDollars(at.o.publicMedian)}, private ${formatDollars(at.o.privateMedian)}, ${formatChange(at.o.ratio)}`}
  onkeydown={key}
  onblur={() => (pointed = "")}
>
  {#if width > 0}
    <svg
      {width}
      {height}
      class="block select-none"
      aria-hidden="true"
      onpointerdown={point}
      onpointermove={point}
      onpointercancel={() => (pointed = "")}
      onpointerleave={(e) => {
        if (e.pointerType === "mouse") pointed = "";
      }}
    >
      <!-- The green and blue are about as light as a dark figure, so the plot is on white. -->
      <rect
        class="on-white"
        x={pad.left}
        y={pad.top}
        width={Math.max(0, width - pad.right - pad.left)}
        height={height - pad.bottom - pad.top}
        fill={ink.surface}
      />
      {#each Y_TICKS as t (t)}
        <line
          class="on-white"
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 1 ? ink.secondary : ink.hairline}
        />
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatChange(t)}</text
        >
      {/each}
      {#each X_TICKS as t (t)}
        <line
          class="on-white"
          x1={x(t)}
          x2={x(t)}
          y1={pad.top}
          y2={height - pad.bottom}
          stroke={ink.hairline}
        />
        <text x={x(t)} y={height - pad.bottom + 16} text-anchor="middle" class="tick"
          >{formatK(t)}</text
        >
      {/each}
      <text x="0" y="12" class="axis-title">{Who} pay against private (log scale)</text>
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 5}
        text-anchor="middle"
        class="axis-title">Private median annual pay (log scale)</text
      >
      <g class="on-white">
        {#each dots as d (d.o.code)}
          <circle
            cx={d.cx}
            cy={d.cy}
            r={d.r}
            fill={d.beyond ? ink.surface : d.color}
            stroke={d.beyond ? d.color : ink.surface}
            stroke-width={d.beyond ? 1.5 : 0.75}
            opacity={at === undefined || at === d ? 1 : 0.5}
          />
        {/each}

        {#each others as o (o.text)}
          <path d={o.d} fill="none" stroke={ink.mixed} stroke-width="1.5" stroke-linejoin="round" />
        {/each}
        <path
          d={path(sector)}
          fill="none"
          stroke={ink.primary}
          stroke-width="2"
          stroke-linejoin="round"
          stroke-linecap="round"
        />
        {#each labels as l (l.text)}
          <text
            x={l.x}
            y={l.y}
            dy="0.32em"
            class={["mark-label stroke-surface stroke-[3px] [paint-order:stroke]", l.fill]}
            >{l.text}</text
          >
        {/each}
        {#if at}
          <circle
            cx={at.cx}
            cy={at.cy}
            r={at.r + 1.5}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
          />
        {/if}
      </g>
    </svg>
    {#if at}
      {@const below = at.cy < height / 2}
      <Tip
        left={at.cx - 128}
        top={below ? at.cy + at.r + 8 : undefined}
        bottom={below ? undefined : height - at.cy + at.r + 8}
      >
        <p class="font-semibold">{at.o.name}</p>
        <p class="mt-1">
          <span class="font-semibold tabular-nums">{formatChange(at.o.ratio)}</span>
          <span class="text-secondary">against private</span>
        </p>
        <table class="mt-1 w-full tabular-nums">
          <thead class="text-secondary">
            <tr
              ><th></th><th class="text-right font-normal">Median</th><th
                class="text-right font-normal">Jobs</th
              ></tr
            >
          </thead>
          <tbody>
            <tr>
              <td>{Who}</td>
              <td class="text-right">{formatDollars(at.o.publicMedian)}</td>
              <td class="text-right">{formatJobs(at.o.publicJobs)}</td>
            </tr>
            <tr>
              <td>Private</td>
              <td class="text-right">{formatDollars(at.o.privateMedian)}</td>
              <td class="text-right">{formatJobs(at.o.privateJobs)}</td>
            </tr>
          </tbody>
        </table>
      </Tip>
    {/if}
  {/if}
</div>
