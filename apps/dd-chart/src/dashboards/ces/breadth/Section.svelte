<script lang="ts">
  import { ink } from "../../../palette";
  import { MANUFACTURING, PRIVATE } from "../data";
  import { formatJobsChange } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import { HEIGHT, PERIODS, SPANS, loadBreadth, spanLabel, type Month, type Span } from "./model";
  import Scatter from "./Scatter.svelte";
  import Timeline from "./Timeline.svelte";

  let industry = $state<string>(PRIVATE);
  // Three months by default: smoother than one, and still seasonally adjusted.
  let span = $state<Span>(3);
  let hovered = $state<number>();
  const load = loadBreadth();

  const mean = (xs: readonly number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;

  /** Per year, newest first: the mean index and change, and how many months rose on narrow breadth. */
  const years = (months: readonly Month[]) =>
    [...new Set(months.map((m) => m.year))].toReversed().map((year) => {
      const ms = months.filter((m) => m.year === year);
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
</script>

<Frame
  title="Big gains in jobs are broad ones"
  deck="The diffusion index is the share of industries adding jobs, plus half of those unchanged: above 50, more are adding than cutting."
  {load}
  what="the diffusion indexes and private employment"
  height="{HEIGHT + 58}px"
>
  {#snippet controls()}
    <div class="flex flex-wrap items-center gap-x-6 gap-y-1">
      <RadioGroup
        label="Industries"
        options={[
          { value: PRIVATE, label: "Total private" },
          { value: MANUFACTURING, label: "Manufacturing" },
        ]}
        bind:value={industry}
      />
      <RadioGroup
        label="Span"
        options={SPANS.map((value) => ({
          value,
          label: { 1: "1 month", 3: "3 months", 6: "6 months", 12: "12 months, unadjusted" }[value],
        }))}
        bind:value={span}
      />
    </div>
  {/snippet}
  {#snippet children(breadth: readonly Month[])}
    {@const months = breadth.filter((m) => m.industry === industry)}
    <div class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
      {#each Object.values(PERIODS) as { label, paint } (label)}
        <span class="inline-flex items-center gap-1.5">
          <span class="size-2 rounded-full" style:background-color={paint}></span>{label}
        </span>
      {/each}
      <span class="inline-flex items-center gap-1.5">
        <span class="size-2 rounded-full border border-ink" style:background-color={ink.hollow}
        ></span>
        Preliminary
      </span>
    </div>
    <div class="font-chart grid grid-cols-1 gap-x-8 gap-y-6 lg:grid-cols-2">
      {#each [Timeline, Scatter] as Panel (Panel)}
        <div>
          <p class="axis-title mb-1">Diffusion index, {spanLabel(span)}</p>
          <Panel {months} {span} bind:hovered />
        </div>
      {/each}
    </div>
  {/snippet}
  {#snippet table(breadth: readonly Month[])}
    <TableView
      summary="by year"
      columns={[
        "Year",
        `Mean ${spanLabel(span)} index`,
        "Mean jobs added a month",
        `Months with a ${spanLabel(span)} gain`,
        "Of those, index under 50",
      ]}
      rows={years(breadth.filter((m) => m.industry === industry))}
    />
  {/snippet}
</Frame>
