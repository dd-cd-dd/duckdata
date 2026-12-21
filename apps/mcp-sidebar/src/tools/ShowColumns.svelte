<script lang="ts">
  // The tables the model was given, as show_tables draws tables: each a branch (path, rows,
  // columns, its comment's first line), its columns the leaves (name, type, NOT NULL, comment).
  // The first table starts open, and every one when there are three or fewer. The notes are the
  // answer's own, word for word, a Next call kept to one line.
  import type { Shown } from "./show_columns";

  let { args, shown }: { args: { tables: string[]; columns: string[] }; shown: Shown } = $props();
  const en = (n: number): string => n.toLocaleString("en-US");
  const globs = $derived(args.columns.join(" "));
</script>

<p class="prompt">show_columns {args.tables.join(" ")}{globs === "*" ? "" : `  ${globs}`}</p>
{#each shown.notes.flatMap((note) => note.split("\n")) as line, i (i)}
  <p class={["note", line.startsWith("Next: ") && "next"]} title={line}>{line}</p>
{/each}
<ul class="tree">
  {#each shown.tables as table, i (table.path)}
    {@const [first, ...rest] = table.comment}
    <li>
      <details open={shown.tables.length <= 3 || i === 0}>
        <summary title={table.path}>
          <code>{table.path}</code>
          <span class="muted"
            >{en(table.rows)} rows · {table.columns.length === table.column_count
              ? ""
              : `${en(table.columns.length)} of `}{en(table.column_count)} columns</span
          >
          {#if first !== undefined}{first}{/if}
        </summary>
        {#each rest as line, j (j)}<p class="muted">{line}</p>{/each}
        <ul>
          {#each table.columns as column (column.name)}
            <li>
              <code>{column.name}</code>
              <code class="muted">{column.type}{column.not_null ? " NOT NULL" : ""}</code>
              {#each column.comment as line, j (j)}<p>{line}</p>{/each}
            </li>
          {/each}
        </ul>
      </details>
    </li>
  {/each}
</ul>

<style>
  details p {
    margin: 0 0 0 16px;
  }
</style>
