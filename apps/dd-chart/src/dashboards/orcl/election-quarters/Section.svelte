<script lang="ts">
  // The one chart of change, not level: each quarter against the one before among the same firms,
  // with the general elections marked.
  import { ELECTIONS, quarterYear } from "../data";
  import {
    capital,
    formatCount,
    formatPercentWhole,
    formatQuarter,
    formatSigned,
    inWords,
    listed,
    typedIn,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadChanges, type Changes } from "./load";

  /** The campaigns measured like every other quarter, and how many of them fell. */
  const finding = ({ elections }: Changes): string => {
    const campaigns = elections.map((e) => e.campaign).filter((c) => !c.fromFirst);
    const falls = campaigns.map((c) => -c.change).filter((fall) => fall > 0);
    const which =
      falls.length === campaigns.length ? "the last" : `${inWords(falls.length)} of the last`;
    return `In ${which} ${inWords(campaigns.length)} election campaign quarters the same firms named ${formatPercentWhole(Math.min(...falls))} to ${formatPercentWhole(Math.max(...falls))} fewer clients`;
  };
  const note = ({ elections }: Changes): string =>
    `The link is one of timing: a return carries no dates or subjects, so the data cannot say why. Each rise is at least partly rebound: after the elections of ${listed(elections.map((e) => String(quarterYear(e.campaign.quarter))))} the same firms stood at ${listed(elections.map((e) => formatPercentWhole(e.campaign.level)))} of their level before the campaign.`;
</script>

<Frame
  position={7}
  title="Clients named in election quarters, by the same firms from one quarter to the next"
  {finding}
  deck="Change in clients named from one quarter to the next among firms with a return in both; Policy Connect and each firm's first return left out."
  load={loadChanges()}
  what="quarters to compare"
  height="360px"
  {note}
>
  {#snippet children(model: Changes)}
    <Chart {model} />
  {/snippet}
  {#snippet table({ changes }: Changes)}
    <TableView
      summary="{formatCount(changes.length)} quarters"
      caption={[
        "Each firm's distinct client names are set against its own count the quarter before, and both are summed over the firms compared. Three misdated lists of 2015 Q4 are left out too. In 2015 Q2 every earlier return was a firm's first, so that change is measured from first returns.",
        `Polling days are ${typedIn(ELECTIONS)}, not read from the register. The campaign quarter is the one most of the campaign fell in.`,
      ]}
    >
      <thead>
        <tr>
          <th>Quarter</th>
          <th>Change</th>
          <th>Clients before</th>
          <th>Now</th>
          <th>Firms compared</th>
          <th class="text-left">Election</th>
        </tr>
      </thead>
      <tbody>
        {#each changes as c (c.quarter)}
          <tr>
            <td class="whitespace-nowrap">{formatQuarter(c.quarter)}</td>
            <td>{formatSigned(c.change * 100, 1)}%</td>
            <td>{formatCount(c.before)}</td>
            <td>{formatCount(c.now)}</td>
            <td>{formatCount(c.firms)}</td>
            <td class="text-left">{c.role === "other" ? "" : capital(c.role)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
