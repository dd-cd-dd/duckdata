<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { familyOf, type Occupation } from "../data";
  import { formatDollars, formatJobs, formatK } from "../format";
  import Tip from "../Tip.svelte";
  import { shorten, spread } from "./model";

  let {
    rows,
    all,
    groups,
  }: {
    /** The selection's occupations; `all` is placed among them by its median. */
    rows: readonly Occupation[];
    all: Occupation;
    groups: ReadonlyMap<string, string>;
  } = $props();

  const ROW = 20;
  const AXIS = 40;
  /** Highest median first. */
  const listed = $derived([...rows, all].toSorted((a, b) => b.median - a.median));

  let width = $state(0);
  const x = $derived.by(() => {
    const lo = Math.min(...listed.map((o) => o.p10));
    const hi = Math.max(...listed.map((o) => o.p90));
    return scaleLog()
      .domain([lo / 1.08, hi * 1.08])
      .range([4, Math.max(5, width - 4)]);
  });
  // Doublings either side of $100K, or every other one where they would crowd.
  const ticks = $derived.by(() => {
    const [lo = 0, hi = 0] = x.domain();
    const inside = (by: number) =>
      [-2, -1, 0, 1, 2, 3].map((n) => 1e5 * by ** n).filter((t) => t >= lo && t <= hi);
    const doublings = inside(2);
    return doublings.length * 60 > width ? inside(4) : doublings;
  });

  // The row under the pointer or the keyboard: its 10th-90th range is washed down the whole chart,
  // and the rows whose range does not reach into it fade.
  let active = $state.raw<Occupation>();
  let at = $state.raw<{ readonly x: number; readonly y: number }>();
  let box = $state<HTMLElement>();
  const overlaps = (a: Occupation, b: Occupation) => a.p10 <= b.p90 && b.p10 <= a.p90;
  const others = $derived(listed.filter((o) => o !== all && o !== active));
  const overlapping = $derived(
    others.filter((o) => active !== undefined && overlaps(o, active)).length,
  );
  // A new selection drops a row that is no longer listed.
  $effect(() => {
    if (active !== undefined && !listed.includes(active)) active = undefined;
  });

  /** Point at a row: from the pointer's position, or (keyboard) just right of its 90th percentile. */
  function show(o: Occupation | undefined, e?: PointerEvent) {
    active = o;
    if (o === undefined || box === undefined) return;
    const r = box.getBoundingClientRect();
    at = e
      ? { x: e.clientX - r.left, y: e.clientY - r.top }
      : {
          x: (box.querySelector("svg")?.getBoundingClientRect().left ?? r.left) - r.left + x(o.p90),
          y: AXIS + (listed.indexOf(o) + 1) * ROW,
        };
  }
  const TIP_WIDTH = 256;
</script>

<div class="font-chart space-y-2">
  <p class="inline-flex items-center gap-2 text-[13px]">
    <svg width="44" height="14" aria-hidden="true">
      <rect x="1" y="5" width="42" height="4" rx="2" fill={ink.mixed} />
      <rect x="11" y="2" width="22" height="10" rx="2" fill={ink.mixed} />
      <rect class="on-fill" x="19" y="0" width="2" height="14" fill={ink.primary} />
    </svg>
    10th to 90th percentile, 25th to 75th, median
  </p>
  <div
    bind:this={box}
    class="relative grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)_3rem] rounded outline-offset-4 outline-ink has-[input:focus-visible]:outline-2 sm:grid-cols-[minmax(0,15rem)_minmax(0,1fr)_3.25rem]"
    role="list"
    aria-label="Occupations by median pay"
    onpointerleave={() => {
      show(undefined);
    }}
  >
    <!-- The keyboard's way in: one tab stop, the arrow keys step down and up the rows. -->
    <input
      class="sr-only"
      type="range"
      min="0"
      max={listed.length - 1}
      step="1"
      value={listed.length - 1 - (active === undefined ? 0 : listed.indexOf(active))}
      aria-label="Occupations from the highest median down: arrow keys step through them"
      aria-valuetext={active === undefined
        ? undefined
        : `${active.name}: 10th percentile ${formatK(active.p10)}, median ${formatK(active.median)}, 90th percentile ${formatK(active.p90)}, ${spread(active)}`}
      onfocus={(e) => {
        show(listed[listed.length - 1 - e.currentTarget.valueAsNumber]);
      }}
      oninput={(e) => {
        show(listed[listed.length - 1 - e.currentTarget.valueAsNumber]);
      }}
      onblur={() => {
        show(undefined);
      }}
    />
    <div style:height="{AXIS}px"></div>
    <div bind:clientWidth={width}>
      <svg {width} height={AXIS} class="block overflow-visible" aria-hidden="true">
        <text x="0" y="12" class="axis-title">Annual pay</text>
        {#each ticks as t (t)}
          <text x={x(t)} y={AXIS - 7} text-anchor="middle" class="tick">{formatK(t)}</text>
        {/each}
      </svg>
    </div>
    <p class="axis-title text-right leading-4" style:height="{AXIS}px">90th ÷<br />10th</p>
    {#each listed as o (o.code)}
      {@const total = o === all}
      {@const color = familyOf(o.code).color}
      {@const dim = active !== undefined && active !== o && !overlaps(o, active)}
      {@const y = ROW / 2}
      <div
        class="contents"
        role="listitem"
        onpointermove={(e) => {
          show(o, e);
        }}
      >
        <div
          class={[
            "tick truncate pr-2 leading-5",
            total && "font-semibold text-ink",
            active === o && "bg-wash",
            dim && "text-ink/35",
          ]}
          style:height="{ROW}px"
          title={o.name}
        >
          {shorten(o)}
        </div>
        <svg
          {width}
          height={ROW}
          class="block overflow-visible"
          role="img"
          aria-label="{o.name}: 10th percentile {formatK(o.p10)}, median {formatK(
            o.median,
          )}, 90th percentile {formatK(o.p90)}"
        >
          {#each ticks as t (t)}
            <line x1={x(t)} x2={x(t)} y1="0" y2={ROW} stroke={ink.hairline} />
          {/each}
          {#if active !== undefined}
            <rect
              x={x(active.p10)}
              width={x(active.p90) - x(active.p10)}
              y="0"
              height={ROW}
              fill={ink.track}
            />
          {/if}
          <g opacity={dim ? 0.25 : 1}>
            <rect
              x={x(o.p10)}
              y={y - 2}
              width={x(o.p90) - x(o.p10)}
              height="4"
              rx="2"
              fill={total ? ink.mixed : color}
            />
            <rect
              x={x(o.p25)}
              y={y - 5}
              width={x(o.p75) - x(o.p25)}
              height="10"
              rx="2"
              fill={total ? ink.mixed : color}
            />
            <rect
              class="on-fill"
              x={x(o.median) - 1}
              y={y - 7}
              width="2"
              height="14"
              fill={ink.primary}
            />
          </g>
        </svg>
        <div
          class={[
            "tick text-right leading-5",
            total && "font-semibold text-ink",
            dim && "text-ink/35",
          ]}
          style:height="{ROW}px"
        >
          {spread(o)}
        </div>
      </div>
    {/each}
    {#if active !== undefined && at !== undefined}
      {@const a = active}
      <Tip
        width={TIP_WIDTH}
        left={Math.max(0, Math.min(at.x + 16, (box?.clientWidth ?? 0) - TIP_WIDTH))}
        top={at.y + 16}
      >
        <p class="font-semibold">{a.name}</p>
        <p class="text-secondary">
          {a === all
            ? "Every wage-and-salary job in the US"
            : `${groups.get(a.code.slice(0, 2)) ?? ""} · ${formatJobs(a.jobs)} jobs`}
        </p>
        <dl class="mt-1.5 grid grid-cols-[1fr_auto] gap-x-3 tabular-nums">
          <dt>90th percentile</dt>
          <dd class="text-right">{formatDollars(a.p90)}</dd>
          <dt>75th</dt>
          <dd class="text-right">{formatDollars(a.p75)}</dd>
          <dt class="font-semibold">Median</dt>
          <dd class="text-right font-semibold">{formatDollars(a.median)}</dd>
          <dt>25th</dt>
          <dd class="text-right">{formatDollars(a.p25)}</dd>
          <dt>10th</dt>
          <dd class="text-right">{formatDollars(a.p10)}</dd>
          <dt>Mean</dt>
          <dd class="text-right">{formatDollars(a.mean)}</dd>
        </dl>
        {#if a !== all}
          <p class="mt-1.5 text-secondary">
            Its 10th to 90th range reaches into {overlapping} of the other {others.length} occupations'
            ranges; the rest are faded.
          </p>
        {/if}
      </Tip>
    {/if}
  </div>
</div>
