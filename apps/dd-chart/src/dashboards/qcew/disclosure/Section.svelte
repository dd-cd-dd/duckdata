<script lang="ts">
  import { ink } from "../../../palette";
  import { formatCount, formatShare } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import History from "./History.svelte";
  import Levels from "./Levels.svelte";
  import { AREAS, CELLS, JOBS, LEVELS, loadDisclosure, type Disclosure } from "./load";

  const load = loadDisclosure();
  /** The level both charts mark. */
  let selected = $state("sector");
</script>

<Section
  title="In fine detail many figures are withheld, yet most jobs still show"
  deck={(d?: Disclosure) =>
    `Share of cells (one per area, ownership and industry) that BLS publishes in ${String(d?.year ?? "the latest year")}, and the share of all jobs in them. It withholds a cell that could reveal a single employer.`}
  {load}
  what="published and withheld cells"
  height="676px"
>
  {#snippet children(d: Disclosure)}
    <p class="font-chart flex flex-wrap gap-x-5 gap-y-1 text-sm">
      {#each [{ text: "Share of cells published", fill: ink.hollow, stroke: CELLS }, { text: "Share of jobs in the published cells", fill: JOBS, stroke: JOBS }] as key (key.text)}
        <span
          ><svg width="13" height="13" class="inline-block align-[-1px]" aria-hidden="true"
            ><circle
              cx="6.5"
              cy="6.5"
              r="4.5"
              fill={key.fill}
              stroke={key.stroke}
              stroke-width="2"
            /></svg
          >
          {key.text}</span
        >
      {/each}
    </p>
    <Levels latest={d.latest} bind:selected />
    <TableView
      summary="{LEVELS.length} levels, {d.year}"
      columns={["Level", ...AREAS.flatMap((area) => [`${area}: cells`, "published", "jobs"])]}
      rows={LEVELS.map(({ code, name }) => ({
        key: code,
        cells: [
          name,
          ...d.latest
            .filter((c) => c.level.code === code)
            .flatMap((c) => [
              formatCount(c.cells),
              formatShare(c.published, c.cells, 1),
              formatShare(c.jobs, c.total, 1),
            ]),
        ],
      }))}
    />
    <label class="flex flex-wrap items-baseline gap-x-2">
      <span class="font-chart axis-title"
        >Share published in the states each year, cells from 2001:</span
      >
      <select bind:value={selected} class="rounded border border-axis px-1.5 py-0.5 text-sm">
        {#each LEVELS as { code, name } (code)}
          <option value={code}>{name}</option>
        {/each}
      </select>
    </label>
    <History rows={d.states.filter((c) => c.level.code === selected)} />
  {/snippet}
</Section>
