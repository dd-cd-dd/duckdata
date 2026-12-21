<script lang="ts">
  import { follow } from "../follow.svelte";
  import { formatDollars, formatHours } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadScatter, type Scatter } from "./model";

  const load = loadScatter();
  let year = $state("the latest year");
  load.then(
    (d) => (year = String(d.year)),
    () => undefined,
  );
</script>

<Section
  title="Hours and pay depend on the industry more than the state"
  deck="Each dot is a state: the average hours a week its private-sector employees are paid for (across) and what they earn an hour (up) in {year}. Grey dots are the other industries; states BLS publishes no pay for are missing."
  {load}
  reading="state hours and earnings"
  height="h-[700px] lg:h-[900px]"
>
  {#snippet children(scatter: Scatter)}
    <label class="flex items-center gap-2 text-sm">
      <span class="text-secondary">Follow a state here and in the job mix chart</span>
      <!-- A followed unit with no published pay (the territories) shows as none. -->
      <select
        class="rounded border border-axis px-1.5 py-0.5"
        bind:value={
          () => (scatter.states.some((s) => s.fips === follow.fips) ? follow.fips : ""),
          (fips) => (follow.fips = fips)
        }
      >
        <option value="">none</option>
        {#each scatter.states as s (s.fips)}
          <option value={s.fips}>{s.name}</option>
        {/each}
      </select>
    </label>
    <Chart {scatter} followed={follow.fips} />
  {/snippet}
  {#snippet table(scatter: Scatter)}
    <TableView summary="{scatter.industries.length} industries">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Industry</th>
          <th class={TABLE.thNum}>States</th>
          <th class={TABLE.thNum}>Median hours</th>
          <th class={TABLE.thNum}>Median per hour</th>
          <th class={TABLE.th}>Lowest per hour</th>
          <th class={TABLE.th}>Highest per hour</th>
        </tr>
      </thead>
      <tbody>
        {#each scatter.industries as i (i.code)}
          {@const [top, bottom] = [i.points[0], i.points.at(-1)]}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{i.label}</td>
            <td class={TABLE.num}>{i.points.length}</td>
            <td class={TABLE.num}>{formatHours(i.hours)}</td>
            <td class={TABLE.num}>{formatDollars(i.hourly)}</td>
            <td class={TABLE.td}
              >{bottom ? `${bottom.state} ${formatDollars(bottom.hourly)}` : ""}</td
            >
            <td class={TABLE.td}>{top ? `${top.state} ${formatDollars(top.hourly)}` : ""}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
