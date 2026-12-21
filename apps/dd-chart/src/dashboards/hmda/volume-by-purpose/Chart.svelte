<script lang="ts">
  import { scaleBand, scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCompact, formatPercent, formatTick } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { PURPOSES, type Column } from "./load";

  // `waiting`: years not read yet are still coming (an ellipsis marks their place).
  let { columns, waiting }: { columns: readonly Column[]; waiting: boolean } = $props();

  let width = $state(0);
  const wide = $derived(width >= 640);
  const height = $derived(wide ? 400 : 340);
  const pad = { top: 36, right: 2, bottom: 24, left: 36 };

  const x = $derived(
    scaleBand<number>()
      .domain(columns.map((c) => c.year))
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)])
      .paddingInner(0.3)
      .paddingOuter(0.15),
  );
  const bar = $derived(x.bandwidth());
  const left = (year: number): number => x(year) ?? 0;
  const y = $derived(
    scaleLinear()
      .domain([0, Math.max(1, ...columns.map((c) => c.originations?.total ?? 0))])
      .nice()
      .range([height - pad.bottom, pad.top]),
  );

  /** Each read year's segments, bottom up, with a 2 px gap between neighbours. */
  const stacks = $derived(
    columns.map((c) => {
      const o = c.originations;
      if (o === undefined) return { c, segments: [] };
      let below = 0;
      return {
        c,
        segments: PURPOSES.map((purpose, b) => {
          const n = o.bands[b] ?? 0;
          const [lo, hi] = [y(below) - (b === 0 ? 0 : 1), y(below + n) + 1];
          below += n;
          return { purpose, n, lo, hi };
        }),
      };
    }),
  );

  // The year under the pointer or picked by the keyboard.
  let at = $state<number>();
  const pointed = $derived(columns.find((c) => c.year === at));
  function onkeydown(e: KeyboardEvent) {
    const list = columns.map((c) => c.year);
    const i = at === undefined ? list.length : list.indexOf(at);
    const moves: Partial<Record<string, number>> = {
      ArrowLeft: list[Math.max(0, i - 1)],
      ArrowRight: list[Math.min(list.length - 1, i + 1)],
      Home: list[0],
      End: list.at(-1),
    };
    const next = moves[e.key];
    if (next === undefined) return;
    e.preventDefault();
    at = next;
  }

  // What a screen reader hears at a year: its total and each purpose, top band first.
  const valueText = $derived.by(() => {
    const c = pointed ?? columns.at(-1);
    const o = c?.originations;
    if (c === undefined) return "";
    if (o === undefined) return `${String(c.year)}: not read yet`;
    const parts = PURPOSES.map((p, b) => `${p.label} ${formatCompact(o.bands[b] ?? 0)}`);
    return `${String(c.year)}: ${formatCompact(o.total)} originated; ${parts.toReversed().join(", ")}`;
  });
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Year: originated loans stacked by purpose; the left and right arrows step a year"
      aria-valuemin={columns[0]?.year ?? 0}
      aria-valuemax={columns.at(-1)?.year ?? 0}
      aria-valuenow={at ?? columns.at(-1)?.year ?? 0}
      aria-valuetext={valueText}
      class={FOCUS}
      {onkeydown}
      onpointerleave={() => (at = undefined)}
      onblur={() => (at = undefined)}
    >
      <text x="0" y="12" class="axis-title">Loans made</text>
      {#each y.ticks(4) as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatTick(t)}</text
        >
      {/each}
      {#each stacks as { c, segments } (c.year)}
        {@const x0 = left(c.year)}
        <g opacity={at === undefined || at === c.year ? 1 : 0.45}>
          {#each segments as s (s.purpose.key)}
            {#if s.lo - s.hi > 0}
              <rect x={x0} y={s.hi} width={bar} height={s.lo - s.hi} fill={s.purpose.fill} />
            {/if}
          {/each}
          {#if c.originations === undefined && waiting}
            <text x={x0 + bar / 2} y={y(0) - 8} text-anchor="middle" class="tick">…</text>
          {/if}
        </g>
        <text
          x={x0 + bar / 2}
          y={height - 8}
          text-anchor="middle"
          class={["tick", at === c.year && "fill-ink"]}>{c.year}</text
        >
        <rect
          role="presentation"
          x={x(c.year) ?? 0}
          y={pad.top}
          width={x.bandwidth()}
          height={height - pad.top}
          fill="transparent"
          onpointerenter={() => (at = c.year)}
        />
      {/each}
    </svg>
    {#if pointed}
      {@const o = pointed.originations}
      <Tip
        {...beside(left(pointed.year) + bar / 2, width, bar / 2 + 8)}
        top={8}
        title={String(pointed.year)}
        sub={o
          ? `${formatCompact(pointed.records)} records filed`
          : `${formatCompact(pointed.records)} records filed; reading its originations…`}
      >
        {#if o}
          <table>
            <tbody>
              {#each PURPOSES.toReversed() as purpose (purpose.key)}
                {@const n = o.bands[PURPOSES.indexOf(purpose)] ?? 0}
                <tr>
                  <td class="pr-3">
                    <span
                      class="on-figure mr-1.5 inline-block size-2.5 rounded-[2px] align-[-1px]"
                      style:background-color={purpose.fill}
                    ></span>{purpose.label}
                  </td>
                  <td class="pr-2 text-right">{formatCompact(n)}</td>
                  <td class="text-right text-secondary">{formatPercent(n / o.total)}</td>
                </tr>
              {/each}
              <tr class="font-semibold">
                <td class="pt-1">Originated</td>
                <td class="pt-1 pr-2 text-right">{formatCompact(o.total)}</td>
              </tr>
            </tbody>
          </table>
        {/if}
      </Tip>
    {/if}
  {/if}
</div>
