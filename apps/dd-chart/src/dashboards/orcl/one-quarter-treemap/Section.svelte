<script lang="ts">
  // One quarter of the register, whole.
  import { ELECTIONS, MISSING_QUARTER, tenureOf } from "../data";
  import { formatCount, formatPercentWhole, formatQuarter, plural, typedIn } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadQuarter, type Quarter } from "./load";

  const load = loadQuarter();

  /**
   * What the table says of the quarter. Above it: how quarters are counted, with the quarter that
   * was not published, and what the quarter holds. Under it: first-time shares and the longest pairs.
   */
  function words(q: Quarter): string[] {
    const all = q.lists.flatMap((l) => l.tiles);
    const funded = all.filter((t) => t.fundedBy !== "");
    const previous = all.filter((t) => t.previous).length;
    const first = all.filter((t) => t.quarters === 1);
    const starting = first.filter((t) =>
      q.lists.some((l) => l.firm === t.firm && l.began === q.quarter),
    );
    const share = (c: { readonly declarations: number; readonly firstTime: number }): number =>
      c.firstTime / c.declarations;
    // The quarter after the last election campaign, and the quarters between it and this one.
    const after = (ELECTIONS.days.at(-1)?.campaign ?? 0) + 1;
    const then = q.history.find((c) => c.quarter === after);
    const between = q.history.filter((c) => c.quarter > after && c.quarter < q.quarter).map(share);
    // The two longest-standing pairs, and whether the first has been named for every quarter the
    // data holds since its first: the quarter that was not published is none of them.
    const [longest, next] = all.toSorted((a, b) => b.quarters - a.quarters);
    const published = q.history.filter((c) => c.quarter >= (longest?.first ?? q.quarter)).length;
    const across = all.filter((t) => t.acrossMissing);
    // Those a quarter more would put in the next bin of the map's colours.
    const low = across.filter((t) => tenureOf(t.quarters) !== tenureOf(t.quarters + 1)).length;
    const shared = [...new Set(all.filter((t) => t.also.length > 0).map((t) => t.name))];
    const most = all.toSorted((a, b) => b.also.length - a.also.length)[0];
    return [
      `Quarters named counts the quarters up to ${formatQuarter(q.quarter)} for which the same firm named exactly the same client name, in a row or not; "also named by" matches the name as typed too. ${formatQuarter(MISSING_QUARTER)} was not published, so no pair can count it: for ${formatCount(across.length)} of the declarations the pair was named for both ${formatQuarter(MISSING_QUARTER - 1)} and ${formatQuarter(MISSING_QUARTER + 1)}, so its count is very likely one short${low === 0 ? "" : `, and ${formatCount(low)} of them fall one colour low on the map`}.`,
      `The quarter in full is ${plural(q.returns, "return")}: ${formatCount(q.lists.length)} that name clients and ${formatCount(q.nil.length)} nil. ${plural(funded.length, "declaration")} carry a "Funded by" text, on ${formatCount(new Set(funded.map((t) => t.firm)).size)} firms' returns. ${formatCount(previous)} were also on the firm's ${formatQuarter(q.quarter - 1)} return and ${formatCount(all.length - previous)} were not.`,
      `${formatPercentWhole(first.length / all.length)} of the declarations are first-time${
        then === undefined || between.length === 0
          ? ""
          : `: in the ${plural(between.length, "quarter")} before, ${formatPercentWhole(Math.min(...between))} to ${formatPercentWhole(Math.max(...between))} were, and ${formatPercentWhole(share(then))} in ${formatQuarter(after)}, the quarter after the election campaign (election days ${typedIn(ELECTIONS)})`
      }. ${formatCount(starting.length)} of the ${formatCount(first.length)} are on the first return with clients of ${plural(new Set(starting.map((t) => t.firm)).size, "firm")}.`,
      `${
        longest === undefined
          ? ""
          : `The longest-standing pair is ${longest.name} on the return of ${longest.firm.short}, ${plural(longest.quarters, "quarter")}${
              longest.quarters === published
                ? `, every published quarter since ${formatQuarter(longest.first)}`
                : ""
            }${
              next === undefined
                ? ""
                : `; then ${next.name} on the return of ${next.firm.short}, ${formatCount(next.quarters)}`
            }.`
      }${
        most === undefined || most.also.length === 0
          ? ""
          : ` ${plural(shared.length, "name")} are on two or more firms' returns, ${most.name} on ${formatCount(most.also.length + 1)}.`
      }`,
    ];
  }
</script>

<Frame
  position={3}
  title="One quarter in full: every client name on a return for the latest quarter"
  finding={(q: Quarter) =>
    `One quarter in full: for ${formatQuarter(q.quarter)}, ${plural(q.lists.length, "firm")} named clients ${formatCount(q.declarations)} times, ${formatCount(q.split[0] ?? 0)} for the first time`}
  deck={(q: Quarter) =>
    `Every client name on a return for ${formatQuarter(q.quarter)} (${formatCount(q.names)} different names): a tile is one name on one firm's return, a box is a firm, and a darker tile has been named by that firm for longer.`}
  {load}
  what="declarations for the latest quarter"
  height="640px"
  note={(q: Quarter) =>
    `Area counts names, not lobbying or money. A respelt name counts as new: with spellings folded as in chart 5, ${formatCount(q.lists.flatMap((l) => l.tiles).filter((t) => t.firstFolded).length)} are first-time, not ${formatCount(q.split[0] ?? 0)}.`}
>
  {#snippet children(quarter: Quarter)}<Chart {quarter} />{/snippet}
  {#snippet table(quarter: Quarter)}
    <TableView summary={plural(quarter.declarations, "declaration")} caption={words(quarter)}>
      <thead>
        <tr>
          <!-- Room for a name on one line; the text of "Funded by", on few rows, takes what is left. -->
          <th class="min-w-48">Firm</th>
          <th class="min-w-80 text-left">Client name</th>
          <th>Quarters named</th>
          <th>First named</th>
          <th class="text-left">Also named by</th>
          <th class="text-left">Funded by</th>
        </tr>
      </thead>
      <tbody>
        {#each quarter.lists as list (list.firm.id)}
          {#each list.tiles as tile, i (i)}
            <tr>
              <td>{list.firm.short}</td>
              <td class="text-left">{tile.name}</td>
              <td>{formatCount(tile.quarters)}</td>
              <td>{formatQuarter(tile.first)}</td>
              <td class="text-left">{tile.also.map((f) => f.short).join(", ")}</td>
              <td class="text-left">{tile.fundedBy}</td>
            </tr>
          {/each}
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
