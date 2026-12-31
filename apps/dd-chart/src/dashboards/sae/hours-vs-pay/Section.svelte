<script lang="ts">
  import { follow } from "../follow.svelte";
  import { formatDollars, formatHours } from "../format";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadScatter, type Scatter } from "./model";
</script>

<Section
  title="Hours and pay depend on the industry more than the state"
  deck={(data: Scatter) =>
    `Each dot is a state's private-sector average in ${String(data.year)}; grey dots are the other industries. Panels run from the lowest median pay to the highest. BLS does not publish every state in every industry.`}
  load={loadScatter()}
  reading="state hours and earnings"
  height="h-[1175px] lg:h-[955px]"
  summary={(scatter: Scatter) => `${String(scatter.industries.length)} industries`}
>
  {#snippet children(scatter: Scatter)}
    <label class="flex items-center gap-2 text-sm">
      <span class="text-secondary">Follow a state</span>
      <!-- A followed unit with no published pay (the territories) shows as none. -->
      <select
        class="rounded border border-axis px-1.5 py-0.5"
        bind:value={
          () => (scatter.states.has(follow.fips) ? follow.fips : ""), (fips) => (follow.fips = fips)
        }
      >
        <option value="">None</option>
        {#each scatter.states as [fips, name] (fips)}
          <option value={fips}>{name}</option>
        {/each}
      </select>
    </label>
    <Chart {scatter} />
  {/snippet}
  {#snippet head()}
    <th class={TABLE.th}>Industry</th>
    <th class={TABLE.thNum}>States</th>
    <th class={TABLE.thNum}>Median hours</th>
    <th class={TABLE.thNum}>Median per hour</th>
    <th class={TABLE.th}>Lowest per hour</th>
    <th class={TABLE.th}>Highest per hour</th>
  {/snippet}
  {#snippet rows(scatter: Scatter)}
    {#each scatter.industries as i (i.code)}
      <tr class={TABLE.row}>
        <td class={TABLE.td}>{i.label}</td>
        <td class={TABLE.num}>{i.points.length}</td>
        <td class={TABLE.num}>{formatHours(i.hours)}</td>
        <td class={TABLE.num}>{formatDollars(i.hourly)}</td>
        {#each [...i.points.slice(-1), ...i.points.slice(0, 1)] as p, end (end)}
          <td class={TABLE.td}>{p.state} {formatDollars(p.hourly)}</td>
        {/each}
      </tr>
    {/each}
  {/snippet}
</Section>
