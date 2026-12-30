<script lang="ts">
  // Who the clients are, for the one kind of client a reader can pick out by name: governments. The
  // title, deck and note are written from what the chart draws (words.ts).
  import { formatQuarter, formatQuarters, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { KINDS, loadClients, type Clients } from "./load";
  import { deck, formerly, note, title, unreturnedText } from "./words";

  const load = loadClients();
  /** The data once read, for the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Clients>();
  void load.then(
    (clients) => (read = clients),
    () => undefined,
  );
</script>

<Frame
  title={title(read)}
  deck={deck(read)}
  {load}
  what="returns naming a government"
  height="854px"
  note={note(read)}
>
  {#snippet children(clients: Clients)}
    <Chart {clients} />
  {/snippet}
  {#snippet table(clients: Clients)}
    {@const drawn = [...clients.governments, ...clients.offReturns]}
    <TableView summary={plural(clients.marks.length, "client row")}>
      <thead>
        <tr class="align-bottom">
          <th>Government</th>
          <th class="text-left">Quarter</th>
          <th class="text-left">Firm, as named today</th>
          <th class="text-left">Client, as the return types it</th>
          <th>Clients on<br />that return</th>
        </tr>
      </thead>
      <tbody>
        {#each clients.marks as m, i (i)}
          {@const g = clients.governments[m.row]}
          <tr class="align-top">
            <td class="whitespace-nowrap">{g?.name}</td>
            <td class="text-left whitespace-nowrap">{formatQuarter(m.quarter)}</td>
            <td class="text-left">
              {m.firm}{#each g?.spans[m.span]?.formerly ?? [] as f (f.name)}
                <span class="ml-1 text-secondary">({formerly(f)})</span>
              {/each}
            </td>
            <td class="text-left">{m.listed}{m.doubt ? " (in doubt)" : ""}</td>
            <td>{m.among}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
    <TableView summary={plural(clients.governments.length, "government")}>
      <thead>
        <tr class="align-bottom">
          <th>Government</th>
          <th class="text-left">Kind</th>
          <th>Quarters<br />named</th>
          <th>First</th>
          <th>Last</th>
          <th class="text-left">Firms, with the quarters each names it</th>
          <th class="text-left">Typed as</th>
        </tr>
      </thead>
      <tbody>
        {#each clients.governments as g (g.name)}
          <tr class="align-top">
            <td class="whitespace-nowrap">{g.name}</td>
            <td class="text-left">{KINDS[g.kind].one}</td>
            <td>{g.quarters}</td>
            <td class="whitespace-nowrap">{formatQuarter(g.first)}</td>
            <td class="whitespace-nowrap">{formatQuarter(g.last)}</td>
            <td class="text-left">
              {#each g.spans as span (span.id)}
                <div>
                  {span.firm}: {plural(span.on.length, "quarter")}, {formatQuarters(
                    span.first,
                    span.last,
                  )}
                </div>
              {/each}
            </td>
            <td class="text-left">
              {#each g.names as name (name)}
                <div>{name}</div>
              {/each}
              {#if g.gloss !== ""}
                <div class="text-secondary">{g.gloss}</div>
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </TableView>
    {#if clients.unreturned.length > 0}
      <TableView
        summary="{plural(clients.unreturned.length, 'declaration')} on no return: the rings"
      >
        <thead>
          <tr>
            <th>Government</th>
            <th class="text-left">Quarter</th>
            <th class="text-left">Client, as typed</th>
            <th class="text-left">Where it is held, and why no return shows it</th>
          </tr>
        </thead>
        <tbody>
          {#each clients.unreturned as u, i (i)}
            <tr class="align-top">
              <td class="whitespace-nowrap">{drawn[u.row]?.name}</td>
              <td class="text-left whitespace-nowrap">{formatQuarter(u.quarter)}</td>
              <td class="text-left">{u.listed}</td>
              <td class="text-left first-letter:uppercase">{unreturnedText(u)}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Frame>
