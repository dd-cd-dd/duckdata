<script lang="ts">
  import { scaleBand, scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCompact, formatPercent, formatTick } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing, type Fact } from "../ui";
  import { PURPOSES, type Column } from "./load";

  // An ellipsis marks the place of a year still being read.
  let { columns, reading }: { columns: readonly Column[]; reading: boolean } = $props();

  let width = $state(0);
  const height = $derived(width >= 640 ? 400 : 340);
  const pad = { top: 36, right: 2, bottom: 24, left: 36 };

  const x = $derived(
    scaleBand<number>()
      .domain(columns.map((c) => c.year))
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)])
      .paddingInner(0.3)
      .paddingOuter(0.15),
  );
  const y = $derived(
    scaleLinear()
      .domain([0, Math.max(1, ...columns.map((c) => c.data?.total ?? 0))])
      .nice()
      .range([height - pad.bottom, pad.top]),
  );

  /** Each year's segments, bottom up (flat until it is read), with a 2 px gap between neighbours. */
  const bars = $derived(
    columns.map(({ year, data }) => {
      let top = 0;
      const segments = PURPOSES.map(({ key, fill }, i) => {
        const floor = y(top) - (i === 0 ? 0 : 1);
        top += data?.[key] ?? 0;
        return { key, fill, top: y(top) + 1, height: Math.max(0, floor - y(top) - 1) };
      });
      return { year, data, left: x(year) ?? 0, segments };
    }),
  );

  // The column under the pointer or picked by the keyboard; a reader is told of the latest until then.
  let at = $state<number>();
  const here = $derived(columns[at ?? columns.length - 1]);
  const facts = $derived.by((): readonly Fact[] => {
    const data = here?.data;
    if (data === undefined) return [];
    return [
      ...PURPOSES.toReversed().map(({ key, label, fill }) => ({
        label,
        colour: fill,
        value: formatCompact(data[key]),
        aside: formatPercent(data[key] / data.total),
      })),
      { label: "Loans made", value: formatCompact(data.total), strong: true },
    ];
  });

  const STEPS: Readonly<Record<string, number>> = {
    ArrowLeft: -1,
    ArrowRight: 1,
    Home: -Infinity,
    End: Infinity,
  };
  function onkeydown(e: KeyboardEvent) {
    const step = STEPS[e.key];
    if (step === undefined) return;
    e.preventDefault();
    at = Math.min(columns.length - 1, Math.max(0, (at ?? columns.length) + step));
  }
  function point(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const across = e.clientX - e.currentTarget.getBoundingClientRect().left - pad.left;
    const i = Math.floor(across / x.step());
    at = i in columns ? i : undefined;
  }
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
      aria-valuenow={here?.year ?? 0}
      aria-valuetext="{here?.year}: {facts.length === 0
        ? 'not read yet'
        : facts.map((f) => `${f.label} ${f.value}`).join('; ')}"
      class={FOCUS}
      {onkeydown}
      {...pointing(() => (at = undefined), point)}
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
      {#each bars as { year, data, left, segments }, i (year)}
        <g opacity={at === undefined || at === i ? 1 : 0.45}>
          {#each segments as s (s.key)}
            <rect x={left} y={s.top} width={x.bandwidth()} height={s.height} fill={s.fill} />
          {/each}
        </g>
        <g transform="translate({left + x.bandwidth() / 2})" text-anchor="middle">
          {#if data === undefined && reading}
            <text y={y(0) - 8} class="tick">…</text>
          {/if}
          <text y={height - 8} class={["tick", at === i && "fill-ink"]}>{year}</text>
        </g>
      {/each}
    </svg>
    {#if at !== undefined && here}
      <Tip
        {...beside((bars[at]?.left ?? 0) + x.bandwidth() / 2, width, x.bandwidth() / 2 + 8)}
        top={8}
        title={String(here.year)}
        sub="{formatCompact(here.records)} records filed{here.data
          ? ''
          : '; its loans are not read yet'}"
        {facts}
      />
    {/if}
  {/if}
</div>
