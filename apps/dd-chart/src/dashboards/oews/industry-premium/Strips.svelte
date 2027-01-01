<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { formatChange, formatK, textWidth } from "../format";
  import { premiumColor, sectorName, type Job, type Premium } from "./load";

  let { premium, pointed = $bindable("") }: { premium: Premium; pointed: string } = $props();

  let width = $state(0);
  const narrow = $derived(width < 760);
  // Each strip: the occupation's name, then a row of dots (one per sector), then the names of the
  // sectors at its ends, or of the one under the pointer.
  const STRIP = 62;
  const DOTS = 26;
  // On a phone the names are in the field, which is then the whole width with a margin inside it.
  const pad = $derived(
    narrow
      ? { top: 12, right: 12, bottom: 44, left: 12, margin: 12 }
      : { top: 4, right: 48, bottom: 44, left: 236, margin: 0 },
  );
  const height = $derived(pad.top + premium.jobs.length * STRIP + pad.bottom);

  // Every strip shares one axis: a sector's median for the occupation over its national median.
  const ratios = $derived(premium.jobs.flatMap((j) => j.sectors.map((s) => s.ratio)));
  const x = $derived(
    scaleLog()
      .domain([Math.min(...ratios) * 0.96, Math.max(...ratios) * 1.04])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const ticks = $derived(
    [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2].filter((t) => x(t) >= pad.left && x(t) <= width - pad.right),
  );

  // The end labels name the lowest- and highest-paying sector, where there is room for the two.
  const ends = $derived(
    premium.jobs.map(({ sectors }) => {
      const [lo, hi] = [sectors[0], sectors.at(-1)];
      if (lo === undefined || hi === undefined) return undefined;
      const [low, high] = [
        { x: x(lo.ratio), text: sectorName(lo.code) },
        { x: x(hi.ratio), text: sectorName(hi.code) },
      ];
      const room = high.x - low.x - 12;
      return textWidth(low.text, TEXT.markLabel) + textWidth(high.text, TEXT.markLabel) < room
        ? { low, high }
        : undefined;
    }),
  );

  /** Points at the sector whose dot is nearest across the strip. */
  function point(e: PointerEvent, job: Job) {
    const away = (s: { ratio: number }): number => Math.abs(x(s.ratio) - e.offsetX);
    pointed = job.sectors.toSorted((a, b) => away(a) - away(b))[0]?.code ?? "";
  }
</script>

<div class="font-chart relative" style:height="{height}px" bind:clientWidth={width}>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      <rect
        class="on-white"
        x={pad.left - pad.margin}
        y={pad.top - pad.margin}
        width={Math.max(0, width - pad.right - pad.left + 2 * pad.margin)}
        height={height - pad.bottom - pad.top + pad.margin}
        fill={ink.surface}
      />
      {#each ticks as t (t)}
        <line
          class="on-white"
          x1={x(t)}
          x2={x(t)}
          y1={pad.top - pad.margin}
          y2={height - pad.bottom}
          stroke={t === 1 ? ink.axis : ink.hairline}
          stroke-width={t === 1 ? 1.5 : 1}
        />
        <text x={x(t)} y={height - pad.bottom + 16} text-anchor="middle" class="tick"
          >{formatChange(t)}</text
        >
      {/each}
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 5}
        text-anchor="middle"
        class="axis-title">Pay against the national median (log scale)</text
      >

      {#each premium.jobs as job, j (job.code)}
        {@const top = pad.top + j * STRIP}
        {@const y = top + 16 + DOTS / 2}
        {@const end = ends[j]}
        {@const here = job.sectors.find((s) => s.code === pointed)}
        <text
          x={narrow ? pad.left : pad.left - 12}
          y={narrow ? top + 10 : y}
          dy={narrow ? "0" : "0.32em"}
          text-anchor={narrow ? "start" : "end"}
          class={[
            "mark-label fill-ink stroke-surface stroke-[3px] [paint-order:stroke]",
            narrow && "on-white",
          ]}>{job.name} <tspan class="fill-secondary">{formatK(job.national)}</tspan></text
        >
        <g class="on-white">
          {#each job.sectors as s (s.code)}
            {#if s.code !== pointed}
              <circle
                cx={x(s.ratio)}
                cy={y}
                r="4.5"
                fill={premiumColor(s.ratio)}
                stroke={ink.surface}
                stroke-width="0.75"
                opacity={pointed === "" ? 1 : 0.4}
              />
            {/if}
          {/each}
          {#if here}
            {@const cx = x(here.ratio)}
            <circle {cx} cy={y} r="6" fill={ink.primary} />
            <text
              x={cx}
              y={y + DOTS / 2 + 8}
              text-anchor={cx < width / 3 ? "start" : cx > (2 * width) / 3 ? "end" : "middle"}
              class="mark-label fill-ink tabular-nums"
              >{sectorName(here.code)}
              {formatK(here.median)}, {formatChange(here.ratio)}</text
            >
          {:else if pointed === "" && end}
            <text x={end.low.x} y={y + DOTS / 2 + 8} class="mark-label fill-secondary"
              >{end.low.text}</text
            >
            <text
              x={end.high.x}
              y={y + DOTS / 2 + 8}
              text-anchor="end"
              class="mark-label fill-secondary">{end.high.text}</text
            >
          {/if}
        </g>
        <rect
          x={0}
          y={top + 12}
          {width}
          height={DOTS + 8}
          fill="transparent"
          role="presentation"
          onpointermove={(e) => {
            point(e, job);
          }}
          onpointerdown={(e) => {
            point(e, job);
          }}
          onpointerleave={(e) => {
            if (e.pointerType === "mouse") pointed = "";
          }}
        />
      {/each}
    </svg>
  {/if}
</div>
