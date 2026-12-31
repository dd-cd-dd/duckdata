<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatCompact, formatPercent, formatTick } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing, type Fact } from "../ui";
  import { density, type Bin, type Limit } from "./load";

  // One ratio's two rows on one x scale: applications per percentage point above, the share of
  // them denied below, and the lines loan programs draw through both.
  let {
    data,
    domain,
    limits,
    label,
  }: {
    data: readonly Bin[];
    /** The stretch of the ratio drawn, in percent; bins outside it still count in shares. */
    domain: readonly [number, number];
    limits: readonly Limit[];
    /** The x axis's title. */
    label: string;
  } = $props();

  const LEFT = 44;
  /** The bin with no upper edge stands past the axis's end, after a gap. */
  const OPEN = { gap: 10, width: 44 };
  const rows = { top: 54, volume: 170, gap: 42, rate: 110, axis: 46 };
  const volumeBase = rows.top + rows.volume;
  const rateTop = volumeBase + rows.gap;
  const rateBase = rateTop + rows.rate;
  const height = rateBase + rows.axis;

  let width = $state(0);
  const open = $derived(data.find((b) => b.hi === Infinity));
  const right = $derived(width - (open ? OPEN.gap + OPEN.width : 10));
  const x = $derived(scaleLinear().domain(domain).range([LEFT, right]));
  const bins = $derived(
    data
      .filter((b) => b === open || (b.lo >= domain[0] && b.hi <= domain[1]))
      .map((b) => ({
        ...b,
        x0: b === open ? right + OPEN.gap : x(b.lo),
        x1: b === open ? width : x(b.hi),
      })),
  );
  const yVolume = $derived(
    scaleLinear()
      .domain([0, Math.max(...bins.map(density))])
      .nice()
      .range([volumeBase, rows.top]),
  );
  const yRate = scaleLinear().range([rateBase, rateTop]);
  /** The denial rate as steps, one flat run per bin; a gap between bins breaks the line. */
  const steps = $derived(
    bins
      .map(
        (b, i) =>
          `${bins[i - 1]?.x1 === b.x0 ? "L" : "M"}${String(b.x0)},${String(yRate(b.denied))}H${String(b.x1)}`,
      )
      .join(""),
  );
  // Each line's label on the lower of two rows, else the upper; none where it would touch on both.
  const labelled = $derived.by(() => {
    const ends = [-Infinity, -Infinity];
    return limits.map((l) => {
      const half = (String(l.at).length * 6.5) / 2 + 2;
      const row = ends.findIndex((end) => x(l.at) - half > end);
      if (row >= 0) ends[row] = x(l.at) + half;
      return { at: l.at, named: row >= 0, y: rows.top - 8 - Math.max(0, row) * 13 };
    });
  });

  /** The bin under the pointer or picked by the keyboard, as an index into bins. */
  let at = $state<number>();
  const pointed = $derived(at === undefined ? undefined : bins[at]);
  const middle = $derived(pointed ? (pointed.x0 + pointed.x1) / 2 : 0);
  // The line a bin ends on: the DTI bar just under it, the CLTV bin that holds it.
  const limit = $derived(limits.find((l) => l.at === pointed?.hi));
  const facts = $derived.by((): Fact[] => {
    if (pointed === undefined) return [];
    const { applications, denied, exact, hi } = pointed;
    const total = data.reduce((sum, b) => sum + b.applications, 0);
    return [
      { label: "Applications", value: formatCompact(applications) },
      ...(hi === Infinity
        ? []
        : [{ label: "Per percentage point", value: formatCompact(density(pointed)) }]),
      { label: "Share of all", value: formatPercent(applications / total, 1) },
      ...(exact > 0 ? [{ label: `At exactly ${String(hi)}`, value: formatCompact(exact) }] : []),
      { label: "Denied", value: formatPercent(denied, 1), strong: true },
    ];
  });

  function onkeydown(e: KeyboardEvent) {
    const i = at ?? -1;
    const moves: Partial<Record<string, number>> = {
      ArrowLeft: Math.max(0, i - 1),
      ArrowRight: Math.min(bins.length - 1, i + 1),
      Home: 0,
      End: bins.length - 1,
    };
    const next = moves[e.key];
    if (next === undefined) return;
    e.preventDefault();
    at = next;
  }
</script>

{#snippet grid(y: number, value: string)}
  <line
    x1={LEFT}
    x2={right}
    y1={y}
    y2={y}
    stroke={y === volumeBase || y === rateBase ? ink.axis : ink.hairline}
  />
  <text x={LEFT - 6} {y} dy="0.32em" text-anchor="end" class="tick">{value}</text>
{/snippet}

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- A slider over the bins: arrow keys step, the tooltip says where. -->
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-valuemin={0}
      aria-valuemax={bins.length - 1}
      aria-valuenow={at ?? 0}
      aria-valuetext={pointed
        ? `${pointed.name}: ${facts.map((f) => `${f.label} ${f.value}`).join(", ")}`
        : "none"}
      aria-label="{label}: applications per percentage point above, share denied below; arrow keys step through the bands"
      class="{FOCUS} touch-pan-y"
      {...pointing(
        () => (at = undefined),
        (e) => {
          const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
          const i = bins.findIndex((b) => px > b.x0 && px <= b.x1);
          at = i < 0 ? undefined : i;
        },
      )}
      {onkeydown}
    >
      {#if pointed}
        <rect
          x={pointed.x0}
          width={pointed.x1 - pointed.x0}
          y={rows.top}
          height={rateBase - rows.top}
          fill={ink.wash}
        />
      {/if}

      <text x={(LEFT + right) / 2} y={height - 6} text-anchor="middle" class="axis-title"
        >{label}</text
      >
      {#each x.ticks(5) as t (t)}
        <text x={x(t)} y={rateBase + 18} text-anchor="middle" class="tick">{t}</text>
      {/each}

      <text x="0" y="12" class="axis-title">Applications per percentage point</text>
      {#each yVolume.ticks(2) as t (t)}
        {@render grid(yVolume(t), formatTick(t))}
      {/each}
      {#each bins as b (b.lo)}
        <rect
          x={b.x0 + 0.5}
          y={yVolume(density(b))}
          width={Math.max(0, b.x1 - b.x0 - 1)}
          height={volumeBase - yVolume(density(b))}
          fill={palette.categorical[0]}
        />
      {/each}

      <text x="0" y={rateTop - 14} class="axis-title">Share denied</text>
      {#each [0, 0.5, 1] as t (t)}
        {@render grid(yRate(t), formatPercent(t))}
      {/each}
      <!-- A black step line, as in the lenders' scatter. -->
      <path
        d={steps}
        fill="none"
        stroke={ink.primary}
        stroke-width="2"
        stroke-linejoin="round"
        stroke-linecap="round"
      />

      <!-- The open bin has no width, so no column: its count stands in for one. -->
      {#if open}
        {@const cx = width - OPEN.width / 2}
        <text
          x={cx}
          y={volumeBase - 6}
          text-anchor="middle"
          class="mark-label tabular-nums"
          fill={ink.primary}>{formatCompact(open.applications)}</text
        >
        {#each [volumeBase, rateBase] as y (y)}
          <line x1={width - OPEN.width} x2={width} y1={y} y2={y} stroke={ink.axis} />
        {/each}
        <text x={cx} y={rateBase + 18} text-anchor="middle" class="tick">&gt;{open.lo}</text>
      {/if}

      <!-- The programs' lines, over both rows. -->
      {#each labelled as l (l.at)}
        <line
          x1={x(l.at)}
          x2={x(l.at)}
          y1={l.y + 4}
          y2={rateBase}
          stroke={ink.primary}
          stroke-opacity="0.35"
        />
        {#if l.named}
          <text x={x(l.at)} y={l.y} text-anchor="middle" class="mark-label" fill={ink.primary}
            >{l.at}</text
          >
        {/if}
      {/each}

      {#if pointed}
        <circle
          cx={middle}
          cy={yRate(pointed.denied)}
          r="4"
          fill={ink.hollow}
          stroke={ink.primary}
          stroke-width="2"
        />
      {/if}
    </svg>
    {#if pointed}
      <Tip
        {...beside(middle, width, 16)}
        top={rows.top}
        title={pointed.name}
        sub={limit ? `The line at ${String(limit.at)}: ${limit.gloss}` : ""}
        {facts}
      />
    {/if}
  {/if}
</div>
