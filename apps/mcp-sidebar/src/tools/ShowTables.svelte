<script lang="ts">
  // The trees the model was given, as nested lists: schemas open, each with how many tables it
  // holds; each table with its rows and its comment's first line, which opens onto the rest. The
  // notes are the answer's own, word for word, a Next call kept to one line. As large as the
  // answer, which is capped.
  import type { LakeSchema } from "../definitions";
  import type { Shown } from "./show_tables";

  let { args, shown }: { args: { schemas: string[] }; shown: Shown } = $props();
  const counted = (n: number, noun: string): string =>
    `${n.toLocaleString("en-US")} ${noun}${n === 1 ? "" : "s"}`;
</script>

{#snippet schema(node: LakeSchema, top: boolean)}
  <details open>
    <summary
      ><code title={node.path}>{top ? node.path : node.name}</code>
      <span class="muted">{counted(node.table_count, "table")}</span></summary
    >
    <ul>
      {#each node.schemas as child (child.path)}
        <li>{@render schema(child, false)}</li>
      {/each}
      {#each node.tables as table (table.name)}
        {@const [first, ...rest] = table.comment}
        <li>
          <details>
            <summary title={table.path}>
              <code>{table.name}</code>
              <span class="muted">{counted(table.rows, "row")}</span>
              {#if first !== undefined}{first}{/if}
            </summary>
            {#each rest as line, i (i)}<p class="muted">{line}</p>{/each}
          </details>
        </li>
      {/each}
    </ul>
  </details>
{/snippet}

<p class="prompt">show_tables {args.schemas.join(" ")}</p>
{#each shown.notes.flatMap((note) => note.split("\n")) as line, i (i)}
  <p class={["note", line.startsWith("Next: ") && "next"]} title={line}>{line}</p>
{/each}
<ul class="tree">
  {#each shown.trees as tree (tree.path)}
    <li>{@render schema(tree, true)}</li>
  {/each}
</ul>

<style>
  details p {
    margin: 0 0 0 16px;
  }
</style>
