<script lang="ts">
  import type { HierarchyNode } from "d3-hierarchy";
  import { focus } from "../focus.svelte";
  import { formatShare } from "../format";
  import { relative, within, type LakeNode } from "../hierarchy";
  import Swatch from "../Swatch.svelte";
  import { isDataset, valueOf, viewLabel, walk, type Metric, type Pointer } from "./model";

  type Node = HierarchyNode<LakeNode>;

  let {
    view,
    spec,
    selected,
    pointer = $bindable(),
  }: {
    view: Node;
    spec: Metric;
    /** Id of the focused table, "" for none. */
    selected: string;
    pointer: Pointer;
  } = $props();

  /**
   * The rows nested under a node's: a dataset's tables, or every dataset beneath a layer or source
   * and any table hung directly on one. So every table in the view has a row, however thin its tile.
   */
  const under = (node: Node): Node[] =>
    isDataset(node.data)
      ? (node.children ?? [])
      : node
          .descendants()
          .filter(
            ({ data }) =>
              data !== node.data &&
              (isDataset(data) || (data.level === "table" && !isDataset(data.parent))),
          )
          .sort((a, b) => valueOf(b) - valueOf(a));

  // The list is one Tab stop: the row last focused, else the selected table's, else the first.
  let rove = $state("");
  const listed = $derived.by(() => {
    const ids = (node: Node): string[] => [node.data.id, ...under(node).flatMap(ids)];
    return (view.children ?? []).flatMap(ids);
  });
  const roving = $derived([rove, selected].find((id) => listed.includes(id)) ?? listed[0]);
</script>

{#snippet rows(nodes: readonly Node[], parent: LakeNode, depth: number)}
  {#each nodes as node (node.data.id)}
    {@const { id, level, paint } = node.data}
    {@const value = valueOf(node)}
    {@const inner = under(node)}
    {@const onpoint = () => (pointer = { from: "list", id })}
    {@const onleave = () => (pointer = { from: "list", id: "" })}
    <li class={[depth === 0 && "mt-2"]}>
      <button
        type="button"
        class={[
          "block w-full cursor-pointer rounded px-1 text-left",
          depth === 2 ? "py-px text-xs" : "py-0.5",
          id === selected ? "bg-track font-medium" : within(pointer.id, id) && "bg-wash",
        ]}
        aria-pressed={level === "table" ? id === selected : undefined}
        data-row={id}
        tabindex={id === roving ? 0 : -1}
        onkeydown={(e) => {
          walk(e, "[data-row]");
        }}
        onpointerenter={onpoint}
        onpointerleave={onleave}
        onfocus={() => {
          rove = id;
          onpoint();
        }}
        onblur={onleave}
        onclick={() => {
          focus.set(id);
        }}
      >
        <span class="flex items-center gap-1.5">
          <Swatch {paint} size={depth === 2 ? 10 : 12} />
          <span
            class={["min-w-0 flex-1 truncate", depth === 0 && level !== "table" && "font-semibold"]}
            >{relative(id, parent.id)}</span
          >
          <span class="shrink-0 whitespace-nowrap tabular-nums">{spec.format(value)}</span>
          <span
            class="w-9 shrink-0 text-right text-xs whitespace-nowrap text-secondary tabular-nums"
            >{formatShare(value, valueOf(view))}</span
          >
        </span>
        <span class={["mt-0.5 block w-full bg-track", ["h-[3px]", "h-[2px]", "h-px"][depth]]}>
          <span class="block h-full bg-mixed" style:width="{String((value / valueOf(view)) * 100)}%"
          ></span>
        </span>
      </button>
      {#if inner.length > 0}
        <ul class={["mb-1 ml-3", depth === 0 && "space-y-0.5"]}>
          {@render rows(inner, node.data, depth + 1)}
        </ul>
      {/if}
    </li>
  {/each}
{/snippet}

<p class="text-xs text-secondary">In {viewLabel(view)}, by {spec.area}</p>
<ul>
  {@render rows(view.children ?? [], view.data, 0)}
</ul>
