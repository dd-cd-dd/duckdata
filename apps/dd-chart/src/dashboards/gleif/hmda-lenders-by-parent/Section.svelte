<script lang="ts">
  // What GLEIF adds to HMDA: lenders that file apart under names of their own, put together by the
  // ultimate parent each of them names. A floor, as most lenders name none, and the words say so.
  import { formatCount, formatPercent, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { ADDED, FED_GROUPS, NOT_TIES, YEAR, loadLenders, type Lenders } from "./load";

  let { position }: { position: number } = $props();

  const load = loadLenders();
  /** What the picture leaves out: how a tie was taken, and which were not. */
  const words = (l: Lenders): { caption: string[]; detail: string[] } => {
    const beside = (groups: Lenders["groups"]): number =>
      groups.reduce((sum, g) => sum + g.sum - g.lenders[0].records, 0);
    return {
      caption: [
        `HMDA, the US register of mortgage applications, names each lender by its LEI, and here as the lender typed it. A lender is put in a group by the ultimate parent it names in GLEIF, if the tie began by the end of ${String(YEAR)}; a parent that files is one of its own lenders. Records are applications, whatever became of them, and loans bought, so a rank by records, among all ${formatCount(l.filers)} lenders, is not one by loans made.`,
        `The ${formatCount(l.drawn.length)} groups drawn hold ${formatPercent(beside(l.drawn) / beside(l.groups), 0)} of the records that all ${formatCount(l.groups.length)} add beside their largest lenders.`,
      ],
      detail: [
        `Left out: ${plural(l.later, "tie")} that began after ${String(YEAR)}, and ${formatCount(NOT_TIES.length)} that the Philadelphia Fed’s HMDA Lender File for ${String(YEAR)} contradicts. ${NOT_TIES.map((t) => `${t.lender}, ${t.why}`).join("; ")}.`,
        `Not tied, so not in the sums: Newrez says its parent does not consent to an LEI, and the Fed’s file puts it in one organisation with the lenders that name Rithm Capital. Prosperity Home Mortgage and HomeServices Lending, of Berkshire Hathaway’s HomeServices of America, name no parent either.`,
        `The Fed’s file has ${formatCount(FED_GROUPS)} groups of two or more lenders for ${String(YEAR)}. It groups by who controls a lender, GLEIF by whose accounts include it.`,
      ],
    };
  };
</script>

<Frame
  {position}
  title={(l?: Lenders) =>
    l === undefined
      ? "How GLEIF ties US mortgage lenders into groups"
      : `${formatCount(l.groups[0]?.lenders.length ?? 0)} US mortgage lenders belong to ${l.groups[0]?.name ?? ""}: GLEIF ties ${formatCount(l.grouped)} of ${formatCount(l.filers)} into ${formatCount(l.groups.length)} groups`}
  deck={(l?: Lenders) =>
    `Each blue dot is a lender, by mortgage records filed for ${String(YEAR)}; an orange dot sums those of one ultimate parent, for the ${l === undefined ? "" : `${formatCount(l.drawn.length)} `}groups that add ${formatCount(ADDED)} or more to their largest.`}
  {load}
  what="mortgage lenders and their parents"
  height="580px"
  note={(l?: Lenders) =>
    `Groups and sums are a floor: only ${l === undefined ? "some" : formatCount(l.naming)} lenders name an ultimate parent, and the Philadelphia Fed’s lender file, which contradicts ${formatCount(NOT_TIES.length)} ties left out here, finds ${String(FED_GROUPS)} groups. Records include refused applications and loans bought.`}
>
  {#snippet children(l: Lenders)}
    <Chart groups={l.drawn} filers={l.filers} />
  {/snippet}
  {#snippet table(l: Lenders)}
    <TableView
      summary="{plural(l.drawn.length, 'group')}, {plural(
        l.drawn.reduce((sum, g) => sum + g.lenders.length, 0),
        'lender',
      )}"
      {...words(l)}
    >
      <thead>
        <tr>
          <th>Parent and lenders</th>
          <th>Records</th>
          <th>Rank</th>
        </tr>
      </thead>
      <tbody>
        {#each l.drawn as g (g.lei)}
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
