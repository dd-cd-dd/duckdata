<script lang="ts">
  // One line per tract income level across ten bins of the tract's minority share, y the denial
  // rate. Hovering (or focusing the chart and using the arrow keys) reads every line at one bin.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { denialRate, formatDenialRate } from "../data";
  import { formatCompact } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { BINS, LEVELS, binLabel, type Cell, type Who } from "./load";

  let { cells, who }: { cells: readonly Cell[]; who: Who } = $props();

  let width = $state(0);
  const narrow = $derived(width < 640);
  const pad = $derived({ left: narrow ? 84 : 100, right: 40, top: 12, bottom: 44 });
  const height = $derived(narrow ? 300 : 340);
  const inner = $derived(Math.max(0, width - pad.left - pad.right));
  const tall = $derived(height - pad.top - pad.bottom);
  const x = $derived(scaleLinear().domain([0, 100]).range([0, inner]));
  const rate = (c: Cell): number | undefined => denialRate(c[who]);
  const top = $derived(Math.ceil(Math.max(0.3, ...cells.map((c) => rate(c) ?? 0)) * 20) / 20);
  const y = $derived(scaleLinear().domain([0, top]).range([tall, 0]));
  const yTicks = $derived(y.ticks(top > 0.3 ? 4 : 3));
  const mid = (bin: number): number => x(bin * 10 + 5);
  /** The black field's left edge: it takes in the lines' names, which end 15 px before their start. */
  const edge = $derived(Math.min(0, mid(0) - 100));

  const lines = $derived(
    LEVELS.map((level) => {
      const points = cells
        .filter((c) => c.level === level.key)
        .flatMap((c) => {
          const r = rate(c);
          return r === undefined ? [] : [{ bin: c.bin, r }];
        });
      const d = points
        .map((p, i) => `${i === 0 ? "M" : "L"}${mid(p.bin).toFixed(1)},${y(p.r).toFixed(1)}`)
        .join("");
      return { level, points, d };
    }),
  );

  /** The bin under the pointer or the keys. */
  let active = $state<number>();
  const at = $derived(
    active === undefined
      ? undefined
      : LEVELS.map((level) => ({
          level,
          cell: cells.find((c) => c.level === level.key && c.bin === active),
        })),
  );

  function key(ev: KeyboardEvent) {
    const now = active ?? -1;
    const next: Partial<Record<string, number>> = {
      ArrowLeft: Math.max(0, now - 1),
      ArrowRight: Math.min(BINS.length - 1, now + 1),
      Home: 0,
      End: BINS.length - 1,
    };
    if (ev.key === "Escape") active = undefined;
    else if (next[ev.key] !== undefined) active = next[ev.key];
    else return;
    ev.preventDefault();
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Denial rate by the minority share of the property's census tract, one line per tract income level; arrow keys step through the bins"
      aria-valuemin={0}
      aria-valuemax={BINS.length - 1}
      aria-valuenow={active ?? 0}
      aria-valuetext={at === undefined || active === undefined
        ? "No bin chosen"
        : `Tracts ${binLabel(active)} minority: ${at.map(({ level, cell }) => `${level.label} ${cell ? formatDenialRate(cell[who]) : "none"}`).join(", ")}`}
      class={FOCUS}
      onpointermove={(ev) => {
        const r = ev.currentTarget.getBoundingClientRect();
        const share = x.invert(ev.clientX - r.left - pad.left);
        active = share < 0 || share > 100 ? undefined : Math.min(9, Math.floor(share / 10));
      }}
      onpointerleave={() => (active = undefined)}
      onkeydown={key}
      onblur={() => (active = undefined)}
    >
      <g transform="translate({pad.left},{pad.top})">
        {#each yTicks as t (t)}
          <text x={inner + 6} y={y(t)} dy="0.32em" font-size="11" fill={ink.secondary}
            >{Math.round(t * 100)}%</text
          >
        {/each}
        {#each [0, 20, 40, 60, 80, 100] as t (t)}
          <text x={x(t)} y={tall + 16} text-anchor="middle" font-size="11" fill={ink.secondary}
            >{t}%</text
          >
        {/each}
        <text x={inner / 2} y={tall + 36} text-anchor="middle" font-size="12" fill={ink.secondary}
          >Minority share of the tract's residents</text
        >
        <!-- The lines are steps of a ramp, so they sit on a black field, with their names. -->
        <g class="on-black">
          <rect x={edge} y={-6} width={inner - edge} height={tall + 6} fill={ink.surface} />
          {#each yTicks as t (t)}
            <line
              x1={0}
              x2={inner}
              y1={y(t)}
              y2={y(t)}
              stroke={t === 0 ? ink.axis : ink.hairline}
            />
          {/each}
          {#if active !== undefined}
            <rect x={x(active * 10)} width={x(10)} y={0} height={tall} fill={ink.wash} />
            <line x1={mid(active)} x2={mid(active)} y1={0} y2={tall} stroke={ink.axis} />
          {/if}
          {#each lines as line (line.level.key)}
            <path
              d={line.d}
              fill="none"
              stroke={line.level.stroke}
              stroke-width="2"
              stroke-linejoin="round"
              stroke-linecap="round"
            />
            {#each line.points as p (p.bin)}
              <circle
                cx={mid(p.bin)}
                cy={y(p.r)}
                r={active === p.bin ? 5 : 4}
                fill={line.level.stroke}
                stroke={ink.surface}
                stroke-width="2"
              />
            {/each}
            {@const ringed = line.level.key === "low" ? 0 : line.level.key === "upper" ? 9 : -1}
            {@const ring = line.points.find((p) => p.bin === ringed)}
            {#if ring !== undefined}
              <!-- The two ends the takeaway compares: the poorest tracts' start, the richest tracts' end. -->
              <circle
                cx={mid(ring.bin)}
                cy={y(ring.r)}
                r={9}
                fill="none"
                stroke={ink.primary}
                stroke-width="1.5"
              />
            {/if}
            {@const first = line.points[0]}
            {#if first !== undefined}
              <text
                x={mid(first.bin) - 15}
                y={y(first.r)}
                dy="0.32em"
                text-anchor="end"
                font-size="12"
                fill={ink.primary}>{line.level.label}</text
              >
            {/if}
          {/each}
        </g>
      </g>
    </svg>
  {/if}
  <!-- The readout sits on the x axis, in the empty band under every line (no rate is below 15%). -->
  {#if at !== undefined && active !== undefined}
    <Tip
      {...beside(pad.left + mid(active), width, 14)}
      bottom={height - pad.top - tall + 8}
      title="Tracts {binLabel(active)} minority"
      sub="Denial rate, and decided applications"
    >
      <table>
        <tbody>
          {#each at as { level, cell } (level.key)}
            <tr>
              <td class="pr-2">
                <span
                  class="inline-block size-2.5 rounded-[2px] border border-ink align-[-1px]"
                  style:background-color={level.stroke}
                ></span>
              </td>
              <td class="pr-3">{level.label}</td>
              <td class="pr-3 text-right font-semibold"
                >{cell ? formatDenialRate(cell[who]) : "–"}</td
              >
              <td class="text-right text-secondary">{formatCompact(cell?.[who].decided ?? 0)}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </Tip>
  {/if}
</div>
