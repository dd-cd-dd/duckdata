<script lang="ts">
  import { untrack } from "svelte";
  import { focus } from "../focus.svelte";
  import Frame from "../Frame.svelte";
  import { above, resolve, type Lake } from "../hierarchy";
  import Chart from "./Chart.svelte";
  import Listing from "./Listing.svelte";
  import { buildIcicle, isCompact, lastLane, nodeTarget, type Node, type Target } from "./model";
  import Notes from "./Notes.svelte";

  // The hub: the icicle follows the page's one focus, the rail annotates it with the catalog's
  // comments, and the listing spells out what it holds. Pointer and keyboard state stay local.
  let { lake }: { lake: Lake } = $props();

  const root = $derived(buildIcicle(lake));
  const at = $derived(resolve(lake, focus.id));
  const node = $derived(root.find((n) => n.data === at) ?? root);

  let width = $state(0);
  const height = $derived(width >= 640 ? 640 : 480);
  const compact = $derived(isCompact(node, height));
  const entries = $derived(lastLane(node, compact));
  /** The focused table's column named in the focus, if there is one */
  const selected = $derived(
    entries.find((t) => t.kind === "column" && t.column.name === focus.column),
  );

  /** What the rail shows: the last band pointed at, else the selection, else the focus. */
  let subject = $derived(selected ?? nodeTarget(node));
  // Pointer state belongs to the focus it was made under, so a new focus (from anywhere) drops it.
  /** The band lit from a hovered listing row or rail entry */
  let highlight = $derived<{ readonly at: string; readonly key?: string | undefined }>({
    at: at.id,
  });
  /** The top on the chart of the band last pointed at there: the rail lines its entry up with it */
  let pointed = $derived<{ readonly at: string; readonly y?: number }>({ at: at.id });
  /** The focus the cursor last saw, so zooming out lands the cursor on the band we came from */
  let previous: Node | undefined;
  /** The band holding the chart's tab stop */
  let cursorKey = $derived.by(() => {
    const from = previous;
    previous = node;
    return (
      from?.ancestors().find((a) => a.parent === node)?.data.id ??
      untrack(() => selected?.key) ??
      node.data.id
    );
  });

  /** A click anywhere: a column is selected or let go, the focus goes up, another node opens. */
  function onact(target: Target) {
    if (target.kind === "node") focus.set((target.node === node ? above(at) : target.node.data).id);
    else {
      focus.set(at.id, target.key === selected?.key ? "" : target.column.name);
      cursorKey = target.key;
    }
  }
  const onhighlight = (key: string | undefined) => {
    highlight = { at: at.id, key };
  };
</script>

<Frame
  title="What is in the lake, and how is it organised?"
  deck={at.level === "table"
    ? "Each line is a column's size on disk; the largest fills the width."
    : "A band's height is its number of columns. Click one to open it."}
>
  <div class="grid gap-x-6 gap-y-4 lg:grid-cols-[minmax(0,1fr)_20rem]">
    <div bind:clientWidth={width} style:height="{height}px">
      {#if width > 0}
        <Chart
          {root}
          focus={node}
          {width}
          {height}
          {compact}
          selectedKey={selected?.key}
          highlightKey={highlight.key}
          bind:cursorKey
          {onact}
          onsubject={(target: Target, y: number) => {
            subject = target;
            pointed = { at: at.id, y };
          }}
          onrelease={() => {
            subject = selected ?? nodeTarget(node);
            pointed = { at: at.id };
          }}
        />
      {/if}
    </div>
    <Notes
      focus={node}
      {subject}
      anchor={pointed.y}
      {entries}
      selectedKey={selected?.key}
      highlightKey={highlight.key}
      {height}
      {onact}
      {onhighlight}
    />
  </div>

  {#snippet table()}
    <Listing
      focus={node}
      selectedKey={selected?.key}
      subjectKey={subject.key}
      {onact}
      {onhighlight}
    />
  {/snippet}
</Frame>
