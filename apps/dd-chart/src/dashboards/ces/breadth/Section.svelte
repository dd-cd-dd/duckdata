<script lang="ts">
  import { ink } from "../../../palette";
  import { MANUFACTURING, PRIVATE } from "../data";
  import { formatJobsChange } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import {
    INDUSTRY_NAMES,
    PAINT,
    PLOT,
    RECENT_FROM,
    SPANS,
    loadBreadth,
    scaleOf,
    spanLabel,
    type Breadth,
    type Industry,
    type Month,
    type Period,
    type Span,
  } from "./model";
  import Scatter from "./Scatter.svelte";
  import Timeline from "./Timeline.svelte";

  let industry = $state<Industry>(PRIVATE);
  // Three months by default: smoother than one, and still seasonally adjusted.
  let span = $state<Span>(3);
  let hovered = $state<number>();
  const load = loadBreadth();

  const noun = $derived(industry === PRIVATE ? "private jobs" : "manufacturing jobs");
  const LEGEND: readonly { readonly period: Period; readonly label: string }[] = [
    { period: "other", label: "Other months" },
    { period: "pandemic", label: "2020–21" },
    { period: "recent", label: `${String(RECENT_FROM)} on` },
  ];
  const mean = (xs: readonly number[]) => xs.reduce((a, b) => a + b, 0) / Math.max(1, xs.length);

  /** Per year: the mean index and change, and how many months rose on narrow breadth. */
  function years(months: readonly Month[]) {
    const first = months[0]?.year ?? 0;
    const by: Month[][] = [];
    for (const m of months) (by[m.year - first] ??= []).push(m);
    return by.map((ms, i) => {
      const year = first + i;
      const up = ms.filter((m) => m.change[span] > 0);
      return {
        key: String(year),
        cells: [
          `${String(year)}${ms.length < 12 ? ` (${String(ms.length)} months)` : ""}`,
          mean(ms.map((m) => m.index[span])).toFixed(1),
          formatJobsChange(mean(ms.map((m) => m.change[span]))),
          String(up.length),
          String(up.filter((m) => m.index[span] < 50).length),
        ],
      };
    });
  }
</script>

<Frame
  title="Big gains in jobs are broad ones"
  deck="The diffusion index is the share of industries adding jobs, plus half of those unchanged: above 50, more are adding than cutting."
  {load}
  what="the diffusion indexes and private employment"
  height="{PLOT.height + 58}px"
>
  {#snippet controls()}
    <div class="flex flex-wrap items-center gap-x-6 gap-y-1">
      <RadioGroup
        label="Industries"
        options={([PRIVATE, MANUFACTURING] as const).map((value) => ({
          value,
          label: INDUSTRY_NAMES[value],
        }))}
        bind:value={industry}
      />
      <RadioGroup
        label="Span"
        options={SPANS.map((value) => ({
          value,
          label: value === 1 ? "1 month" : `${String(value)} months`,
        }))}
        bind:value={span}
      />
    </div>
  {/snippet}
  {#snippet children(breadth: Breadth)}
    {@const months = breadth[industry]}
    <div class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
      {#each LEGEND as { period, label } (period)}
        <span class="inline-flex items-center gap-1.5">
          <span class="size-2 rounded-full" style:background-color={PAINT[period]}></span>{label}
        </span>
      {/each}
      <span class="inline-flex items-center gap-1.5">
        <span class="size-2 rounded-full border border-ink" style:background-color={ink.hollow}
        ></span>
        Preliminary
      </span>
    </div>
    <div class="font-chart grid gap-x-8 gap-y-6 lg:grid-cols-2">
      <div>
        <p class="axis-title mb-1">Diffusion index</p>
        <Timeline {months} {span} bind:hovered />
      </div>
      <div>
        <p class="axis-title mb-1">Diffusion index</p>
        <Scatter {months} {span} scale={scaleOf(months, span)} {noun} bind:hovered />
      </div>
    </div>
  {/snippet}
  {#snippet table(breadth: Breadth)}
    <TableView
      summary="by year"
      columns={[
        "Year",
        `Mean ${spanLabel(span)} index`,
        "Mean change a month",
        "Months jobs rose",
        "… with index under 50",
      ]}
      rows={years(breadth[industry])}
    />
  {/snippet}
</Frame>
