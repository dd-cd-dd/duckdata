<script lang="ts">
  import { follow } from "../follow.svelte";
  import { formatPercent } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import {
    formatPoints,
    loadShift,
    type Line,
    type Panel,
    type Pointer,
    type Shift,
  } from "./model";
  import PanelView from "./Panel.svelte";

  // The unit followed, picked by click or the menu; the pointer's line traces over it.
  let pointer = $state<Pointer>();
  const chosen = $derived(pointer?.fips ?? (follow.fips === "" ? undefined : follow.fips));
  let width = $state(0);
  const columns = $derived(width >= 960 ? 5 : 2);
  const change = (l: Line): number => l.last - l.first;
  const extreme = (p: Panel, pick: (a: number, b: number) => boolean): Line | undefined =>
    p.lines.reduce<Line | undefined>(
      (m, l) => (m && !pick(change(l), change(m)) ? m : l),
      undefined,
    );
</script>

<Section
  title="Nearly every state moved from factories to education and health"
  deck="Change since 1990 in each industry group's share of a state's jobs, in percentage points. The black line is the 50 states and DC together."
  load={loadShift()}
  reading="state jobs by sector"
  height="h-[1150px] lg:h-[490px]"
>
  {#snippet children(shift: Shift)}
    <label class="flex items-center gap-2 text-sm">
      <span class="text-secondary">Follow a state here and in the hours and pay chart</span>
      <select class="rounded border border-axis px-1.5 py-0.5" bind:value={follow.fips}>
        <option value="">none</option>
        {#each shift.units as u (u.fips)}
          <option value={u.fips}>{u.name}</option>
        {/each}
      </select>
    </label>
    <p class="font-chart axis-title">Change in share of jobs, percentage points</p>
    <div
      bind:clientWidth={width}
      class="font-chart grid items-end gap-x-2 gap-y-4"
      style:grid-template-columns="repeat({columns}, minmax(0, 1fr))"
    >
      {#each shift.panels as panel, i (panel.code)}
        <PanelView
          {panel}
          firstYear={shift.firstYear}
          lastYear={shift.lastYear}
          domain={shift.domain}
          yLabels={i % columns === 0}
          {chosen}
          {pointer}
          onpoint={(at: Pointer | undefined) => {
            pointer = at;
          }}
          onpick={(fips: string) => {
            follow.fips = follow.fips === fips ? "" : fips;
          }}
        />
      {/each}
    </div>
  {/snippet}
  {#snippet table(shift: Shift)}
    <TableView summary="{shift.panels.length} sectors">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Sector</th>
          <th class={TABLE.thNum}>{shift.firstYear}</th>
          <th class={TABLE.thNum}>{shift.lastYear}</th>
          <th class={TABLE.thNum}>Change</th>
          <th class={TABLE.thNum}>Rose in</th>
          <th class={TABLE.th}>Largest gain</th>
          <th class={TABLE.th}>Largest loss</th>
        </tr>
      </thead>
      <tbody>
        {#each shift.panels as p (p.code)}
          {@const up = extreme(p, (a, b) => a > b)}
          {@const down = extreme(p, (a, b) => a < b)}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{p.name}</td>
            <td class={TABLE.num}>{formatPercent(p.nation.first)}</td>
            <td class={TABLE.num}>{formatPercent(p.nation.last)}</td>
            <td class={TABLE.num}>{formatPoints(change(p.nation))}</td>
            <td class={TABLE.num}>{p.rose} of {p.lines.length}</td>
            <td class={TABLE.td}>{up ? `${up.unit.name} ${formatPoints(change(up))}` : ""}</td>
            <td class={TABLE.td}>{down ? `${down.unit.name} ${formatPoints(change(down))}` : ""}</td
            >
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
