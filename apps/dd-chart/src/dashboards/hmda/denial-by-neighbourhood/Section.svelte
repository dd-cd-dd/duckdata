<script lang="ts">
  import { formatDenialRate } from "../data";
  import { formatCompact } from "../format";
  import RadioGroup from "../RadioGroup.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import {
    BINS,
    LEVELS,
    binLabel,
    loadNeighbourhoods,
    type Who,
    type Neighbourhoods,
  } from "./load";

  let who = $state<Who>("all");
</script>

<Section
  title="Are applications denied more often in minority neighbourhoods?"
  deck={(data?: Neighbourhoods) =>
    `Share of decided applications denied${data ? ` in ${String(data.year)}` : ""}, by the minority share of the property's census tract, with a line for each tract income level.`}
  what="the latest year's applications and the census tract of each property"
  load={loadNeighbourhoods}
  height="h-[320px] sm:h-[360px]"
  summary={() => `${String(BINS.length)} minority-share bins`}
>
  {#snippet controls()}
    <RadioGroup
      label="Applications from"
      options={[
        { value: "all", label: "All applicants" },
        { value: "white", label: "White applicants only" },
      ]}
      bind:value={who}
    />
  {/snippet}
  {#snippet children(data: Neighbourhoods)}<Chart cells={data.cells} {who} />{/snippet}
  {#snippet table(data: Neighbourhoods)}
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
  {/snippet}
</Section>
