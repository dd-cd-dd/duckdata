<script lang="ts">
  // What each of the thirteen tables can speak for: ten sources on one axis of quarters, with the
  // files that are listed but cannot be read, and under them what no table holds.
  import { formatCount, formatQuarter } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadCoverage, type Coverage } from "./load";
  import { STATE_WORDS, sources } from "./rows";
  import { deck, note, title } from "./words";

  const load = loadCoverage();
  /** The coverage once read, for the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Coverage>();
  void load.then(
    (coverage) => (read = coverage),
    () => undefined,
  );
  /** A count, or a dash where the source has no row for the quarter. */
  const count = (n: number): string => (n > 0 ? formatCount(n) : "–");
</script>

<Frame
  title={title(read)}
  deck={deck(read)}
  {load}
  what="what each table holds"
  height="740px"
  note={note(read)}
>
  {#snippet children(coverage: Coverage)}
    <Chart {coverage} />
  {/snippet}
  {#snippet table(coverage: Coverage)}
    {@const dated = sources(coverage)
      .filter((source) => source.shape !== "cell")
      .flatMap((source) => source.marks.map((mark) => ({ source, mark })))}
    <TableView summary="{coverage.quarters.length} quarters, a column for each quarterly source">
      <thead>
        <tr>
          <th>Quarter</th>
          <th>Firms with a return</th>
          <th>Client rows on returns</th>
          <th>Client-page rows</th>
          <th class="text-left">Quarterly file</th>
          <th>Firms in the file</th>
          <th>Client rows of the file</th>
          <th>Of them on the firm's return for the quarter</th>
          <th>On its return for the quarter before</th>
          <th>Profiles registered</th>
          <th>Profiles ceased</th>
        </tr>
      </thead>
      <tbody>
        {#each coverage.quarters as q (q.quarter)}
          <tr>
            <td>{formatQuarter(q.quarter)}</td>
            <td>{count(q.firmsFiling)}</td>
            <td>{count(q.clientRows)}</td>
            <td>{count(q.clientPageRows)}</td>
            <td class="text-left">{q.file === "none" ? "–" : STATE_WORDS[q.file]}</td>
            <td>{count(q.fileFirms)}</td>
            <td>{count(q.fileRows)}</td>
            <td>{q.fileRows > 0 ? formatCount(q.fileOwn) : "–"}</td>
            <td>{q.fileRows > 0 ? formatCount(q.filePrevious) : "–"}</td>
            <td>{count(q.registered)}</td>
            <td>{count(q.ceased)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
    <TableView summary="{dated.length} files, counts and penalties that carry their own date">
      <thead>
        <tr>
          <th>Source</th>
          <th class="text-left">File, year or day</th>
          <th class="text-left">State</th>
          <th class="text-left">What it holds</th>
        </tr>
      </thead>
      <tbody>
        {#each dated as { source, mark } (mark.key)}
          <tr>
            <td>{source.label}</td>
            <td class="text-left">{mark.when}</td>
            <td class="text-left whitespace-nowrap">{STATE_WORDS[mark.state]}</td>
            <td class="text-left">
              {[...mark.facts.map(([label, value]) => `${label}: ${value}`), ...mark.list].join(
                "; ",
              )}
              <span class="text-secondary">{mark.says}</span>
            </td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
