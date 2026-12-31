<script lang="ts">
  import type { Comment } from "../catalog";
  import { formatBytes, formatCompact, formatCount, plural } from "../format";
  import { kindLine, within } from "../hierarchy";
  import { INK } from "../palette";
  import Swatch from "../Swatch.svelte";
  import { nodeFacts, type Fact } from "../ui";
  import { nullShare, onDisk, relativePath, statTitle, type Node, type Target } from "./model";

  // The rail annotates the chart: a header for the focus (its own catalog comment and facts), then
  // one entry per band of the chart's last lane, each with its comment. The entry under the pointer
  // or keyboard opens up with its details and slides level with its band. Below lg the listing
  // carries each comment under its row, so the rail keeps to its header there.
  let {
    focus,
    subject,
    anchor,
    entries,
    selectedKey,
    highlightKey,
    height,
    onact,
    onhighlight,
  }: {
    focus: Node;
    subject: Target;
    /** The subject's band top on the chart, when the chart set the subject */
    anchor: number | undefined;
    entries: readonly Target[];
    selectedKey: string | undefined;
    highlightKey: string | undefined;
    /** The chart's height: the rail matches it beside the chart */
    height: number;
    onact: (target: Target) => void;
    onhighlight: (key: string | undefined) => void;
  } = $props();

  let rail = $state<HTMLElement>();

  const at = $derived(focus.data);
  const facts = $derived.by((): Fact[] => {
    const { commented, tables } = at.totals;
    if (at.level !== "table")
      return [
        ...nodeFacts(at),
        { label: "Commented", value: `${formatCount(commented)} of ${plural(tables, "table")}` },
      ];
    const keys = at.columns.filter((c) => c.partitionKey).map((c) => c.name);
    const noted = at.columns.filter((c) => c.comment !== "").length;
    return [
      ...nodeFacts(at),
      ...(keys.length > 0 ? [{ label: "Partitioned by", value: keys.join(", ") }] : []),
      {
        label: "Commented",
        value: `${formatCount(noted)} of ${plural(at.columns.length, "column")}`,
      },
    ];
  });

  /** The entry the subject sits in: it opens up */
  const active = $derived(
    entries.find((e) =>
      e.kind === "column" ? e.key === subject.key : within(subject.node.data.id, e.node.data.id),
    )?.key,
  );
  /** Whether an entry is under a hovered schema: it is marked */
  const lit = (e: Target) => subject.node !== focus && within(e.node.data.id, subject.node.data.id);

  // Pointing at a band slides its entry level with it; a new focus starts the rail at the top, and
  // a column selected from elsewhere (a link, the search, the listing) is brought level with its band.
  let shownFocus: string | undefined;
  $effect(() => {
    if (rail === undefined) return;
    if (at.id !== shownFocus) {
      shownFocus = at.id;
      rail.scrollTop = 0;
    }
    const i = entries.findIndex((e) =>
      anchor === undefined ? e.key === selectedKey : e.key === active || lit(e),
    );
    const el = rail.querySelectorAll<HTMLElement>("[data-entry]")[i];
    if (el === undefined) return;
    const bottom = el.offsetTop + el.offsetHeight - rail.clientHeight;
    // A selection made in view (in the rail itself) leaves the rail where it is.
    if (anchor === undefined && el.offsetTop >= rail.scrollTop && bottom <= rail.scrollTop) return;
    // Level with the band where the rail can scroll that far, and never with the entry cut off.
    const top = anchor ?? (i * height) / entries.length;
    rail.scrollTop = Math.min(el.offsetTop, Math.max(el.offsetTop - top, bottom));
  });
</script>

{#snippet factList(list: readonly Fact[])}
  <dl class="mt-1.5 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-[12px] font-normal">
    {#each list as { label, value } (label)}
      <dt class="text-secondary">{label}</dt>
      <dd
        class={[
          "line-clamp-2 min-w-0 wrap-break-word tabular-nums",
          ["Min", "Max", "Partitioned by"].includes(label) && "font-mono",
        ]}
        title={statTitle(value)}
      >
        {value}
      </dd>
    {/each}
  </dl>
{/snippet}

{#snippet notes({ notes }: Comment)}
  {#if notes.length > 0}
    <ul class="mt-1 list-disc space-y-1 pl-4 text-[12px] leading-[1.45] marker:text-axis">
      {#each notes as note, i (i)}
        <li>{note}</li>
      {/each}
    </ul>
  {/if}
{/snippet}

<aside
  bind:this={rail}
  aria-label="Catalog notes"
  style:--rail-h="{height}px"
  class="relative border-t border-hairline pt-3 lg:h-(--rail-h) lg:overflow-y-auto lg:border-t-0 lg:border-l lg:pt-0 lg:pl-4"
>
  <p class="flex items-center gap-1.5 pt-1 text-[11px] tracking-wide text-secondary uppercase">
    {#if at.level !== "lake"}
      <Swatch paint={at.paint} />
    {/if}
    <span class="truncate">{kindLine(at)}</span>
  </p>
  <h3 class="mt-1 font-mono text-[15px] font-semibold wrap-break-word">{at.name}</h3>
  {#if at.level === "table"}
    <p class="mt-2 text-[14px] leading-snug font-medium">
      {at.comment.headline || "No comment on this table in the catalog."}
    </p>
    {@render notes(at.comment)}
  {/if}
  {@render factList(facts)}

  <div class="max-lg:hidden">
    <h4
      class="mt-4 mb-1 flex items-baseline justify-between border-t border-hairline pt-2 text-[11px] tracking-wide text-secondary uppercase"
    >
      {at.level === "table"
        ? "Columns"
        : entries[0]?.node.data.level === "table"
          ? "Tables"
          : "Datasets"}
      <span class="tabular-nums">{formatCount(entries.length)}</span>
    </h4>
    <ul class="pb-2">
      {#each entries as e (e.key)}
        {@const n = e.node.data}
        {@const open = e.key === active}
        {@const selected = e.key === selectedKey}
        {@const highlit = open || e.key === highlightKey}
        <li
          data-entry
          class={[
            "border-l-2 py-1.5 pr-1 pl-2 text-[12px] leading-snug",
            highlit ? "bg-wash" : "hover:bg-wash",
          ]}
          style:border-color={selected
            ? INK.primary
            : highlit || lit(e)
              ? INK.mixed
              : "transparent"}
          onpointerenter={() => {
            onhighlight(e.key);
          }}
          onpointerleave={() => {
            onhighlight(undefined);
          }}
        >
          <button
            type="button"
            class="flex w-full min-w-0 cursor-pointer flex-wrap items-baseline gap-x-2 text-left"
            aria-pressed={e.kind === "column" ? selected : undefined}
            onclick={() => {
              onact(e);
            }}
            onfocus={() => {
              onhighlight(e.key);
            }}
            onblur={() => {
              onhighlight(undefined);
            }}
          >
            <span class="min-w-0 font-mono font-semibold wrap-break-word hover:underline">
              {#if e.kind === "column"}{e.column.name}{:else}
                {#if n.level !== "table"}<Swatch paint={n.paint} size={8} />{/if}
                <span class="font-normal text-secondary">{relativePath(n, at)}</span>{n.name}{/if}
            </span>
            {#if e.kind === "column"}
              {#if e.column.partitionKey}
                <span class="rounded bg-track px-1 text-[10px] text-tinted uppercase"
                  >partition</span
                >
              {/if}
              <span
                class="ml-auto max-w-1/2 truncate font-mono text-[11px] text-secondary"
                title={e.column.type}>{e.column.type}</span
              >
            {:else}
              <span class="ml-auto text-[11px] text-secondary tabular-nums">
                {n.level === "table"
                  ? plural(n.totals.columns, "column")
                  : plural(n.totals.tables, "table")} · {formatBytes(n.totals.bytes)}
              </span>
            {/if}
          </button>
          {#if e.kind === "column"}
            <p>{e.column.comment}</p>
            {#if open}
              {@render factList([
                { label: "Nulls", value: nullShare(e.column) },
                { label: "Min", value: e.column.min },
                { label: "Max", value: e.column.max },
                { label: "On disk", value: onDisk(e.column, e.table) },
              ])}
            {/if}
          {:else if n.level === "table"}
            <p>{n.comment.headline}</p>
            {#if open}
              {@render notes(n.comment)}
              <p class="mt-1 text-[11.5px] text-secondary tabular-nums">
                {plural(n.totals.rows, "row")} · {plural(n.totals.files, "file")}
              </p>
            {/if}
          {:else}
            <p class="text-[11.5px] text-secondary tabular-nums">
              {formatCompact(n.totals.rows)} rows · {plural(n.totals.columns, "column")} ·
              {plural(n.totals.commented, "table")} commented
            </p>
            {#if open}
              <!-- The table pointed at, with its usage notes; else every table of the dataset. -->
              {#each subject.node === e.node ? n.children : [subject.node.data] as table (table.id)}
                <p class="mt-1.5 font-mono font-semibold">{table.name}</p>
                <p>{table.comment.headline}</p>
                {#if subject.node !== e.node}{@render notes(table.comment)}{/if}
              {/each}
            {/if}
          {/if}
        </li>
      {/each}
    </ul>
  </div>
</aside>
