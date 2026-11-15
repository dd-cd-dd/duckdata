<script lang="ts">
  // A stored result, PAGE_ROWS rows a page. Only the page on screen is in memory: each move reads
  // that page from browser storage, and the pager line says so while it does. The header says
  // where the result came from (FRESH or CACHED, its key and run, the SQL that produced it), and
  // the pager line sits right under it, above the table, so both stay on screen at any window
  // size. Every cell goes through columnCell, and is shown with its spaces kept and its control
  // characters spelled out.

  import { columnCell, columnsOf, textSegments } from "./cells";
  import { normalizeSql, PAGE_ROWS } from "./shared/protocol";
  import { firstCodeLine, splitStatements } from "./shared/sql";
  import { type DoneRunView, fmtCount, pageCount, resultsFooter } from "./status";

  interface Props {
    run: DoneRunView;
    /** The editor's current text, to say when it no longer matches this result's SQL. */
    editorText: string;
    /** The UI clock, for the time a page has been loading. */
    now: number;
    onPage: (page: number) => void;
  }
  const { run, editorText, now, onPage }: Props = $props();

  const SQL_SHOWN = 120;
  let showAllSql = $state(false);

  const m = $derived(run.m);
  const page = $derived(run.page);
  const pages = $derived(pageCount(m.rowsStored));
  /** Paging is off while a page loads, and for good once the stored result is gone. */
  const loading = $derived(
    page.s === "loading" || (page.s === "failed" && page.error.kind === "removed"),
  );
  /**
   * Only the last statement's result is shown, so the header previews that statement, from its
   * first line of code: a comment above it would hide the query that produced the rows.
   */
  const statements = $derived(splitStatements(m.sqlNormalized));
  const lastStatement = $derived(statements.at(-1) ?? m.sqlNormalized);
  const firstLine = $derived(firstCodeLine(lastStatement));
  const shownLine = $derived(
    firstLine.length > SQL_SHOWN ? `${firstLine.slice(0, SQL_SHOWN)}…` : firstLine,
  );
  const sqlCut = $derived(shownLine !== m.sqlNormalized);
  const editorChanged = $derived(normalizeSql(editorText) !== m.sqlNormalized);
</script>

<!-- Text with every space kept (the cells are white-space: pre) and control characters marked. -->
{#snippet shown(
  text: string,
)}{#each textSegments(text) as segment, index (index)}{#if segment.kind === "escape"}<span
        class="escape">{segment.text}</span
      >{:else}{segment.text}{/if}{/each}{/snippet}

<section class="results" aria-label="Result">
  <div class="head">
    <span class={["badge", run.source]}>{run.source === "fresh" ? "FRESH" : "CACHED"}</span>
    <span>key <code>{m.key.slice(0, 12)}</code></span>
    <span>· run <code>{m.runId}</code></span>
    <span class="sql"
      >· {statements.length > 1
        ? `SQL (last of ${fmtCount(statements.length)} statements, whose result is shown):`
        : "SQL:"} <code>{shownLine}</code></span
    >
    {#if sqlCut}
      <button
        type="button"
        class="link"
        aria-expanded={showAllSql}
        onclick={() => {
          showAllSql = !showAllSql;
        }}>{showAllSql ? "[hide]" : "[show all]"}</button
      >
    {/if}
    {#if editorChanged}
      <span class="changed">· editor changed since this run</span>
    {/if}
  </div>
  {#if sqlCut && showAllSql}
    <pre class="fullsql">{m.sqlNormalized}</pre>
  {/if}

  <div class="pager">
    <span role="status" id="results-footer">{resultsFooter(m, page, now)}</span>
    {#if pages > 1}
      <button
        type="button"
        disabled={loading || page.page === 0}
        onclick={() => {
          onPage(0);
        }}>First</button
      >
      <button
        type="button"
        disabled={loading || page.page === 0}
        onclick={() => {
          onPage(page.page - 1);
        }}>Prev</button
      >
      <button
        type="button"
        disabled={loading || page.page >= pages - 1}
        onclick={() => {
          onPage(page.page + 1);
        }}>Next</button
      >
      <button
        type="button"
        disabled={loading || page.page >= pages - 1}
        onclick={() => {
          onPage(pages - 1);
        }}>Last</button
      >
      <span class="hint" id="results-page">page {fmtCount(page.page + 1)} of {fmtCount(pages)}</span
      >
    {/if}
  </div>
  {#if page.s === "shown"}
    {@const columns = columnsOf(page.table)}
    {@const offset = page.page * PAGE_ROWS}
    {@const count = Math.max(0, Math.min(PAGE_ROWS, page.table.numRows - page.skip))}
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th class="rownum" scope="col">#</th>
            {#each columns as column, index (index)}
              <th scope="col">
                <div class="colname">{@render shown(column.name)}</div>
                <div class="coltype">{column.type}</div>
              </th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each { length: count }, row (row)}
            <tr>
              <td class="rownum">{fmtCount(offset + row + 1)}</td>
              {#each columns as column, index (index)}
                {@const cell = columnCell(column, page.skip + row)}
                <td class={cell.kind} title={cell.text}
                  >{#if cell.kind === "null"}<span class="nulltok">NULL</span>{:else}{@render shown(
                      cell.text,
                    )}{/if}</td
                >
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
</section>

<style>
  /* Its natural height (the table scrolls inside .scroll); a short window scrolls the work area,
     and the head and pager line, above the table, stay in view. */
  .results {
    flex: none;
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0.4rem;
  }
  .badge {
    font-weight: 700;
    padding: 0 0.4rem;
    border: 2px solid;
    border-radius: 3px;
    letter-spacing: 0.04em;
  }
  .badge.fresh {
    color: #155724;
    background: #e3f4e6;
  }
  .badge.cache {
    color: #6b4500;
    background: #fff3d6;
  }
  code,
  .fullsql,
  table {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }
  .sql {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .sql code {
    white-space: pre-wrap;
  }
  .changed {
    color: #8a3b00;
    font-weight: 600;
  }
  .link {
    font: inherit;
    border: none;
    background: none;
    padding: 0;
    color: #0b4fa8;
    cursor: pointer;
  }
  .fullsql {
    margin: 0;
    padding: 0.4rem 0.5rem;
    background: #f6f6f6;
    border: 1px solid #ddd;
    white-space: pre-wrap;
  }
  .scroll {
    overflow: auto;
    max-height: 60vh;
    border: 1px solid #ccc;
  }
  table {
    border-collapse: collapse;
    font-size: 12.5px;
  }
  th,
  td {
    padding: 0.15rem 0.5rem;
    border-bottom: 1px solid #e4e4e4;
    border-right: 1px solid #eee;
    text-align: left;
    vertical-align: top;
    white-space: nowrap;
    max-width: 40ch;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  th {
    position: sticky;
    top: 0;
    background: #f1f1f1;
    border-bottom: 1px solid #bbb;
  }
  /* Every space of a value or a column name is kept, so '   ' never looks like '' and 'a  b'
     never looks like 'a b'; control characters are spelled out by textSegments. */
  td,
  .colname {
    white-space: pre;
  }
  .colname {
    font-weight: 700;
  }
  .coltype {
    color: #555;
    font-weight: 400;
  }
  .rownum {
    color: #777;
    text-align: right;
  }
  td.number {
    text-align: right;
  }
  .nulltok {
    font-style: italic;
    color: #777;
    border: 1px solid #bbb;
    border-radius: 3px;
    padding: 0 0.25rem;
    font-size: 0.9em;
  }
  .escape {
    color: #8a3b00;
    background: #fff3d6;
    border-radius: 2px;
  }
  .pager {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0.5rem;
  }
  .pager button {
    font: inherit;
    padding: 0.1rem 0.6rem;
  }
  .hint {
    color: #555;
  }
</style>
