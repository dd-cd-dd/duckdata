<script lang="ts">
  import { follow } from "../follow.svelte";
  import { formatPercent, listing } from "../format";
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

  /**
   * The most nearly unanimous gainer and loser (ties to the larger national change), naming the few
   * units that went the other way.
   */
  function takeaway(s: Shift): string {
    const rank = (p: Panel) => p.rose + change(p.nation);
    const gainer = s.panels.toSorted((a, b) => rank(b) - rank(a))[0];
    const loser = s.panels.toSorted((a, b) => rank(a) - rank(b))[0];
    const where = (p: Panel, up: boolean) => {
      const against = p.lines.filter((l) => l.last > l.first !== up).map((l) => l.unit.name);
      return against.length === 0
        ? "every state, DC, Puerto Rico and the Virgin Islands"
        : against.length <= 3
          ? `every state but ${listing(against)}`
          : `${String(p.lines.length - against.length)} of ${String(p.lines.length)}`;
    };
    return gainer && loser
      ? `From ${String(s.firstYear)} to ${String(s.lastYear)}, ${gainer.name.toLowerCase()} took a larger share of jobs in ${where(gainer, true)}, and ${loser.name.toLowerCase()} a smaller one in ${where(loser, false)}.`
      : "";
  }
</script>

<Section
  title="How every state's job mix has changed since 1990"
  deck="Each panel is a supersector. Each grey line is how much that sector's share of a state's jobs has risen or fallen since 1990, in percentage points, on one scale in every panel; the black line pools the 50 states and DC. Panels run from the largest national gain to the largest loss."
  load={loadShift()}
  reading="state jobs by sector"
  height="h-[1000px] lg:h-[540px]"
>
  {#snippet children(shift: Shift)}
    <p class="text-sm">{takeaway(shift)}</p>
    <label class="flex items-center gap-2 text-sm">
      <span class="text-secondary">Follow a state</span>
      <select class="rounded border border-axis px-1.5 py-0.5" bind:value={follow.fips}>
        <option value="">none</option>
        {#each shift.units as u (u.fips)}
          <option value={u.fips}>{u.name}</option>
        {/each}
      </select>
    </label>
    <div
      bind:clientWidth={width}
      class="grid gap-x-2 gap-y-4"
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
  {#snippet notes(shift: Shift)}
    <p class="text-sm text-secondary">
      Nearly every state moved the same way at once: manufacturing fell hardest from 2000 to 2010,
      education and health climbed throughout, and leisure dropped everywhere in 2020 and came back.
      The labelled lines went furthest each way; hover a line, click it or pick a state to follow it
      through every panel, and into the hours and pay chart further down.
    </p>
    <p class="text-xs text-secondary">
      Share is a sector's annual average jobs over the state's total nonfarm jobs. The pooled line
      weighs large states more; Puerto Rico and the Virgin Islands are drawn but not pooled.
      Florida's and Puerto Rico's mining, logging and construction were not published before 2002
      and 2001; those years are the total less the other nine sectors.
    </p>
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
