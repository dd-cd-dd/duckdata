<script lang="ts">
  // What became of the query (the Shell shows the query itself), and the rows the agent was
  // given, as a table the user can scroll. Numbers are aligned right by their DuckDB type; NULL is drawn apart from text.
  import type { Shown } from "./view";

  let { shown }: { shown: Shown } = $props();
  const NUMERIC = /^(?:U?(?:TINY|SMALL|BIG|HUGE)?INT(?:EGER)?|DECIMAL.*|DOUBLE|FLOAT|REAL)$/;
  const numeric = $derived(shown.columns.map(({ type }) => NUMERIC.test(type)));
</script>

{#if shown.note !== ""}<p>{shown.note}</p>{/if}
{#if shown.columns.length > 0}
  <div class="rows">
    <table>
      <thead>
        <tr>
          {#each shown.columns as column, i (i)}
            <th class:numeric={numeric[i]}>{column.name}<small>{column.type}</small></th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each shown.rows as row, r (r)}
          <tr>
            {#each row as value, i (i)}
              <td class:numeric={numeric[i]} class:null={value === null}>{value ?? "NULL"}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
{/if}

<style>
  .rows {
    max-height: 480px;
    overflow: auto;
  }
  table {
    border-collapse: collapse;
    font-variant-numeric: tabular-nums;
  }
  th,
  td {
    padding: 2px 8px;
    text-align: left;
    vertical-align: top;
    white-space: pre;
    border-bottom: 1px solid color-mix(in srgb, CanvasText 12%, Canvas);
  }
  th {
    position: sticky;
    top: 0;
    background: Canvas;
  }
  th small {
    display: block;
    font-weight: normal;
    color: GrayText;
  }
  .numeric {
    text-align: right;
  }
  .null {
    color: GrayText;
  }
</style>
