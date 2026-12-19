<script lang="ts">
  import { scaleLog } from "d3-scale";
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
  const pad = $derived({ top: 4, right: 48, bottom: 24, left: narrow ? 16 : 236 });
  const height = $derived(pad.top + premium.jobs.length * STRIP + pad.bottom);
  const name = (code: string): string => premium.sectors.find((s) => s.code === code)?.name ?? code;

  // Every strip shares one axis: a sector's median for the occupation over its national median.
  const x = $derived(
    scaleLog()
      .domain(premium.domains.ratio)
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const ticks = $derived(
    [0.6, 0.8, 1, 1.25, 1.5, 2].filter(
      (t) => t >= premium.domains.ratio[0] && t <= premium.domains.ratio[1],
    ),
  );

  // The end labels name the lowest- and highest-paying sector; where the two names would collide
  // they shrink to the amounts alone.
  const ends = $derived(
    premium.jobs.map((job) => {
      const [lo, hi] = [job.sectors[0], job.sectors.at(-1)];
      if (lo === undefined || hi === undefined) return undefined;
      const [x0, x1] = [x(lo.median / job.national), x(hi.median / job.national)];
      const named = [
        `${name(lo.code)} ${formatK(lo.median)}`,
        `${name(hi.code)} ${formatK(hi.median)}`,
      ];
      const fits = x0 + textWidth(named[0] ?? "", 11) + 12 < x1 - textWidth(named[1] ?? "", 11);
      return {
        lo: { x: x0, text: fits ? named[0] : formatK(lo.median) },
        hi: { x: x1, text: fits ? named[1] : formatK(hi.median) },
      };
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
        <text
          x={x(t)}
          y={height - pad.bottom + 16}
          text-anchor="middle"
          class="fill-[#666] text-[11px] tabular-nums"
          >{t === 1 ? "national median" : formatChange(t)}</text
        >
      {/each}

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
          class="fill-[#191919] text-[12px]"
          >{job.name} <tspan class="fill-[#666]">{formatK(job.national)}</tspan></text
        >
        {#each job.sectors as s (s.code)}
          {#if s.code !== pointed}
            <circle
              cx={x(s.median / job.national)}
              cy={y}
              r="4.5"
              fill={ink.secondary}
              fill-opacity={pointed === "" ? 0.55 : 0.3}
              stroke={ink.surface}
              stroke-width="1"
            />
          {/if}
        {/each}
        {#if here}
          {@const cx = x(here.median / job.national)}
          <circle {cx} cy={y} r="6" fill={ink.primary} stroke={ink.surface} stroke-width="2" />
          <text
            x={cx}
            y={y + DOTS / 2 + 8}
            text-anchor={cx < width / 3 ? "start" : cx > (2 * width) / 3 ? "end" : "middle"}
            class="fill-[#191919] text-[11px] tabular-nums"
            >{name(here.code)}
            {formatK(here.median)}, {formatChange(here.median / job.national)}</text
          >
        {:else if pointed === "" && end}
          <text x={end.lo.x} y={y + DOTS / 2 + 8} class="fill-[#666] text-[11px] tabular-nums"
            >{end.lo.text}</text
          >
          <text
            x={end.hi.x}
            y={y + DOTS / 2 + 8}
            text-anchor="end"
            class="fill-[#666] text-[11px] tabular-nums">{end.hi.text}</text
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
