<script lang="ts">
  // Every table the call selected, each folded to a line when there are many, and its columns as a
  // table: name, type, NOT NULL, comment, with a STRUCT's fields indented under it.
  import { count, counted, ONE_ANSWER } from "../../answer";
  import type { Field, Fit, Listing } from "./columns";

  let { shown }: { shown: { listing: Listing; fit: Fit } } = $props();
  const { tables, unmatched } = $derived(shown.listing);
  const { full, listed } = $derived(shown.fit);
</script>

{#snippet fieldRows(fields: readonly Field[], depth: number)}
  {#each fields as field (field.name)}
    <tr class="field">
      <td style:padding-left="{depth * 1.25 + 0.25}em"><code>{field.name}</code></td>
      <td><code>{field.head}</code></td>
      <td></td>
      <td></td>
    </tr>
    {@render fieldRows(field.fields, depth + 1)}
  {/each}
{/snippet}

{#each unmatched as line, i (i)}
  <p class="note">{line}</p>
{/each}
{#if listed < tables.length}
  <p class="note">
    To fit in {ONE_ANSWER}, Claude was given {listed === 0
      ? "part of the first"
      : `the first ${count(listed)}`} of these {count(tables.length)} tables{full < listed
      ? `, ${count(full)} of them with their comments`
      : ""}.
  </p>
{:else if full < tables.length}
  <p class="note">
    To fit in {ONE_ANSWER}, Claude was given the last {counted(tables.length - full, "table")} here without
    column comments, and with the table comment's first line only.
  </p>
{/if}
{#each tables as table (table.path)}
  <details open={tables.length <= 3}>
    <summary>
      <code class="path">{table.path}</code>
      <span class="count">
        {counted(table.rows, "row")} · {table.columns.length === table.width
          ? ""
          : `${String(table.columns.length)} of `}{counted(table.width, "column")}
      </span>
      {#if table.comment[0] !== undefined}<span class="title">{table.comment[0]}</span>{/if}
    </summary>
    {#if table.comment.length > 1}
      <ul class="comment">
        {#each table.comment.slice(1) as line, i (i)}<li>{line}</li>{/each}
      </ul>
    {/if}
    <table>
      <thead>
        <tr><th>Column</th><th>Type</th><th>Null</th><th>Comment</th></tr>
      </thead>
      <tbody>
        {#each table.columns as column (column.name)}
          <tr>
            <td><code>{column.name}</code></td>
            <td><code>{column.type.head}</code></td>
            <td class="null">{column.notNull ? "not null" : ""}</td>
            <td>{column.comment.join("\n")}</td>
          </tr>
          {@render fieldRows(column.type.fields, 1)}
        {/each}
      </tbody>
    </table>
  </details>
{/each}

<style>
  .note {
    color: GrayText;
  }
  details {
    border-top: 1px solid color-mix(in srgb, CanvasText 15%, transparent);
    padding: 6px 0;
  }
  summary {
    cursor: pointer;
    display: flex;
    flex-wrap: wrap;
    gap: 4px 12px;
    align-items: baseline;
  }
  summary::before {
    content: "▸";
    color: GrayText;
  }
  details[open] > summary::before {
    content: "▾";
  }
  .path {
    font-weight: 600;
  }
  .count,
  .null {
    color: GrayText;
    white-space: nowrap;
  }
  .title {
    flex-basis: 100%;
    padding-left: 1.4em;
  }
  .comment {
    margin: 4px 0 8px 1.1em;
    padding-left: 1em;
    color: GrayText;
  }
  table {
    border-collapse: collapse;
    width: 100%;
    margin-top: 6px;
    font-size: 13px;
  }
  th {
    text-align: left;
    font-weight: 600;
    position: sticky;
    top: 0;
    background: Canvas;
  }
  th,
  td {
    padding: 2px 8px 2px 4px;
    vertical-align: top;
  }
  td:last-child {
    white-space: pre-line;
  }
  tbody tr:nth-child(even) {
    background: color-mix(in srgb, CanvasText 4%, transparent);
  }
  .field code {
    color: GrayText;
  }
</style>
