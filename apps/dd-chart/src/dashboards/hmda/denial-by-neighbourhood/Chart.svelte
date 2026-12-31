<script lang="ts">
  // One line per tract income level across ten bins of the tract's minority share, y the denial
  // rate. Hovering (or focusing the chart and using the arrow keys) reads every line at one bin.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { denialRate, formatDenialRate } from "../data";
  import { formatCompact } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing } from "../ui";
  import { LEVELS, type Bin, type Who } from "./load";

  let { bins, who }: { bins: readonly Bin[]; who: Who } = $props();

  let width = $state(0);
  const narrow = $derived(width < 640);
  const pad = $derived({ left: narrow ? 84 : 100, right: 40, top: 30, bottom: 50 });
  const height = $derived(narrow ? 320 : 360);
  const inner = $derived(Math.max(0, width - pad.left - pad.right));
  const tall = $derived(height - pad.top - pad.bottom);
  const x = $derived(scaleLinear().domain([0, 100]).range([0, inner]));
  // One scale for both choices of applicants, so that switching shows how far the lines move.
  const top = $derived(
    Math.max(
      ...bins.flatMap((b) =>
        b.cells.flatMap((c) => [denialRate(c.all) ?? 0, denialRate(c.white) ?? 0]),
      ),
    ),
  );
  const y = $derived(scaleLinear().domain([0, top]).nice().range([tall, 0]));
  const yTicks = $derived(y.ticks(4));
  const mid = (bin: number): number => x(bin * 10 + 5);

  const lines = $derived(
    LEVELS.map((level, i) => ({
      ...level,
      points: bins.flatMap(({ cells }, bin) => {
        const cell = cells[i];
        const rate = cell && denialRate(cell[who]);
        return rate === undefined ? [] : [{ bin, x: mid(bin), y: y(rate) }];
      }),
    })),
  );

  /** The bin under the pointer or the keys. */
  let active = $state<number>();
  const at = $derived(active === undefined ? undefined : bins[active]);

  function key(ev: KeyboardEvent) {
    const now = active ?? -1;
    const next: Partial<Record<string, number>> = {
      ArrowLeft: Math.max(0, now - 1),
      ArrowRight: Math.min(bins.length - 1, now + 1),
      Home: 0,
      End: bins.length - 1,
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
      aria-valuemax={bins.length - 1}
      aria-valuenow={active ?? 0}
      aria-valuetext={at === undefined
        ? "No bin chosen"
        : `Tracts ${at.label} minority: ${at.cells.map((c) => `${c.label} ${formatDenialRate(c[who])}`).join(", ")}`}
      class={FOCUS}
      {...pointing(
        () => (active = undefined),
        (ev) => {
          const r = ev.currentTarget.getBoundingClientRect();
          const share = x.invert(ev.clientX - r.left - pad.left);
          active =
            share < 0 || share > 100
              ? undefined
              : Math.min(bins.length - 1, Math.floor(share / 10));
        },
      )}
      onkeydown={key}
    >
      <g transform="translate({pad.left},{pad.top})">
        <text x={inner + pad.right} y={12 - pad.top} text-anchor="end" class="axis-title"
          >Share denied</text
        >
        {#each yTicks as t (t)}
          <text x={inner + 6} y={y(t)} dy="0.32em" class="tick">{Math.round(t * 100)}%</text>
        {/each}
        {#each [0, 20, 40, 60, 80, 100] as t (t)}
          <text x={x(t)} y={tall + 18} text-anchor="middle" class="tick">{t}%</text>
        {/each}
        <text x={inner / 2} y={tall + 44} text-anchor="middle" class="axis-title"
          >Minority share of the tract's residents</text
        >
        {#each yTicks as t (t)}
          <line x1={0} x2={inner} y1={y(t)} y2={y(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
        {/each}
        {#if active !== undefined}
          <rect x={x(active * 10)} width={x(10)} y={0} height={tall} fill={ink.wash} />
          <line x1={mid(active)} x2={mid(active)} y1={0} y2={tall} stroke={ink.axis} />
        {/if}
        {#each lines as line (line.label)}
          <polyline
            points={line.points.map((p) => `${String(p.x)},${String(p.y)}`).join(" ")}
            fill="none"
            stroke={line.stroke}
            stroke-width="2"
            stroke-linejoin="round"
            stroke-linecap="round"
          />
          {#each line.points as p (p.bin)}
            <circle cx={p.x} cy={p.y} r={active === p.bin ? 5 : 4} fill={line.stroke} />
          {/each}
          {@const first = line.points[0]}
          {#if first !== undefined}
            <text
              x={first.x - 10}
              y={first.y}
              dy="0.32em"
              text-anchor="end"
              class="mark-label"
              fill={ink.primary}>{line.label}</text
            >
          {/if}
        {/each}
      </g>
    </svg>
  {/if}
  <!-- The readout sits on the x axis, in the empty band under every line. -->
  {#if at !== undefined && active !== undefined}
    <Tip
      {...beside(pad.left + mid(active), width, 14)}
      bottom={pad.bottom + 8}
      title="Tracts {at.label} minority"
      sub="Denied, of applications decided"
      facts={at.cells.map((cell) => ({
        label: `${cell.label} (${cell.band})`,
        colour: cell.stroke,
        value: formatDenialRate(cell[who]),
        aside: `of ${formatCompact(cell[who].decided)}`,
      }))}
    />
  {/if}
</div>
