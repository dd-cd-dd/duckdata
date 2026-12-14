<script lang="ts">
  // The same tree the agent reads, as nested lists: schemas open and closable, each table with its
  // rows and its comment's first line, which opens onto the comment's other lines, closed at first.
  import { counted } from "../../answer";
  import type { Schema } from "./tree";

  let { shown }: { shown: { trees: readonly Schema[]; missed: readonly string[] } } = $props();
</script>

{#snippet level(schema: Schema)}
  <ul>
    {#each schema.schemas as child (child.name)}
      <li>
        <details open>
          <summary
            ><b>{child.name}</b> <span class="muted">{counted(child.count, "table")}</span></summary
          >
          {@render level(child)}
        </details>
      </li>
    {/each}
    {#each schema.tables as table (table.name)}
      {@const [first, ...rest] = table.comment}
      {#snippet line()}
        <code title={`${schema.full}.${table.name}`}>{table.name}</code>
        <span class="muted">{counted(table.rows, "row")}</span>
        {#if first !== undefined}<span>{first}</span>{/if}
      {/snippet}
      <li class="table">
        {#if rest.length > 0}
          <details>
            <summary>{@render line()}</summary>
            <div class="more">
              {#each rest as text, i (i)}<p>{text}</p>{/each}
            </div>
          </details>
        {:else}
          {@render line()}
        {/if}
      </li>
    {/each}
  </ul>
{/snippet}

{#each shown.missed as line, i (i)}
  <p class="muted">{line}</p>
{/each}
{#each shown.trees as tree (tree.path.join("."))}
  <details open>
    <summary><b>{tree.full}</b> <span class="muted">{counted(tree.count, "table")}</span></summary>
    {@render level(tree)}
  </details>
{/each}

<style>
  ul {
    list-style: none;
    margin: 0;
    padding-left: 16px;
    border-left: 1px solid color-mix(in srgb, GrayText 30%, transparent);
  }
  li {
    margin: 2px 0;
  }
  summary {
    cursor: pointer;
  }
  .table {
    padding-left: 4px;
  }
  .muted {
    color: GrayText;
    font-variant-numeric: tabular-nums;
  }
  .more {
    color: GrayText;
    font-size: 13px;
    padding-left: 12px;
  }
  .more p {
    margin: 0;
  }
</style>
