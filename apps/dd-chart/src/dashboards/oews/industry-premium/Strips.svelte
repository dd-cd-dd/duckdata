<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { formatChange, formatK, textWidth } from "../format";
  import type { Premium } from "./load";

  let { premium, pointed = $bindable("") }: { premium: Premium; pointed: string } = $props();

  let width = $state(0);
  const narrow = $derived(width < 760);
  // Each strip: the occupation's name, then a row of dots (one per sector), then the names of the
  // sectors at its ends, or of the one under the pointer.
  const STRIP = 62;
  const DOTS = 26;
  const pad = $derived({ top: 4, right: 48, bottom: 44, left: narrow ? 16 : 236 });
  const height = $derived(pad.top + premium.jobs.length * STRIP + pad.bottom);
  const name = (code: string): string => premium.sectors.find((s) => s.code === code)?.name ?? code;

  // Every strip shares one axis: a sector's median for the occupation over its national median.
  const x = $derived(
    scaleLog()
      .domain(premium.domains.ratio)
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const ticks = $derived(
    [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2].filter(
      (t) => t >= premium.domains.ratio[0] && t <= premium.domains.ratio[1],
    ),
  );

  // The end labels name the lowest- and highest-paying sector, on a screen with room for the two.
  const ends = $derived(
    premium.jobs.map((job) => {
      const [lo, hi] = [job.sectors[0], job.sectors.at(-1)];
      if (narrow || lo === undefined || hi === undefined) return undefined;
      const [x0, x1] = [x(lo.median / job.national), x(hi.median / job.national)];
      const [low, high] = [name(lo.code), name(hi.code)];
      return x0 + textWidth(low, TEXT.markLabel) + 12 < x1 - textWidth(high, TEXT.markLabel)
        ? { lo: { x: x0, text: low }, hi: { x: x1, text: high } }
        : undefined;
    }),
  );

  function point(e: PointerEvent, j: number) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    const job = premium.jobs[j];
    if (box === undefined || job === undefined) return;
    const px = e.clientX - box.left;
    const near = job.sectors.reduce<{ code: string; d: number }>(
      (best, s) => {
        const d = Math.abs(x(s.median / job.national) - px);
        return d < best.d ? { code: s.code, d } : best;
      },
      { code: "", d: 14 },
    );
    pointed = near.code;
  }
</script>

<div class="font-chart relative" style:height="{height}px" bind:clientWidth={width}>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      {#each ticks as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={pad.top}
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
        class="axis-title">Pay against the national median</text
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
          class="mark-label fill-ink stroke-surface stroke-[3px] [paint-order:stroke]"
          >{job.name} <tspan class="fill-secondary">{formatK(job.national)}</tspan></text
        >
        {#each job.sectors as s (s.code)}
          {#if s.code !== pointed}
            <circle
              cx={x(s.median / job.national)}
              cy={y}
              r="4.5"
              fill={ink.mixed}
              stroke={ink.surface}
              stroke-width="0.75"
              opacity={pointed === "" ? 1 : 0.4}
            />
          {/if}
        {/each}
        {#if here}
          {@const cx = x(here.median / job.national)}
          <circle {cx} cy={y} r="6" fill={ink.primary} />
          <text
            x={cx}
            y={y + DOTS / 2 + 8}
            text-anchor={cx < width / 3 ? "start" : cx > (2 * width) / 3 ? "end" : "middle"}
            class="mark-label fill-ink tabular-nums"
            >{name(here.code)}
            {formatK(here.median)}, {formatChange(here.median / job.national)}</text
          >
        {:else if pointed === "" && end}
          <text x={end.lo.x} y={y + DOTS / 2 + 8} class="mark-label fill-secondary"
            >{end.lo.text}</text
          >
          <text
            x={end.hi.x}
            y={y + DOTS / 2 + 8}
            text-anchor="end"
            class="mark-label fill-secondary">{end.hi.text}</text
          >
        {/if}
        <rect
          x={0}
          y={top + 12}
          {width}
          height={DOTS + 8}
          fill="transparent"
          role="presentation"
          onpointermove={(e) => {
            point(e, j);
          }}
          onpointerleave={() => (pointed = "")}
        />
      {/each}
    </svg>
  {/if}
</div>
