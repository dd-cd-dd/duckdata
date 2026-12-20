<script lang="ts">
  import { formatDenialRate } from "../data";
  import { formatCompact } from "../format";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import {
    BINS,
    LEVELS,
    binLabel,
    loadNeighbourhoods,
    type Neighbourhoods,
    type Who,
  } from "./load";

  let data = $state.raw<Neighbourhoods>();
  let failed = $state("");
  let who = $state<Who>("all");

  function start() {
    loadNeighbourhoods().then(
      (d) => (data = d),
      (error: unknown) => (failed = `Could not read the applications: ${String(error)}`),
    );
  }
</script>

<Section
  title="Are applications denied more often in minority neighbourhoods?"
  deck="Share of decided applications denied{data
    ? ` in ${String(data.year)}`
    : ''}, by the minority share of the property's census tract, with a line for each tract income level."
  {start}
>
  <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
    <legend class="float-left mr-1 text-secondary">Applications from</legend>
    {#each [{ value: "all", label: "All applicants" }, { value: "white", label: "White applicants only" }] as const as option (option.value)}
      <label class="inline-flex cursor-pointer items-center gap-1.5">
        <input
          type="radio"
          class="accent-ink"
          name="denial-by-neighbourhood-who"
          value={option.value}
          bind:group={who}
        />
        {option.label}
      </label>
    {/each}
  </fieldset>
  {#if data === undefined}
    <Pending
      height="h-[320px] sm:h-[360px]"
      label="Reading the latest year's applications, the census tract of each property and the tracts' census figures (about 190 MB)…"
      error={failed}
    />
  {:else}
    <Chart cells={data.cells} {who} />
  {/if}
  {#snippet table()}
    {#if data !== undefined}
      <TableView summary="{BINS.length} minority-share bins">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>Minority share</th>
            {#each LEVELS as level (level.key)}
              <th class={TABLE.thNum} title={level.band}>{level.label}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each BINS as bin (bin)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{binLabel(bin)}</td>
              {#each LEVELS as level (level.key)}
                {@const c = data.cells.find((c) => c.level === level.key && c.bin === bin)}
                <td class={TABLE.num}>
                  {c ? formatDenialRate(c[who]) : "–"}
                  <span class={TABLE.aside}>of {formatCompact(c?.[who].decided ?? 0)}</span>
                </td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
