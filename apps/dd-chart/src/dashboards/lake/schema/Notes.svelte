<script lang="ts">
  import type { CatalogTable, Comment, Stat } from "../catalog";
  import { formatBytes, formatCompact, formatCount, formatShare, plural } from "../format";
  import { INK } from "../palette";
  import Swatch from "../Swatch.svelte";
  import { storageKey, type Load, type Storage } from "./load";
  import {
    covers,
    nullShare,
    relativePath,
    stat,
    statTitle,
    type Node,
    type Target,
  } from "./model";

  // The rail annotates the chart: a header for the focus (its own catalog comment and facts), then
  // one entry per band of the chart's last lane, each with its comment. The entry under the pointer
  // or keyboard opens up with its details and slides level with its band. Below lg the listing
  // carries each comment under its row, so the rail keeps to its header there.

  let {
    focus,
    subject,
    anchor,
    entries,
    storage,
    selectedColumn,
    highlightKey,
    height,
    onopen,
    onselect,
    onhighlight,
  }: {
    focus: Node;
    subject: Target;
    /** The subject's band top on the chart, when the chart set the subject */
    anchor: { readonly key: string; readonly y: number } | undefined;
    entries: readonly Target[];
    storage: Load<Storage>;
    selectedColumn: number | undefined;
    highlightKey: string | undefined;
    /** The chart's height: the rail matches it beside the chart */
    height: number;
    onopen: (id: string) => void;
    onselect: (columnId: number) => void;
    onhighlight: (key: string | undefined) => void;
  } = $props();

  let rail = $state<HTMLElement>();

  const at = $derived(focus.data);
  const eyebrow = $derived.by(() => {
    if (at.level === "table") return `Table · ${at.parent.id}`;
    const name = at.level.charAt(0).toUpperCase() + at.level.slice(1);
    return at.path.length >= 2 ? `${name} · ${at.path.slice(0, -1).join(".")}` : name;
  });

  /** The entry the subject sits in (opened up), and entries under a hovered schema (marked). */
  const active = $derived(
    entries.find((e) =>
      e.kind === "column"
        ? e.key === subject.key
        : subject.kind === "node" && subject.node !== focus && covers(e.node, subject.node),
    )?.key,
  );
  const lit = $derived(
    new Set(
      subject.kind === "node" && subject.node !== focus
        ? entries.filter((e) => e.kind === "node" && covers(subject.node, e.node)).map((e) => e.key)
        : [],
    ),
  );
  /** No entry carries a comment (an undocumented raw table): say so once, not on every entry */
  const silent = $derived(
    entries.every((e) =>
      e.kind === "column"
        ? e.column.comment === ""
        : e.node.data.level === "table" && e.node.data.comment.headline === "",
    ),
  );
  const alignKey = $derived(active ?? entries.find((e) => lit.has(e.key))?.key);
  /** A selected column with no pointer behind it (a link, the search, the listing): its band's top */
  const arrived = $derived.by(() => {
    const n = at.level === "table" ? at.table.columns.length : 0;
    const i = entries.findIndex((e) => e.kind === "column" && e.column.id === selectedColumn);
    return i < 0 || n === 0 ? undefined : { key: entries[i]?.key ?? "", y: (i * height) / n };
  });

  // Pointing at a band slides its entry level with it; a new focus starts the rail at the top, and
  // a column selected from elsewhere is brought level with its band.
  let shownFocus: string | undefined;
  $effect(() => {
    const id = at.id;
    if (rail === undefined) return;
    if (id !== shownFocus) {
      shownFocus = id;
      rail.scrollTop = 0;
    }
    const target = anchor ?? arrived;
    const key = anchor === undefined ? arrived?.key : alignKey;
    if (target === undefined || key === undefined) return;
    const el = rail.querySelector(`[data-entry="${CSS.escape(key)}"]`);
    if (!(el instanceof HTMLElement)) return;
    // A selection made in view (in the rail itself) leaves the rail where it is.
    const seen =
      el.offsetTop >= rail.scrollTop &&
      el.offsetTop + el.offsetHeight <= rail.scrollTop + rail.clientHeight;
    if (anchor === undefined && seen) return;
    // Level with the band where the rail can scroll that far, and never with the entry cut off.
    rail.scrollTop = Math.min(
      el.offsetTop,
      Math.max(el.offsetTop - target.y, el.offsetTop + el.offsetHeight - rail.clientHeight),
    );
  });

  const columnBytes = (t: CatalogTable, columnId: number) =>
    storage.state === "ready" ? storage.value.get(storageKey(t.id, columnId)) : undefined;
  const tableColumnBytes = (t: CatalogTable) =>
    storage.state === "ready"
      ? t.columns.reduce((a, c) => a + (columnBytes(t, c.id)?.bytes ?? 0), 0)
      : 0;
  /** Bytes as a size, or where a table with no files keeps its rows */
  const sizeOf = (n: Node) =>
    n.data.totals.files === 0 ? "inline in the catalog" : formatBytes(n.data.totals.bytes);
</script>

{#snippet fact(label: string, value: string, mono = false)}
  <dt class="text-secondary">{label}</dt>
  <dd class={["min-w-0 tabular-nums", mono && "font-mono break-all"]}>{value}</dd>
{/snippet}

{#snippet statFact(label: string, s: Stat)}
  <dt class="text-secondary">{label}</dt>
  <dd
    class={["line-clamp-2 min-w-0 font-mono break-all", s.kind === "none" && "text-secondary"]}
    title={statTitle(s)}
  >
    {stat(s)}
  </dd>
{/snippet}

{#snippet commentBlock(c: Comment, size: "header" | "entry")}
  {#if c.headline !== ""}
    <p
      class={size === "header"
        ? "text-[14px] leading-snug font-medium"
        : "text-[12px] leading-snug"}
    >
      {c.headline}
    </p>
  {/if}
  {#if c.notes.length > 0}
    <ul
      class={[
        "list-disc space-y-1 pl-4 leading-[1.45] marker:text-axis",
        size === "header" ? "mt-2 text-[12.5px]" : "mt-1 text-[12px]",
      ]}
    >
      {#each c.notes as note, i (i)}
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
  <header class="space-y-1 pt-1">
    <p class="flex items-center gap-1.5 text-[11px] tracking-wide text-secondary uppercase">
      {#if at.level !== "lake"}
        <Swatch paint={at.paint} />
      {/if}
      <span class="truncate">{eyebrow}</span>
    </p>
    <h3 class="font-mono text-[15px] font-semibold wrap-break-word">{at.name}</h3>
  </header>

  <div class="mt-2 space-y-3">
    {#if at.comment.headline !== "" || at.comment.notes.length > 0}
      <div>{@render commentBlock(at.comment, "header")}</div>
    {:else if at.level === "table"}
      <p class="text-[13px] text-secondary">No comment on this table in the catalog.</p>
    {/if}
    <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-[12px]">
      {#if at.level === "table"}
        {@const t = at.table}
        {@const keys = t.columns.filter((c) => c.partitionKey).map((c) => c.name)}
        {@render fact("Columns", formatCount(t.columns.length))}
        {@render fact("Rows", formatCount(t.rows))}
        {@render fact("On disk", sizeOf(focus))}
        {@render fact("Files", formatCount(t.files))}
        {#if keys.length > 0}
          {@render fact("Partitioned by", keys.join(", "), true)}
        {/if}
        {@render fact(
          "Commented",
          `${formatCount(t.columns.filter((c) => c.comment !== "").length)} of ${plural(t.columns.length, "column")}`,
        )}
      {:else}
        {@const totals = at.totals}
        {@render fact("Tables", formatCount(totals.tables))}
        {@render fact("On disk", sizeOf(focus))}
        {@render fact("Rows", formatCount(totals.rows))}
        {@render fact("Columns", formatCount(totals.columns))}
        {@render fact("Files", formatCount(totals.files))}
        {@render fact(
          "Commented",
          `${formatCount(totals.commented)} of ${plural(totals.tables, "table")}`,
        )}
      {/if}
    </dl>
  </div>

  <div class="max-lg:hidden">
    <h4
      class="mt-4 mb-1 flex items-baseline gap-2 border-t border-hairline pt-2 text-[11px] tracking-wide text-secondary uppercase"
    >
      {at.level === "table"
        ? "Columns"
        : entries.some((e) => e.kind === "node" && e.node.data.level !== "table")
          ? "Datasets"
          : "Tables"}
      <span class="ml-auto tracking-normal normal-case tabular-nums">
        {formatCount(entries.length)}
      </span>
    </h4>

    {#if silent && entries.length > 0}
      <p class="mb-1 text-[12px] text-secondary">
        The catalog has no comment on any of {at.level === "table"
          ? "these columns"
          : "these tables"}.
      </p>
    {/if}
    <ul class="pb-2">
      {#each entries as e (e.key)}
        {@const open = e.key === active}
        {@const selected = e.kind === "column" && e.column.id === selectedColumn}
        {@const paint = e.node.data.paint}
        <li
          data-entry={e.key}
          class={[
            "border-l-2 py-1.5 pr-1 pl-2",
            (open || e.key === highlightKey) && "bg-wash",
            !open && e.key !== highlightKey && "hover:bg-wash",
            selected && "font-medium",
          ]}
          style:border-color={selected
            ? INK.primary
            : open || lit.has(e.key) || e.key === highlightKey
              ? paint.fill
              : "transparent"}
          onpointerenter={() => {
            onhighlight(e.key);
          }}
          onpointerleave={() => {
            onhighlight(undefined);
          }}
        >
          {#if e.kind === "column"}
            {@const c = e.column}
            {@const t = e.table.table}
            {@const s = columnBytes(t, c.id)}
            <button
              type="button"
              class="flex w-full min-w-0 cursor-pointer items-baseline gap-2 text-left"
              aria-pressed={selected}
              onclick={() => {
                onselect(c.id);
              }}
              onfocus={() => {
                onhighlight(e.key);
              }}
              onblur={() => {
                onhighlight(undefined);
              }}
            >
              <span class="truncate font-mono text-[12px] font-semibold hover:underline"
                >{c.name}</span
              >
              {#if c.partitionKey}
                <span class="shrink-0 rounded bg-track px-1 text-[10px] text-tinted uppercase"
                  >partition</span
                >
              {/if}
              <span class="ml-auto shrink-0 font-mono text-[11px] font-normal text-secondary"
                >{c.type}</span
              >
            </button>
            {#if c.comment !== ""}
              <p class="mt-0.5 text-[12px] leading-snug font-normal">{c.comment}</p>
            {:else if !silent}
              <p class="mt-0.5 text-[12px] font-normal text-secondary">
                No comment in the catalog.
              </p>
            {/if}
            {#if open}
              <dl
                class="mt-1.5 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-[11.5px] font-normal"
              >
                {@render fact(
                  "Nulls",
                  c.nullable ? nullShare(c, s, storage, t.files === 0) : "none (NOT NULL)",
                )}
                {@render statFact("Min", c.min)}
                {@render statFact("Max", c.max)}
                {@render fact(
                  "On disk",
                  t.files === 0
                    ? "inline in the catalog"
                    : storage.state === "loading"
                      ? "…"
                      : s === undefined
                        ? "—"
                        : `${formatBytes(s.bytes)} · ${formatShare(s.bytes, tableColumnBytes(t))} of table`,
                )}
              </dl>
            {/if}
          {:else if e.node.data.level === "table"}
            {@const n = e.node.data}
            <button
              type="button"
              class="flex w-full min-w-0 cursor-pointer flex-wrap items-baseline gap-x-2 text-left"
              onclick={() => {
                onopen(e.key);
              }}
            >
              <span
                class="min-w-0 font-mono text-[12px] font-semibold wrap-break-word hover:underline"
                ><span class="font-normal text-secondary">{relativePath(n, at)}</span>{n.name}</span
              >
              <span class="ml-auto shrink-0 text-[11px] text-secondary tabular-nums">
                {plural(n.totals.columns, "column")} · {sizeOf(e.node)}
              </span>
            </button>
            {#if n.comment.headline !== ""}
              <div class="mt-0.5">
                {@render commentBlock(
                  open ? n.comment : { headline: n.comment.headline, notes: [] },
                  "entry",
                )}
              </div>
            {:else if !silent}
              <p class="mt-0.5 text-[12px] text-secondary">No comment in the catalog.</p>
            {/if}
            {#if open}
              <p class="mt-1 text-[11.5px] text-secondary tabular-nums">
                {plural(n.totals.rows, "row")} · {plural(n.totals.files, "file")}
              </p>
            {/if}
          {:else}
            {@const n = e.node.data}
            {@const inner =
              subject.kind === "node" && subject.node !== e.node && covers(e.node, subject.node)
                ? subject.node.data
                : undefined}
            <button
              type="button"
              class="flex w-full min-w-0 cursor-pointer flex-wrap items-baseline gap-x-2 text-left"
              onclick={() => {
                onopen(e.key);
              }}
            >
              <span class="self-center"><Swatch paint={n.paint} size={8} /></span>
              <span
                class="min-w-0 font-mono text-[12px] font-semibold wrap-break-word hover:underline"
                >{n.path.slice(at.path.length).join(".")}</span
              >
              <span class="ml-auto shrink-0 text-[11px] text-secondary tabular-nums">
                {plural(n.totals.tables, "table")} · {sizeOf(e.node)}
              </span>
            </button>
            <p class="mt-0.5 text-[11.5px] text-secondary tabular-nums">
              {formatCompact(n.totals.rows)} rows · {plural(n.totals.columns, "column")} ·
              <span class="whitespace-nowrap"
                >comments on {formatCount(n.totals.commented)} of {plural(
                  n.totals.tables,
                  "table",
                )}</span
              >
            </p>
            {#if open && inner?.level === "table"}
              <div class="mt-1.5 rounded bg-page px-2 py-1.5 ring-1 ring-hairline">
                <p class="flex flex-wrap items-baseline gap-x-2">
                  <span class="min-w-0 font-mono text-[12px] font-semibold wrap-break-word"
                    >{inner.name}</span
                  >
                  <span class="ml-auto shrink-0 text-[11px] text-secondary tabular-nums"
                    >{plural(inner.totals.columns, "column")} · {inner.totals.files === 0
                      ? "inline in the catalog"
                      : formatBytes(inner.totals.bytes)}</span
                  >
                </p>
                {#if inner.comment.headline !== ""}
                  <div class="mt-0.5">{@render commentBlock(inner.comment, "entry")}</div>
                {:else}
                  <p class="mt-0.5 text-[12px] text-secondary">
                    No comment on this table in the catalog.
                  </p>
                {/if}
              </div>
            {:else if open}
              <ul class="mt-1.5 space-y-1 text-[12px] leading-snug">
                {#each e.node.children ?? [] as c (c.data.id)}
                  <li>
                    <span class="block font-mono font-semibold">{c.data.name}</span>
                    {#if c.data.comment.headline !== ""}<span class="block"
                        >{c.data.comment.headline}</span
                      >{/if}
                  </li>
                {/each}
              </ul>
            {/if}
          {/if}
        </li>
      {/each}
    </ul>
  </div>
</aside>
