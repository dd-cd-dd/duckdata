<script lang="ts">
  // What GLEIF adds to HMDA: lenders that file apart under names of their own, put together by the
  // ultimate parent each of them names. A floor, as most lenders name none, and the words say so.
  import { formatCount, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { ADDED, NOT_TIES, loadLenders, type Lenders } from "./load";

  let { position }: { position: number } = $props();

  const load = loadLenders();
</script>

<!-- The Fed's 160 groups: two or more filers of 2025 that share an ORG, its code for the organisation.
https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/home-mortgage-disclosure-act-lender-file -->
<Frame
  {position}
  title={(l?: Lenders) =>
    l === undefined
      ? "GLEIF ties US mortgage lenders into parent groups"
      : `GLEIF ties ${formatCount(l.grouped)} of ${formatCount(l.filers)} US mortgage lenders into ${formatCount(l.groups.length)} parent groups`}
  deck={(l?: Lenders) =>
    `A blue dot is one lender’s mortgage records${l === undefined ? "" : ` for ${String(l.year)}`}, an orange dot its group’s sum. Drawn: the ${l === undefined ? "" : `${formatCount(l.drawn.length)} `}groups whose lenders beside the largest filed ${formatCount(ADDED)} or more.`}
  {load}
  what="mortgage lenders and their parents"
  height="580px"
  note={(l?: Lenders) =>
    `A floor: only ${l === undefined ? "some" : formatCount(l.naming)} lenders name an ultimate parent, and the Philadelphia Fed’s lender file for 2025 finds 160 groups. Records include refused applications and loans bought.`}
>
  {#snippet children(l: Lenders)}
    <Chart {...l} />
  {/snippet}
  {#snippet table(l: Lenders)}
    <TableView
      summary="{plural(l.groups.length, 'group')}, {plural(l.grouped, 'lender')}"
      caption="Grouped by the ultimate parent named in GLEIF, for ties begun by the end of {l.year}. Lenders’ names are as they filed them. Rank is by records among all {formatCount(
        l.filers,
      )} lenders, so not by loans made."
      detail={[
        `Left out: ${plural(l.later, "tie")} begun after ${String(l.year)}, and ${formatCount(NOT_TIES.length)} that the Philadelphia Fed’s HMDA Lender File for 2025 contradicts.`,
        "In December 2026 Newrez, of Rithm Capital, and Prosperity Home Mortgage and HomeServices Lending, of Berkshire Hathaway, named no parent.",
      ]}
    >
      <thead>
        <tr>
          <th>Parent and lenders</th>
          <th>Records</th>
          <th>Rank</th>
        </tr>
      </thead>
      <tbody>
        {#each l.groups as g (g.lei)}
          <tr class="font-semibold">
            <td>{g.name}, {plural(g.lenders.length, "lender")}</td>
            <td>{formatCount(g.sum)}</td>
            <td></td>
          </tr>
          {#each g.lenders as m (m.lei)}
            <tr>
              <td><span class="block pl-4 wrap-anywhere">{m.name}</span></td>
              <td>{formatCount(m.records)}</td>
              <td>{formatCount(m.rank)}</td>
            </tr>
          {/each}
          {#if g.untied !== undefined}
            <tr class="text-secondary">
              <td
                ><span class="block pl-4 wrap-anywhere"
                  >{g.untied.name}, which names no parent: not in the sum</span
                ></td
              >
              <td>{formatCount(g.untied.records)}</td>
              <td>{formatCount(g.untied.rank)}</td>
            </tr>
          {/if}
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
