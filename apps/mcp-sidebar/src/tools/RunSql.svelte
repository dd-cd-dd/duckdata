<script lang="ts">
  // The query, the note the model read, and the rows it was given, each cell the text the model
  // read: names over types in a sticky header, numbers right, NULL greyed apart from the string
  // 'NULL'. Never more than run_sql kept (1,000 rows, 90,000 characters), and a cell keeps to one
  // line, so the table stays light.
  import { cells, type Table } from "./run_sql";

  let { args, shown }: { args: { sql: string }; shown: Table } = $props();

  const NUMERIC = /^(U?(TINY|SMALL|BIG|HUGE)?INT(EGER)?|FLOAT|DOUBLE|DECIMAL)$/;
  const right = $derived(shown.columns.map(({ type }) => NUMERIC.test(type)));
  const rows = $derived(cells(shown));
</script>

<div class="view">
  <pre class="sql">{args.sql}</pre>
  <p class="note">{shown.note}</p>
  {#if shown.columns.length > 0}
    <div class="rows">
      <table class="mono">
        <thead>
          <tr>
            {#each shown.columns as { name, type }, j (j)}
              <th class:right={right[j]}>{name}<small class="muted">{type}</small></th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each rows as row, i (i)}
            <tr>
              {#each row as cell, j (j)}
                <td class:right={right[j]} class:null={cell === "NULL"} title={cell}>{cell}</td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
</div>

<style>
  .view {
    height: 100%;
    display: flex;
    flex-direction: column;
  }
  .sql {
    flex: none;
    max-height: 8em;
    overflow: auto;
    padding: 6px 8px;
    border-radius: 4px;
    background: var(--color-background-secondary, color-mix(in srgb, GrayText 10%, transparent));
  }
  .note {
    margin: 6px 0;
  }
  .rows {
    flex: 0 1 auto;
    min-height: 0;
    overflow: auto;
    border: 1px solid var(--line);
    border-radius: 4px;
  }
  table {
    border-collapse: collapse;
  }
  th,
  td {
    padding: 2px 8px;
    max-width: 24em;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    text-align: left;
    border-bottom: 1px solid
      var(--color-border-secondary, color-mix(in srgb, GrayText 15%, transparent));
  }
  th {
    position: sticky;
    top: 0;
    background: var(--color-background-primary, Canvas);
    font-weight: 600;
  }
  small {
    display: block;
    font-weight: 400;
  }
  .right {
    text-align: right;
  }
  .null {
    color: var(--color-text-tertiary, GrayText);
    font-style: italic;
  }
</style>
