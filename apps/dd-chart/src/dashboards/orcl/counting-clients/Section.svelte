<script lang="ts">
  // What "a client" counts in the register: the declarations on the returns counted five ways on
  // one scale, with one company's spellings beside them.
  import { COLOUR, SURVIVORSHIP_POINTER } from "../data";
  import { capital, formatCount, formatQuarters, inWords, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadCounting, source, timesSmaller, type Counting } from "./load";

  const load = loadCounting();
  const spellings = (c: Counting): string => `${inWords(c.example.spellings.length)} spellings`;
</script>

<Frame
  position={5}
  title="How many clients? It depends on what is counted"
  finding={(c: Counting) =>
    `How many clients? From ${formatCount(c.namesLatest)} to ${formatCount(c.declarations)}, depending on what is counted`}
  deck={(c: Counting) =>
    `The clients named on returns from ${formatQuarters(c.first, c.last)}, counted five ways on one scale, beside the ${spellings(c)} of one company; Policy Connect included.`}
  {load}
  what="client names"
  height="360px"
  note="Folding spellings sets a floor on duplication: it cannot join a renamed client or a parent and its subsidiary. {capital(
    SURVIVORSHIP_POINTER,
  )}."
>
  {#snippet children({ counts, example }: Counting)}
    <div class="@container">
      <div class="grid grid-cols-1 gap-x-10 gap-y-7 @4xl:grid-cols-[minmax(0,64fr)_minmax(0,36fr)]">
        <Chart
          title="What is counted"
          unit="declarations, pairs or names, on one scale"
          bars={counts}
        />
        <!-- Alone on its row it stays about the width it has beside the other: its bars are of few declarations. -->
        <div class="max-w-md">
          <Chart
            title="{capital(inWords(example.spellings.length))} spellings, one company?"
            unit="declarations under each client name"
            bars={example.spellings.map((s) => ({
              name: `‘${s.name}’`,
              value: s.declarations,
              tip: [
                {
                  label: "Declarations",
                  value: formatCount(s.declarations),
                  colour: COLOUR.named,
                },
                { label: "Firms that declared it", value: formatCount(s.firms) },
                { label: "First and last", value: formatQuarters(s.first, s.last) },
              ],
            }))}
          />
          <p class="mark-label font-chart mt-2">
            {plural(example.all.declarations, "declaration")} from {source(example.all)}; folded,
            one name
          </p>
        </div>
      </div>
    </div>
  {/snippet}
  {#snippet table(c: Counting)}
    <TableView summary="{formatCount(c.counts.length)} rows and the {spellings(c)}">
      <thead>
        <tr>
          <th>What is counted</th>
          <th>Count</th>
          <th>Times smaller</th>
        </tr>
      </thead>
      <tbody>
        {#each c.counts as { name, gloss, value, copy } (name)}
          <tr class="align-top">
            <td>{name}: {gloss}</td>
            <td>{value === undefined ? "" : formatCount(value)}</td>
            <td>{value === undefined || copy ? "" : timesSmaller(value, c.declarations)}</td>
          </tr>
        {/each}
        {#each c.example.spellings as spelling (spelling.name)}
          <tr class="align-top">
            <td>Declarations under ‘{spelling.name}’: {source(spelling)}</td>
            <td>{formatCount(spelling.declarations)}</td>
            <td></td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
