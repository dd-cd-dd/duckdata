<script lang="ts">
  import { untrack } from "svelte";
  import { focus } from "../focus.svelte";
  import Frame from "../Frame.svelte";
  import { above, resolve, type Lake } from "../hierarchy";
  import { COPY } from "../ui";
  import Chart from "./Chart.svelte";
  import Listing from "./Listing.svelte";
  import { loadStorage, type Load, type Storage } from "./load";
  import {
    buildIcicle,
    chartHeight,
    columnKey,
    isCompact,
    nodeTarget,
    railEntries,
    targetOf,
    type Node,
  } from "./model";
  import Notes from "./Notes.svelte";

  // The hub: the icicle follows the page's one focus, the rail annotates it with the catalog's
  // comments, and the listing spells out what it holds. Pointer and keyboard state stay local.
  let { lake }: { lake: Lake } = $props();

  let storage = $state.raw<Load<Storage>>({ state: "loading" });
  loadStorage().then(
    (value) => (storage = { state: "ready", value }),
    (error: unknown) => (storage = { state: "failed", error: String(error) }),
  );

  const icicle = $derived(buildIcicle(lake));
  const at = $derived(resolve(lake, focus.id));
  const node = $derived(icicle.byId.get(at.id) ?? icicle.root);
  /** The focused table's column named in the focus, if there is one */
  const selected = $derived(
    at.level === "table" ? at.table.columns.find((c) => c.name === focus.column) : undefined,
  );
  const selectedKey = $derived(selected === undefined ? undefined : columnKey(at, selected.id));

  let width = $state(0);
  const height = $derived(chartHeight(width));
  const compact = $derived(isCompact(node, height));
  const entries = $derived(railEntries(node, compact));

  /** What the rail shows: the last band pointed at, else the selection, else the focus. */
  let subjectKey = $derived(selectedKey ?? at.id);
  const subject = $derived(targetOf(icicle, subjectKey) ?? nodeTarget(node));
  // Pointer state belongs to the focus it was made under, so a new focus (from anywhere) drops it.
  /** The band lit from a hovered listing row or rail entry */
  let highlight = $state.raw<{ readonly focus: string; readonly key: string } | undefined>();
  const highlightKey = $derived(highlight?.focus === at.id ? highlight.key : undefined);
  /** Where on the chart the subject was last pointed at: the rail lines its entry up with it */
  let pointed = $state.raw<
    { readonly focus: string; readonly key: string; readonly y: number } | undefined
  >();
  const anchor = $derived(pointed?.focus === at.id ? pointed : undefined);
  /** The focus the cursor last saw, so zooming out lands the cursor on the band we came from */
  let previous: Node | undefined;
  /** The band holding the chart's tab stop */
  let cursorKey = $derived.by(() => {
    const from = previous;
    previous = node;
    return (
      from?.ancestors().find((a) => a.parent === node)?.data.id ??
      untrack(() => selectedKey) ??
      node.data.id
    );
  });

  function select(columnId: number) {
    if (at.level !== "table") return;
    const column = at.table.columns.find((c) => c.id === columnId);
    if (column === undefined || column.id === selected?.id) focus.set(at.id);
    else {
      focus.set(at.id, column.name);
      cursorKey = columnKey(at, column.id);
    }
  }
  const onhighlight = (key: string | undefined) => {
    highlight = key === undefined ? undefined : { focus: at.id, key };
  };
</script>

<Frame
  title="What is in the lake, and how is it organised?"
  deck="Layers, sources, datasets and tables{at.level === 'table'
    ? ", then this table's columns, with a line for each one's size on disk"
    : ''}. A band is as tall as its number of columns."
>
  <div class="grid gap-x-6 gap-y-4 lg:grid-cols-[minmax(0,1fr)_20rem]">
    <div bind:clientWidth={width} style:height="{height}px">
      {#if width > 0}
        <Chart
          {icicle}
          focus={node}
          {storage}
          {width}
          {height}
          {compact}
          selectedColumn={selected?.id}
          {highlightKey}
          {cursorKey}
          onopen={(id: string) => {
            focus.set(id);
          }}
          onup={() => {
            focus.set(above(at).id);
          }}
          onselect={select}
          onsubject={(key: string, y: number) => {
            subjectKey = key;
            pointed = { focus: at.id, key, y };
          }}
          onrelease={() => {
            subjectKey = selectedKey ?? at.id;
            pointed = undefined;
          }}
          oncursor={(key: string) => {
            cursorKey = key;
          }}
        />
      {/if}
    </div>
    <Notes
      focus={node}
      {subject}
      {anchor}
      {entries}
      {storage}
      selectedColumn={selected?.id}
      {highlightKey}
      {height}
      onopen={(id: string) => {
        focus.set(id);
      }}
      onselect={select}
      {onhighlight}
    />
  </div>

  {#snippet table()}
    {#if storage.state === "failed"}
      <p class={COPY.failed}>Could not read column storage: {storage.error}</p>
    {/if}
    <Listing
      focus={node}
      {storage}
      selectedColumn={selected?.id}
      {subjectKey}
      onopen={(id: string) => {
        focus.set(id);
      }}
      onselect={select}
      {onhighlight}
    />
  {/snippet}
</Frame>
