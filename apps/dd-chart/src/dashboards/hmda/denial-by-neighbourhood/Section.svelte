<script lang="ts">
  import { formatDenialRate } from "../data";
  import { formatCompact } from "../format";
  import RadioGroup from "../RadioGroup.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { LEVELS, loadNeighbourhoods, type Neighbourhoods, type Who } from "./load";

  let who = $state<Who>("all");
</script>

<Section
  title="Are applications denied more often in minority neighbourhoods?"
  deck={(data?: Neighbourhoods) =>
    `Share of decided applications denied${data ? ` in ${String(data.year)}` : ""}, by the census tract's minority share (residents other than non-Hispanic White) and its income against the area median.`}
  what="the latest year's applications and the census tract of each property"
  load={loadNeighbourhoods}
  height="h-[320px] sm:h-[360px]"
  summary={(data: Neighbourhoods) => `${String(data.bins.length)} minority-share bins`}
>
  {#snippet controls()}
    <RadioGroup
      label="Applications from"
      options={[
        { value: "all", label: "All applicants" },
        { value: "white", label: "Non-Hispanic White applicants only" },
      ]}
      bind:value={who}
    />
  {/snippet}
  {#snippet children(data: Neighbourhoods)}<Chart bins={data.bins} {who} />{/snippet}
  {#snippet table(data: Neighbourhoods)}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Minority share</th>
        {#each LEVELS as { label, band } (label)}
          <th class={TABLE.thNum}>{label} <span class={TABLE.aside}>({band})</span></th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each data.bins as bin (bin.label)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{bin.label}</td>
          {#each bin.cells as cell (cell.label)}
            <td class={TABLE.num}>
              {formatDenialRate(cell[who])}
              <span class={TABLE.aside}>of {formatCompact(cell[who].decided)}</span>
            </td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
