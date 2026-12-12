<script lang="ts">
  import type { HierarchyNode } from "d3-hierarchy";
  import { formatShare } from "../format";
  import { relative } from "../hierarchy";
  import Swatch from "../Swatch.svelte";
  import { METRICS, valueOf, viewLabel, type Metric, type Tile } from "./model";

  let {
    view,
    metric,
    activeId,
    selected,
    onpoint,
    onopen,
  }: {
    view: HierarchyNode<Tile>;
    metric: Metric;
    /** The id under the pointer or keyboard on either side; its rows and their parents are tinted. */
    activeId: string;
    /** Id of the focused table; its row is marked selected. "" for none. */
    selected: string;
    onpoint: (id: string) => void;
    /** Opens (or selects) a header; `row` is the row it came from, so keyboard focus can stay on it. */
    onopen: (id: string, viaKeyboard: boolean, row: string) => void;
  } = $props();

  const spec = $derived(METRICS[metric]);
  const whole = $derived(valueOf(view));
  const byValue = (a: HierarchyNode<Tile>, b: HierarchyNode<Tile>) =>
    valueOf(b) - valueOf(a) || a.data.name.localeCompare(b.data.name);

  // One header per child of the view. Under a dataset header, its tables; under a layer or source
  // header, every dataset beneath it (and any table hung directly on a layer or source), each with
  // its own tables nested under it. So every table in the view has a row, however thin its tile.
  interface Entry {
    readonly node: HierarchyNode<Tile>;
    readonly tables: HierarchyNode<Tile>[];
  }
  const entry = (node: HierarchyNode<Tile>): Entry => ({
    node,
    tables: node.data.kind === "schema" ? (node.children ?? []).toSorted(byValue) : [],
  });
  const sections = $derived(
    (view.children ?? []).toSorted(byValue).map((header) => ({
      header,
      rows:
        header.data.kind === "schema"
          ? (header.children ?? []).toSorted(byValue).map(entry)
          : header.data.kind === "group"
            ? header
                .descendants()
                .filter(
                  (d) =>
                    d.data.kind === "schema" ||
                    (d.data.kind === "table" && d.parent?.data.kind === "group"),
                )
                .toSorted(byValue)
                .map(entry)
            : [],
    })),
  );
  const active = (id: string) =>
    activeId !== "" && (activeId === id || activeId.startsWith(`${id}.`));

  /** Every row's id, top to bottom: the order ArrowUp and ArrowDown walk. */
  const order = $derived(
    sections.flatMap(({ header, rows }) => [
      header.data.id,
      ...rows.flatMap(({ node, tables }) => [node.data.id, ...tables.map((t) => t.data.id)]),
    ]),
  );
  /**
   * The list is one Tab stop: the row the keyboard was last on (unless a table was selected since,
   * here or elsewhere), else the selected table's row, else the first row.
   */
  let rove = $state({ id: "", selected: "" });
  const roving = $derived(
    order.includes(rove.id) &&
      (selected === "" || selected === rove.selected || !order.includes(selected))
      ? rove.id
      : order.includes(selected)
        ? selected
        : (order[0] ?? ""),
  );
  let list: HTMLElement | undefined = $state();

  function step(e: KeyboardEvent, id: string) {
    const index = order.indexOf(id);
    const moves: Readonly<Record<string, number>> = {
      ArrowDown: index + 1,
      ArrowUp: index - 1,
      Home: 0,
      End: order.length - 1,
    };
    const to = moves[e.key];
    const next =
      to === undefined || index < 0 ? undefined : order[(to + order.length) % order.length];
    if (next === undefined) return;
    e.preventDefault();
    rove = { id: next, selected };
    list?.querySelector<HTMLElement>(`[data-row="${CSS.escape(next)}"]`)?.focus();
  }
</script>

{#snippet row(node: HierarchyNode<Tile>, header: HierarchyNode<Tile>, base: string)}
  {@const isHeader = node === header}
  {@const nested = !isHeader && base !== header.data.id}
  {@const value = valueOf(node)}
  {@const name = isHeader ? node.data.name : relative(node.data.id, base)}
  {@const chosen = node.data.id === selected}
  <li>
    <button
      type="button"
      class={[
        "block w-full cursor-pointer rounded px-1 text-left",
        nested ? "py-px text-xs" : "py-0.5",
        chosen ? "bg-[#ececec] font-medium" : active(node.data.id) && "bg-[#f5f5f5]",
        value === 0 && "text-[#666]",
      ]}
      aria-pressed={node.data.kind === "table" && isHeader ? chosen : undefined}
      data-row={node.data.id}
      tabindex={node.data.id === roving ? 0 : -1}
      onkeydown={(e) => {
        step(e, node.data.id);
      }}
      onpointerenter={() => {
        onpoint(node.data.id);
      }}
      onpointerleave={() => {
        onpoint("");
      }}
      onfocus={() => {
        rove = { id: node.data.id, selected };
        onpoint(node.data.id);
      }}
      onblur={() => {
        onpoint("");
      }}
      onclick={(e) => {
        onopen(header.data.id, e.detail === 0, node.data.id);
      }}
    >
      <span class="flex items-center gap-1.5">
        <Swatch paint={node.data.node.paint} size={nested ? 10 : 12} />
        <span
          class={[
            "min-w-0 flex-1 truncate",
            isHeader && node.data.kind !== "table" && "font-semibold",
          ]}>{name}</span
        >
        <span class="shrink-0 whitespace-nowrap tabular-nums">
          {value > 0 ? spec.format(value) : "—"}
        </span>
        <span class="w-9 shrink-0 text-right text-xs whitespace-nowrap text-[#666] tabular-nums">
          {value > 0 ? formatShare(value, whole) : ""}
        </span>
      </span>
      <span
        class={[
          "mt-0.5 block w-full bg-[#efefef]",
          isHeader ? "h-[3px]" : nested ? "h-px" : "h-[2px]",
        ]}
      >
        <span
          class="block h-full bg-[#8c8c8c]"
          style:width="{whole > 0 ? String((value / whole) * 100) : '0'}%"
        ></span>
      </span>
    </button>
  </li>
{/snippet}

<div class="space-y-2" bind:this={list}>
  <p class="text-xs text-[#666]">In {viewLabel(view)}, by {spec.label.toLowerCase()}</p>
  {#each sections as { header, rows } (header.data.id)}
    <ul class="space-y-0.5">
      {@render row(header, header, header.data.id)}
      {#if rows.length > 0}
        <li>
          <ul class="ml-3 space-y-0.5">
            {#each rows as { node, tables } (node.data.id)}
              {@render row(node, header, header.data.id)}
              {#if tables.length > 0}
                <li>
                  <ul class="mb-1 ml-3.5">
                    {#each tables as table (table.data.id)}
                      {@render row(table, header, node.data.id)}
                    {/each}
                  </ul>
                </li>
              {/if}
            {/each}
          </ul>
        </li>
      {/if}
    </ul>
  {/each}
</div>
