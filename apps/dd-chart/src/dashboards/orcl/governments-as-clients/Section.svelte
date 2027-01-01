<script lang="ts">
  // The register read for its purpose, who hired whom, for the one kind of client a reader can pick
  // out by name: governments.
  import { SURVIVORSHIP_POINTER } from "../data";
  import { formatCount, formatQuarter, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadGovernments, type Governments } from "./load";

  const load = loadGovernments();
</script>

<Frame
  position={8}
  title="Governments named as clients of UK lobbying firms"
  finding={({ rows }: Governments) =>
    `At least ${formatCount(rows.length)} governments have been named as clients of UK lobbying firms, ${formatCount(rows.filter((g) => g.group === "Foreign").length)} of them foreign`}
  deck="A dot is a quarter in which a firm's return names the government; a line joins one firm's quarters, dashed over gaps of a year or more."
  {load}
  what="returns naming a government"
  height="520px"
  note={({ rows }: Governments) =>
    `Client names are free text read by hand, so ${formatCount(rows.length)} is a floor. Early years are thin partly because ${SURVIVORSHIP_POINTER}.`}
>
  {#snippet children(governments: Governments)}
    <Chart {governments} />
  {/snippet}
  {#snippet table({ rows }: Governments)}
    <TableView
      summary={plural(
        rows.reduce((sum, g) => sum + g.declared.length, 0),
        "declaration",
      )}
      caption={[
        "Counted: national, territorial or devolved governments, their ministries, parliaments, embassies and high commissions. Not counted: state agencies and state-owned bodies, UK councils, and names that only sound official (Ministry of Sound, Qatar Airways).",
        "Read by hand from every client name on 30 Dec 2026. A name is matched whole, so a new spelling is missed. “Cayman Islands” and “British Virgin Islands” alone are read as the governments; “Iceland” alone is not.",
        "Libya is one row for two rival bodies, the House of Representatives and the Government of National Unity. In doubt: a name on a list that reads as sponsors, not clients.",
      ]}
    >
      <thead>
        <tr>
          <th>Government</th>
          <th class="text-left">Name as typed</th>
          <th class="text-left">Firm</th>
          <th>Quarter</th>
        </tr>
      </thead>
      <tbody>
        {#each rows as g (g.name)}
          {#each g.declared as d, i (i)}
            <tr class="align-top">
              <td class="whitespace-nowrap">{g.name}</td>
              <td class="text-left">{d.typed}{d.doubt ? " (in doubt)" : ""}</td>
              <td class="text-left">{d.span.short}</td>
              <td class="whitespace-nowrap">{formatQuarter(d.quarter)}</td>
            </tr>
          {/each}
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
