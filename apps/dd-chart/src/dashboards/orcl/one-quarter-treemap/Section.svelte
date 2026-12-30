<script lang="ts">
  // One quarter of the register, whole. Every number in the words around the map is counted from
  // the rows read, as returns are amended in place, so the words wait for the read.
  import { LAST_QUARTER, quarterYear } from "../data";
  import { formatCount, formatDay, formatShare, plural } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { share, type Grouping } from "./layout";
  import { AREAS, LONDON_AREAS, loadQuarter, type Quarter } from "./load";

  const load = loadQuarter(LAST_QUARTER);
  let quarter = $state.raw<Quarter>();
  load.then(
    (read) => {
      quarter = read;
    },
    () => undefined,
  );
  let grouping = $state<Grouping>("none");

  const SPANS = ["January to March", "April to June", "July to September", "October to December"];
  /** A quarter by its months in full: "July to September 2026". */
  const months = (q: number): string => `${SPANS[q % 4] ?? ""} ${String(quarterYear(q))}`;

  const title = $derived(
    quarter === undefined
      ? `One quarter in full: every client name declared for ${months(LAST_QUARTER)}`
      : `One quarter in full: ${plural(quarter.firms.length, "firm")} declared ${plural(quarter.names, "client name")} for ${months(quarter.quarter)}, and ten firms hold ${formatShare(quarter.top.names, quarter.names)} of them`,
  );
  const deck = $derived(
    `Every client name on the returns for that quarter, a tile each, inside the box of the firm that declared it; a name means the firm lobbied for it or was paid to, and ${
      quarter === undefined
        ? "a tile cannot say how much lobbying or money stands behind it"
        : `the ${formatCount(quarter.names)} tiles (${formatCount(quarter.distinct)} different spellings) cannot say how much lobbying or money stands behind any of them`
    }.`,
  );
  /** What the reader needs to read the map right, in the quarter's own counts. */
  function caveat(q: Quarter): string {
    const { top } = q;
    const members = q.firms.find((f) => f.members && f.top);
    return [
      "Client names are free text. Two returns count as naming the same client when the names differ at most in case and in a closing Limited, Ltd, plc or LLP; a firm that writes BT Group where another writes BT is not matched, so more names are shared than are marked.",
      ...(members === undefined
        ? []
        : [
            `${members.short}'s ${formatCount(members.tiles.length)} are counted in the ${formatShare(top.names, q.names)}: without it the ten longest lists hold ${formatShare(top.others.top, top.others.names)} (${formatCount(top.others.top)} of ${formatCount(top.others.names)}).`,
          ]),
      ...(top.tied === 0
        ? []
        : [
            `${top.tied === 1 ? "One more firm has" : `${formatCount(top.tied)} more firms have`} a list as long as the tenth, ${plural(top.last, "name")}: the outline takes the first by name.`,
          ]),
      "A firm is a register entry, not a corporate group.",
      `A London address is a postcode in ${LONDON_AREAS.slice(0, -1).join(", ")} or ${LONDON_AREAS.at(-1) ?? ""}, so outer London postcodes such as KT, TW, HA, EN and SM count as elsewhere, whatever town is typed; it is a company's registered office or a partnership's main office, which can be an accountant's, and does not say where the lobbying is done or where the clients are.`,
      `One quarter only, as the register showed its returns on ${formatDay(q.asAt)}: they are amended in place.`,
    ].join(" ");
  }
  /** Every tile as a row, by name: the map's smallest marks, for a reader who cannot point at them. */
  const names = (q: Quarter) =>
    q.firms
      .flatMap((firm) => firm.tiles.map((tile) => ({ firm, tile })))
      .toSorted((a, b) => a.tile.key.localeCompare(b.tile.key) || a.firm.longer - b.firm.longer);
</script>

<Frame {title} {deck} {load} what="the returns for the quarter" height="760px">
  {#snippet controls()}
    <RadioGroup
      label="Group firms"
      options={[
        { value: "none", label: "not at all" },
        { value: "area", label: "London or elsewhere" },
      ]}
      bind:value={grouping}
    />
  {/snippet}
  {#snippet children(quarter: Quarter)}
    <Chart {quarter} {grouping} />
    <p class="max-w-4xl text-xs text-secondary">{caveat(quarter)}</p>
  {/snippet}
  {#snippet table(quarter: Quarter)}
    <TableView
      summary="{formatCount(quarter.firms.length)} firms that named clients, {formatCount(
        quarter.nil.length,
      )} that filed nil"
    >
      <thead>
        <tr>
          <th>Firm</th>
          <th>Client names</th>
          <th>Share</th>
          <th>Running share</th>
          <th>On another firm's return too</th>
          <th class="text-left">Town, as typed</th>
          <th class="text-left">Postcode district</th>
          <th class="text-left">Counted as</th>
        </tr>
      </thead>
      <tbody>
        {#each [...quarter.firms, ...quarter.nil] as firm (firm.id)}
          <tr>
            <td>{firm.name}</td>
            {#if firm.tiles.length > 0}
              <td>{formatCount(firm.tiles.length)}</td>
              <td>{share(firm.tiles.length, quarter.names)}</td>
              <td>{share(firm.running, quarter.names)}</td>
              <td>{formatCount(firm.shared)}</td>
            {:else}
              <td>nil</td>
              <td colspan="3"></td>
            {/if}
            <td class="text-left">{firm.town}</td>
            <td class="text-left">{firm.district}</td>
            <td class="text-left">{AREAS[firm.area].short}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
    <TableView
      summary="{formatCount(quarter.names)} client names, each with the firm that declared it"
    >
      <thead>
        <tr>
          <th>Client name, as spelt</th>
          <th class="text-left">On the return of</th>
          <th>Firms naming it</th>
          <th class="text-left">Funded by, where the page says</th>
        </tr>
      </thead>
      <tbody>
        {#each names(quarter) as { firm, tile }, i (i)}
          <tr>
            <td>{tile.name}</td>
            <td class="text-left">{firm.name}</td>
            <td>{formatCount(tile.firms)}</td>
            <td class="text-left">{tile.fundedBy}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
