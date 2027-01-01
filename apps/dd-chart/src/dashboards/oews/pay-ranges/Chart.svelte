<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { GROUPS, familyOf, type Occupation } from "../data";
  import { formatDollars, formatJobs, formatK, formatTimes } from "../format";
  import Tip from "../Tip.svelte";
  import { shorten } from "./model";

  let {
    rows,
    all,
  }: {
    /** The selection's occupations; `all` is placed among them by its median. */
    rows: readonly Occupation[];
    all: Occupation;
  } = $props();

  const ROW = 20;
  const AXIS = 40;
  /** Highest median first. */
  const listed = $derived([...rows, all].toSorted((a, b) => b.median - a.median));

  let plot = $state<HTMLElement>();
  let width = $state(0);
  const x = $derived(
    scaleLog()
      .domain([
        Math.min(...listed.map((o) => o.p10)) / 1.08,
        Math.max(...listed.map((o) => o.p90)) * 1.08,
      ])
      .range([4, Math.max(5, width - 4)]),
  );
  // Doublings either side of $100K, or every other one where they would crowd.
  const ticks = $derived.by(() => {
    const [lo = 0, hi = 0] = x.domain();
    return [-2, -1, 0, 1, 2, 3]
      .map((n) => 1e5 * (width < 240 ? 4 : 2) ** n)
      .filter((t) => t >= lo && t <= hi);
  });

  // The row under the pointer or the keyboard, until a new selection no longer lists it: its
  // 10th-90th range is washed down the whole chart, and the rows that do not overlap it fade.
  let pointed = $state.raw<Occupation>();
  const at = $derived(listed.findIndex((o) => o === pointed));
  const active = $derived(listed[at]);
  const overlaps = (a: Occupation, b: Occupation) => a.p10 <= b.p90 && b.p10 <= a.p90;

  /** p90 ÷ p10 as a multiple: "2.3×". */
  const spread = (o: Occupation) => formatTimes(o.p90 / o.p10);
  const describe = (o: Occupation) =>
    `${o.name}: 10th percentile ${formatK(o.p10)}, median ${formatK(o.median)}, 90th percentile ${formatK(o.p90)}, ${spread(o)}`;
  const step = (e: { readonly currentTarget: HTMLInputElement }) => {
    pointed = listed[listed.length - 1 - e.currentTarget.valueAsNumber];
  };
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
    class="relative grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)_3rem] rounded outline-offset-4 outline-ink has-[input:focus-visible]:outline-2 sm:grid-cols-[minmax(0,15rem)_minmax(0,1fr)_3.25rem]"
    role="list"
    aria-label="Occupations by median pay"
    onpointerleave={(e) => {
      if (e.pointerType === "mouse") pointed = undefined;
    }}
  >
    <!-- The keyboard's way in: one tab stop, the arrow keys step down and up the rows. -->
    <input
      class="sr-only"
      type="range"
      min="0"
      max={listed.length - 1}
      step="1"
      value={listed.length - 1 - Math.max(0, at)}
      aria-label="Occupations from the highest median down: arrow keys step through them"
      aria-valuetext={active ? describe(active) : "no occupation"}
      onfocus={step}
      oninput={step}
      onkeydown={(e) => {
        if (e.key === "Escape") pointed = undefined;
        else if (!active && e.key.startsWith("Arrow")) {
          // Nothing is picked after Escape: the first arrow picks the top row, not the second.
          e.preventDefault();
          step(e);
        }
      }}
      onblur={() => {
        pointed = undefined;
      }}
    />
    <div style:height="{AXIS}px"></div>
    <div bind:this={plot} bind:clientWidth={width}>
      <svg {width} height={AXIS} class="block overflow-visible" aria-hidden="true">
        <text x="0" y="12" class="axis-title">Annual pay (log scale)</text>
        {#each ticks as t (t)}
          <text x={x(t)} y={AXIS - 7} text-anchor="middle" class="tick">{formatK(t)}</text>
        {/each}
      </svg>
    </div>
    <p class="axis-title text-right leading-4" style:height="{AXIS}px">90th ÷<br />10th</p>
    {#each listed as o (o.code)}
      {@const total = o === all}
      {@const dim = active !== undefined && !overlaps(o, active)}
      <div
        class="contents"
        role="listitem"
        onpointerenter={() => {
          pointed = o;
        }}
      >
        <div
          class={[
            "tick truncate pr-2 leading-5",
            total && "font-semibold text-ink",
            active === o && "bg-wash",
            dim && "text-ink/35",
          ]}
        >
          {shorten(o)}
        </div>
        <svg
          {width}
          height={ROW}
          class="block overflow-visible"
          role="img"
          aria-label={describe(o)}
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
          <g fill={total ? ink.mixed : familyOf(o.code).color} opacity={dim ? 0.25 : 1}>
            <rect x={x(o.p10)} y="8" width={x(o.p90) - x(o.p10)} height="4" rx="2" />
            <rect x={x(o.p25)} y="5" width={x(o.p75) - x(o.p25)} height="10" rx="2" />
            <rect
              class="on-fill"
              x={x(o.median) - 1}
              y="3"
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
        >
          {spread(o)}
        </div>
      </div>
    {/each}
    {#if active}
      {@const a = active}
      {@const others = listed.filter((o) => o !== all && o !== a)}
      {@const above = at >= listed.length / 2}
      <!-- Just right of the row's range, above or below it, whichever half has the room. -->
      <Tip
        left={(plot?.offsetLeft ?? 0) + x(a.p90) + 8}
        top={above ? undefined : AXIS + (at + 1) * ROW + 4}
        bottom={above ? (listed.length - at) * ROW + 4 : undefined}
      >
        <p class="font-semibold">{a.name}</p>
        <p class="text-secondary">
          {a === all ? "All nonfarm employees" : GROUPS.get(a.code.slice(0, 2))} · {formatJobs(
            a.jobs,
          )}
          jobs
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
            Its range overlaps {others.filter((o) => overlaps(o, a)).length} of the other
            {others.length}.
          </p>
        {/if}
      </Tip>
    {/if}
  </div>
</div>
