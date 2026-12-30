<script lang="ts">
  import { OUTCOMES, STATUSES, quarterYear } from "../data";
  import { formatCount, formatDay, formatQuarter, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { STACK, STATED, loadGrid, ordered, type Grid, type Order } from "./load";

  const load = loadGrid();
  let order = $state<Order>("first");

  // Every count in the words is one of STATED, which loadGrid holds the lake to.
  const firms = formatCount(STATED.firms);
  const title = `Every return the register still shows: ${firms} firms over ${formatCount(STATED.quarters)} quarters, one quarter missing, and no firm's row ends before late ${String(quarterYear(STATED.earliestEnd))}`;
  const deck = `What each firm's quarterly return says, a row a firm and a column a quarter from ${formatQuarter(STATED.from)} to ${formatQuarter(STATED.to)}, under the number of firms filing; it holds only the firms whose profile the register still shows, not every firm that was ever on it.`;
  const note = [
    `Every firm that left before ${formatDay(STATED.earliestCeased)} is gone with all its returns, so the early columns are too thin (${formatCount(STATED.official.here)} firms here for ${formatQuarter(STATED.official.quarter)}, against an official ${formatCount(STATED.official.registrants)} at 31 March ${String(quarterYear(STATED.official.quarter))}), the older steps of the staircase are short of the firms that have left since, and the unbroken right-hand edge of the old rows is an artefact, not loyalty.`,
    `A firm's first return is for the quarter before it registered in ${formatCount(STATED.firstBefore)} of the ${firms} rows and says nil in ${formatCount(STATED.firstNil)}, against ${String(STATED.laterNil)}% of later returns: the orange leading edge of the staircase is the form, not idleness, and ${formatQuarter(STATED.from)} is such a quarter, before the duty began on 1 April 2015, not a full quarter of the register.`,
    "An empty cell does not say why: off the register, late, unpaid or unpublished. Nil means that no communication met the legal definition of consultant lobbying, not that the firm had no clients. Returns are shown as they stand today, under each firm's name of today; colour says whether clients were named, not how much lobbying was done.",
  ].join(" ");
</script>

<Frame {title} {deck} {load} what="returns by firm and quarter" height="790px" {note}>
  {#snippet controls()}
    <RadioGroup
      label="Sort rows by"
      options={[
        { value: "first", label: "first return" },
        { value: "nil", label: "share of nil returns" },
      ]}
      bind:value={order}
    />
  {/snippet}
  {#snippet children(grid: Grid)}
    <Chart {grid} {order} />
  {/snippet}
  {#snippet table(grid: Grid)}
    <TableView summary="{grid.firms.length} firms">
      <thead>
        <tr>
          <th>Firm</th>
          <th class="text-left">Status</th>
          <th>First return</th>
          <th>Last return</th>
          <th>Quarters filed</th>
          <th>Named clients</th>
          <th>Nil</th>
          <th>Blank</th>
          <th>Nil share</th>
        </tr>
      </thead>
      <tbody>
        {#each ordered(grid.firms, order) as firm (firm.id)}
          <tr>
            <td>{firm.name}</td>
            <td class="text-left">{STATUSES[firm.status]}</td>
            <td>{formatQuarter(firm.first)}</td>
            <td>{formatQuarter(firm.last)}</td>
            <td>{formatCount(firm.filed)}</td>
            <td>{formatCount(firm.withClients)}</td>
            <td>{formatCount(firm.nil)}</td>
            <td>{formatCount(firm.filed - firm.withClients - firm.nil)}</td>
            <td>{formatShare(firm.nil, firm.filed)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
    <TableView summary="{grid.columns.length} quarters, the firms filing in each">
      <thead>
        <tr>
          <th>Quarter</th>
          <th>Firms filing</th>
          {#each STACK as outcome (outcome)}
            <th>{OUTCOMES[outcome].label}</th>
          {/each}
          <th>Nil share</th>
          <th>First returns</th>
          <th>Official register, 31 March</th>
        </tr>
      </thead>
      <tbody>
        {#each grid.columns as c (c.quarter)}
          {@const registrants = grid.officials.get(c.quarter)}
          <tr>
            <td>{formatQuarter(c.quarter)}</td>
            {#if c.missing}
              <td colspan={STACK.length + 3} class="text-secondary">not published</td>
            {:else}
              <td>{formatCount(c.total)}</td>
              {#each STACK as outcome (outcome)}
                <td>{formatCount(c.counts[outcome])}</td>
              {/each}
              <td>{formatShare(c.counts.nil, c.total)}</td>
              <td>{formatCount(c.first)}</td>
            {/if}
            <td>{registrants === undefined ? "" : formatCount(registrants)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
