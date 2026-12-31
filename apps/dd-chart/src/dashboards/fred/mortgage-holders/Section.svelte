<script lang="ts">
  import { formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Chart from "./Chart.svelte";
  import { BANDS, formatDollars, loadQuarters, type Measure, type Quarter } from "./load";

  const load = loadQuarters();
  let measure = $state<Measure>("share");
  const MEASURES: readonly { readonly value: Measure; readonly label: string }[] = [
    { value: "share", label: "Share of the total" },
    { value: "dollars", label: "Dollars" },
  ];
  /** The table's rows, newest first: the latest quarter and each year's last. */
  const yearEnds = (quarters: readonly Quarter[]) =>
    quarters.filter((q, i) => q.label.startsWith("Q4") || i === quarters.length - 1).toReversed();
</script>

<Frame
  title="Home mortgages moved from banks to Fannie, Freddie and agency pools"
  deck={measure === "share"
    ? "Share of US mortgage debt on one-to-four-family homes, by holder, quarterly (yearly before 1952)."
    : "US mortgage debt on one-to-four-family homes, by holder, quarterly (yearly before 1952), not adjusted for inflation."}
  {load}
  what="twelve holders' mortgages, 1945 to today"
  height="460px"
  summary={(quarters: readonly Quarter[]) => `${String(yearEnds(quarters).length)} quarter-ends`}
>
  {#snippet controls()}
    <RadioGroup label="Show" options={MEASURES} bind:value={measure} />
  {/snippet}
  {#snippet children(quarters: readonly Quarter[])}
    <ul
      class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs"
      aria-label="Holders, top of the stack first"
    >
      {#each BANDS as band (band.label)}
        <li class="inline-flex items-center gap-1.5" title={band.gloss}>
          <span class="inline-block size-2.5 rounded-[2px]" style:background-color={band.fill}
          ></span>
          {band.label}
        </li>
      {/each}
    </ul>
    <Chart {quarters} {measure} />
  {/snippet}
  {#snippet table(quarters: readonly Quarter[])}
    <thead>
      <tr>
        <th>Quarter</th>
        <th>Total</th>
        {#each BANDS as band (band.label)}
          <th class="align-bottom whitespace-normal" title={band.gloss}>{band.label}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each yearEnds(quarters) as q (q.label)}
        <tr>
          <td class="whitespace-nowrap">{q.label}</td>
          <td>{formatDollars(q.total)}</td>
          {#each q.bands as value, b (b)}
            <td>
              {measure === "share" ? formatShare(value, q.total) : formatDollars(value)}
            </td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
