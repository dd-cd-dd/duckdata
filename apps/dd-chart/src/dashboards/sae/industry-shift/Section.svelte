<script lang="ts">
  import { follow } from "../follow.svelte";
  import { formatPercent } from "../format";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import { formatPoints, loadShift, type Point, type Shift } from "./model";
  import PanelView from "./Panel.svelte";

  let pointed = $state.raw<Point>();
  let width = $state(0);
  const columns = $derived(width >= 960 ? 5 : 2);
</script>

<Section
  title="Nearly every state moved from factories to education and health"
  deck={(shift: Shift) =>
    `How each industry group's share of a state's jobs changed from ${String(shift.firstYear)} to ${String(shift.lastYear)}. The heavy line is the 50 states and DC together.`}
  load={loadShift()}
  reading="state jobs by industry"
  height="h-[1245px] lg:h-[520px]"
  summary={(shift: Shift) =>
    `${String(shift.panels.length)} industry groups; shares are for the 50 states and DC`}
>
  {#snippet children(shift: Shift)}
    <label class="flex items-center gap-2 text-sm">
      <span class="text-secondary">Follow a state</span>
      <select class="rounded border border-axis px-1.5 py-0.5" bind:value={follow.fips}>
        <option value="">None</option>
        {#each shift.states as [fips, name] (fips)}
          <option value={fips}>{name}</option>
        {/each}
      </select>
    </label>
    <p class="font-chart axis-title">
      Change in share of jobs since {shift.firstYear}, percentage points
    </p>
    <div
      bind:clientWidth={width}
      class="font-chart grid items-end gap-x-2 gap-y-4"
      style:grid-template-columns="repeat({columns}, minmax(0, 1fr))"
    >
      {#each shift.panels as panel, i (panel.code)}
        <PanelView {panel} {shift} yLabels={i % columns === 0} bind:pointed />
      {/each}
    </div>
  {/snippet}
  {#snippet head(shift: Shift)}
    <th class={TABLE.th}>Industry group</th>
    <th class={TABLE.thNum}>{shift.firstYear}</th>
    <th class={TABLE.thNum}>{shift.lastYear}</th>
    <th class={TABLE.thNum}>Change</th>
    <th class={TABLE.thNum}>Rose in</th>
    <th class={TABLE.th}>Highest change</th>
    <th class={TABLE.th}>Lowest change</th>
  {/snippet}
  {#snippet rows(shift: Shift)}
    {#each shift.panels as { code, name, nation, states } (code)}
      <tr class={TABLE.row}>
        <td class={TABLE.td}>{name}</td>
        <td class={TABLE.num}>{formatPercent(nation.first.share)}</td>
        <td class={TABLE.num}>{formatPercent(nation.last.share)}</td>
        <td class={TABLE.num}>{formatPoints(nation.last.change)}</td>
        <td class={TABLE.num}
          >{states.filter((l) => l.last.change > 0).length} of {states.length}</td
        >
        {#each [...states.slice(0, 1), ...states.slice(-1)] as { last }, end (end)}
          <td class={TABLE.td}>{last.name} {formatPoints(last.change)}</td>
        {/each}
      </tr>
    {/each}
  {/snippet}
</Section>
