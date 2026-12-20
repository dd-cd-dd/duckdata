<script lang="ts">
  import { scaleBand, scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCompact, formatPercent, formatTick } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { PURPOSES, REFINANCE, type Column } from "./load";

  // `waiting`: years not read yet are still coming (an ellipsis marks their place).
  let { columns, waiting }: { columns: readonly Column[]; waiting: boolean } = $props();

  let width = $state(0);
  const wide = $derived(width >= 640);
  const height = $derived(wide ? 400 : 340);
  const pad = $derived({ top: 20, right: wide ? 168 : 8, bottom: 44, left: 36 });

  const x = $derived(
    scaleBand<number>()
      .domain(columns.map((c) => c.year))
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)])
      .paddingInner(0.3)
      .paddingOuter(0.15),
  );
  const bar = $derived(Math.min(x.bandwidth(), 64));
  const left = (year: number): number => (x(year) ?? 0) + (x.bandwidth() - bar) / 2;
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

  // Each band named beside the last year's column once it is read, pushed apart where two are
  // closer than a line.
  const labels = $derived.by(() => {
    const last = stacks.at(-1);
    if (last === undefined || last.segments.length === 0 || !wide) return [];
    const placed = last.segments.map((s) => ({ purpose: s.purpose, y: (s.lo + s.hi) / 2 }));
    for (let i = 1; i < placed.length; i++) {
      const [below, here] = [placed[i - 1], placed[i]];
      if (below && here && below.y - here.y < 14) here.y = below.y - 14;
    }
    return placed.map((p) => ({ ...p, x: left(last.c.year) + bar + 8 }));
  });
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
      {#each y.ticks(wide ? 6 : 4) as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text
          x={pad.left - 6}
          y={y(t)}
          dy="0.32em"
          text-anchor="end"
          font-size="11"
          fill={ink.secondary}>{formatTick(t)}</text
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
          {#if c.originations}
            <rect
              x={x0}
              y={y(c.originations.total) + 1}
              width={bar}
              height={Math.max(0, y(0) - y(c.originations.total) - 1)}
              fill="none"
              stroke={ink.primary}
              class="pointer-events-none"
            />
            <text
              x={x0 + bar / 2}
              y={y(c.originations.total) - 6}
              text-anchor="middle"
              font-size="11"
              font-weight="600"
              fill={ink.primary}>{formatCompact(c.originations.total)}</text
            >
          {:else if waiting}
            <text
              x={x0 + bar / 2}
              y={y(0) - 8}
              text-anchor="middle"
              font-size="11"
              fill={ink.secondary}>…</text
            >
          {/if}
        </g>
        <text
          x={x0 + bar / 2}
          y={height - 26}
          text-anchor="middle"
          font-size="12"
          fill={at === c.year ? ink.primary : ink.secondary}>{c.year}</text
        >
        {#if c.originations}
          <text
            x={x0 + bar / 2}
            y={height - 6}
            text-anchor="middle"
            font-size="11"
            class="tabular-nums"
            fill={ink.primary}>{formatCompact(c.originations.bands[REFINANCE] ?? 0)}</text
          >
        {/if}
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
      <rect
        x={wide ? width - pad.right + 8 : pad.left - 14}
        y={height - 15}
        width="10"
        height="10"
        fill={PURPOSES[REFINANCE]?.fill}
        stroke={ink.primary}
      />
      {#if wide}
        <text x={width - pad.right + 24} y={height - 6} font-size="12" fill={ink.primary}
          >Refinances alone</text
        >
      {/if}
      {#each labels as l (l.purpose.key)}
        <text x={l.x} y={l.y} dy="0.32em" font-size="12" fill={ink.primary}>{l.purpose.label}</text>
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
                      class="on-page mr-1.5 inline-block size-2.5 rounded-[2px] border border-ink align-[-1px]"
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
