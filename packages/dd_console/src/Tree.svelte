<script lang="ts">
  // The lake's schemas, tables and columns. Clicking a name inserts it, quoted only where DuckDB
  // needs it, at the editor's cursor; nothing here ever runs a query. Columns are already in
  // memory (read while the engine booted), so expanding a table never asks the worker.

  import { SvelteSet } from "svelte/reactivity";
  import type { CatalogNode } from "./shared/protocol";
  import { qualifiedName, quoteIdent } from "./shared/sql";
  import { fmtEstimate } from "./status";

  interface Props {
    nodes: CatalogNode[];
    quoteWords: string[];
    onInsert: (text: string) => void;
  }
  const { nodes, quoteWords, onInsert }: Props = $props();

  /** Nodes whose open state differs from the default: top-level schemas open, the rest closed. */
  const toggled = new SvelteSet<string>();
  const nodeKey = (node: CatalogNode): string => `${node.kind}:${node.path.join("\u0000")}`;
  const isOpen = (node: CatalogNode, depth: number): boolean =>
    (depth === 0 && node.kind === "schema") !== toggled.has(nodeKey(node));
  function toggle(node: CatalogNode): void {
    const key = nodeKey(node);
    if (toggled.has(key)) {
      toggled.delete(key);
    } else {
      toggled.add(key);
    }
  }
</script>

{#snippet branch(list: CatalogNode[], depth: number)}
  <ul>
    {#each list as node (nodeKey(node))}
      {@const open = isOpen(node, depth)}
      {@const empty = node.kind === "schema" && node.children.length === 0}
      {@const name = qualifiedName(["lake", ...node.path], quoteWords)}
      <li>
        <div class="row">
          {#if empty}
            <span class="toggle" aria-hidden="true"></span>
          {:else}
            <button
              type="button"
              class="toggle"
              aria-expanded={open}
              aria-label={`${open ? "Collapse" : "Expand"} ${node.name}`}
              onclick={() => {
                toggle(node);
              }}>{open ? "▾" : "▸"}</button
            >
          {/if}
          <button
            type="button"
            class="name"
            title={`Insert ${name}`}
            onclick={() => {
              onInsert(name);
            }}>{node.name}</button
          >
          {#if node.kind === "table"}
            <span class="meta">~{fmtEstimate(node.estimatedRows)} rows</span>
          {:else if empty}
            <span class="meta">(no tables)</span>
          {/if}
        </div>
        {#if open && node.kind === "schema"}
          {@render branch(node.children, depth + 1)}
        {:else if open && node.kind === "table"}
          <ul class="columns">
            {#each node.columns as column (column.name)}
              {@const ident = quoteIdent(column.name, quoteWords)}
              <li>
                <button
                  type="button"
                  class="name"
                  title={`Insert ${ident}`}
                  onclick={() => {
                    onInsert(ident);
                  }}>{column.name}</button
                >
                <span class="type">{column.type}{column.nullable ? "" : " NOT NULL"}</span>
              </li>
            {/each}
          </ul>
        {/if}
      </li>
    {/each}
  </ul>
{/snippet}

<div class="tree">
  {@render branch(nodes, 0)}
</div>

<style>
  .tree :global(ul) {
    list-style: none;
    margin: 0;
    padding-left: 1rem;
  }
  .tree > :global(ul) {
    padding-left: 0;
  }
  .row {
    display: flex;
    align-items: baseline;
    gap: 0.25rem;
    white-space: nowrap;
  }
  button {
    font: inherit;
    border: none;
    background: none;
    padding: 0.05rem 0.2rem;
    cursor: pointer;
    color: inherit;
  }
  .toggle {
    display: inline-block;
    width: 1.2rem;
    text-align: center;
    color: #444;
  }
  .name {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: #0b4fa8;
    text-align: left;
  }
  .name:hover,
  .name:focus-visible {
    text-decoration: underline;
    background: #eef3fb;
  }
  .meta,
  .type {
    color: #555;
    font-size: 0.9em;
  }
  .type {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }
  .columns li {
    white-space: nowrap;
    padding-left: 1.45rem;
  }
</style>
