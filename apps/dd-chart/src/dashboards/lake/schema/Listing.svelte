<script lang="ts">
  import { formatBytes, formatCount, plural } from "../format";
  import { INK } from "../palette";
  import Swatch from "../Swatch.svelte";
  import { TABLE } from "../ui";
  import { lastLane, nullShare, relativePath, statTitle, type Node, type Target } from "./model";

  // The explorer's listing: the tables under the focus, or an open table's columns, 20 to a page.
  let {
    focus,
    selectedKey,
    subjectKey,
    onact,
    onhighlight,
  }: {
    focus: Node;
    selectedKey: string | undefined;
    /** The band pointed at on the chart: its row is tinted */
    subjectKey: string;
    onact: (target: Target) => void;
    onhighlight: (key: string | undefined) => void;
  } = $props();

  const PAGE = 20;

  type Key = "chart" | "name" | "nulls" | "columns" | "rows" | "bytes" | "files";

  const at = $derived(focus.data);
  const entries = $derived(lastLane(focus, false));
  // A sort belongs to the focus it was made under, so a new focus starts in chart order.
  let sort = $derived<{ readonly at: string; readonly key: Key; readonly dir: 1 | -1 }>({
    at: at.id,
    key: "chart",
    dir: 1,
  });

  const nameOf = (t: Target) => (t.kind === "column" ? t.column.name : t.node.data.name);
  const noteOf = (t: Target) =>
    t.kind === "column" ? t.column.comment : t.node.data.comment.headline;
  const bytesOf = (t: Target) => (t.kind === "column" ? t.column.bytes : t.node.data.totals.bytes);
  function valueOf(t: Target, key: Key): number {
    if (key === "bytes") return bytesOf(t);
    if (key === "chart" || key === "nulls" || key === "name")
      return t.kind === "column" ? (key === "nulls" ? t.column.nulls : t.column.ordinal) : 0;
    return t.node.data.totals[key];
  }
  const rows = $derived(
    entries.toSorted(
      (a, b) =>
        sort.dir *
        (sort.key === "name"
          ? (relativePath(a.node.data, at) + nameOf(a)).localeCompare(
              relativePath(b.node.data, at) + nameOf(b),
            )
          : valueOf(a, sort.key) - valueOf(b, sort.key)),
    ),
  );
  /** No row on any page has a note: the Notes column is left out */
  const silent = $derived(entries.every((t) => noteOf(t) === ""));

  // The page turns to a column when it becomes selected (from the chart, the rail, a link or the
  // search); clearing the selection keeps the page. A new focus or sort starts at the first page.
  let shown: { rows: readonly Target[]; page: number } = { rows: [], page: 0 };
  let page = $derived.by(() => {
    const hit = rows.findIndex((t) => t.key === selectedKey);
    shown = {
      rows,
      page: hit >= 0 ? Math.floor(hit / PAGE) : rows === shown.rows ? shown.page : 0,
    };
    return shown.page;
  });

  const sizes = $derived(entries.map(bytesOf).sort((a, b) => b - a));
  const largest = $derived(sizes[0] ?? 0);
  // Bars against the largest say nothing when it dwarfs the rest, so past 100 times the median
  // they are left out and the bytes speak alone.
  const bars = $derived(largest <= 100 * (sizes[Math.floor(sizes.length / 2)] ?? 0));
</script>

<!-- A click sorts, a second reverses, a third goes back to chart order. -->
{#snippet header(label: string, key: Key, width: string)}
  {@const first = key === "name" || key === "chart" ? 1 : -1}
  {@const dir = sort.key === key ? sort.dir : 0}
  <th
    scope="col"
    aria-sort={dir === 0 ? undefined : dir === 1 ? "ascending" : "descending"}
    class={[key === "name" ? TABLE.th : TABLE.thNum, width]}
  >
    <button
      type="button"
      class={[
        "inline-flex cursor-pointer items-center gap-1 font-medium hover:underline",
        key !== "name" && "flex-row-reverse",
      ]}
      onclick={() => {
        if (dir === 0) sort = { at: at.id, key, dir: first };
        else if (dir === first) sort = { at: at.id, key, dir: first === 1 ? -1 : 1 };
        else sort = { at: at.id, key: "chart", dir: 1 };
      }}
    >
      {label}<span class="w-2 text-[9px] text-secondary" aria-hidden="true"
        >{dir === 0 ? "" : dir === 1 ? "▲" : "▼"}</span
      >
    </button>
  </th>
{/snippet}

<div class="space-y-2">
  <h3 class="text-sm font-semibold">
    {at.id === ""
      ? "Every table in the lake"
      : `${at.level === "table" ? "Columns of" : "Tables in"} ${at.id}`}
    <span class="ml-1 font-normal text-secondary">
      {plural(rows.length, at.level === "table" ? "column" : "table")}
    </span>
  </h3>

  <!-- Phones put all but the nulls and the size under the name; below lg so goes a row's note. -->
  <table class={[TABLE.table, "table-fixed"]}>
    <thead class={TABLE.head}>
      <tr>
        {#if at.level === "table"}
          {@render header("#", "chart", "w-10 max-sm:hidden")}
          {@render header("Column", "name", "")}
          <th scope="col" class={[TABLE.th, "w-28 max-sm:hidden"]}>Type</th>
          {@render header("Nulls", "nulls", "w-[4.5rem]")}
          <th scope="col" class={[TABLE.th, "w-44 max-sm:hidden"]}>Min / max</th>
          {@render header("On disk", "bytes", "w-20 sm:w-36")}
        {:else}
          {@render header("Table", "name", "")}
          {@render header("Columns", "columns", "w-24 max-sm:hidden")}
          {@render header("Rows", "rows", "w-28 max-sm:hidden")}
          {@render header("On disk", "bytes", "w-20 sm:w-36")}
          {@render header("Files", "files", "w-16 max-sm:hidden")}
        {/if}
        {#if !silent}
          <!-- As wide as the rail above it. -->
          <th
            scope="col"
            class="w-80 border-l border-hairline py-1.5 pr-2 pl-4 text-left font-medium max-lg:hidden"
            >Notes</th
          >
        {/if}
      </tr>
    </thead>
    <tbody>
      {#each rows.slice(page * PAGE, page * PAGE + PAGE) as t (t.key)}
        {@const n = t.node.data}
        {@const selected = t.key === selectedKey}
        <tr
          class={[
            TABLE.row,
            "align-top hover:bg-wash",
            selected ? "bg-track font-medium" : t.key === subjectKey && "bg-wash",
          ]}
          onpointerenter={() => {
            onhighlight(t.key);
          }}
          onpointerleave={() => {
            onhighlight(undefined);
          }}
        >
          {#if t.kind === "column"}
            <td class={[TABLE.num, "text-secondary max-sm:hidden"]}>{t.column.ordinal}</td>
          {/if}
          <td class={TABLE.td}>
            <span class="flex min-w-0 items-baseline gap-1.5">
              <button
                type="button"
                class="cursor-pointer truncate text-left font-mono hover:underline max-sm:break-all max-sm:whitespace-normal"
                title={t.kind === "column" ? t.column.name : n.id}
                aria-pressed={t.kind === "column" ? selected : undefined}
                onclick={() => {
                  onact(t);
                }}
                onfocus={() => {
                  onhighlight(t.key);
                }}
                onblur={() => {
                  onhighlight(undefined);
                }}
              >
                {#if t.kind === "node"}
                  <Swatch paint={n.paint} />
                  <span class="text-secondary">{relativePath(n, at)}</span>{/if}{nameOf(t)}</button
              >
              {#if t.kind === "column" && t.column.partitionKey}
                <span class="shrink-0 rounded bg-track px-1 text-[10px] text-tinted uppercase"
                  >partition</span
                >
              {/if}
            </span>
            <span
              class="line-clamp-3 text-[12px] font-normal wrap-anywhere whitespace-normal text-secondary sm:hidden"
              >{t.kind === "column"
                ? `${t.column.type} · ${[...new Set([t.column.min, t.column.max])].join(" to ")}`
                : `${plural(n.totals.columns, "column")} · ${plural(n.totals.rows, "row")} · ${plural(n.totals.files, "file")}`}</span
            >
            <span class="block text-[12.5px] leading-snug font-normal whitespace-normal lg:hidden"
              >{noteOf(t)}</span
            >
          </td>
          {#if t.kind === "column"}
            {@const c = t.column}
            <td
              class={[TABLE.td, "truncate font-mono text-[12px] text-secondary max-sm:hidden"]}
              title={c.type}>{c.type}</td
            >
            <td class={[TABLE.num, !c.nullable && "text-secondary"]}>{nullShare(c)}</td>
            <td class={[TABLE.td, "font-mono text-[12px] max-sm:hidden"]}>
              {#each new Set([c.min, c.max]) as stat (stat)}
                <span
                  class={["block truncate", stat === "—" && "text-secondary"]}
                  title={statTitle(stat)}>{stat}</span
                >
              {/each}
            </td>
          {:else}
            <td class={[TABLE.num, "max-sm:hidden"]}>{formatCount(n.totals.columns)}</td>
            <td class={[TABLE.num, "max-sm:hidden"]}>{formatCount(n.totals.rows)}</td>
          {/if}
          <td class={TABLE.num}>
            {formatBytes(bytesOf(t))}
            {#if bars}
              <!-- Neutral: the source's colour is on the row's swatch. -->
              <span
                class="ml-1 inline-block h-1 w-12 overflow-hidden rounded-full bg-track align-middle max-sm:hidden"
              >
                <span
                  class="block h-full"
                  style:width="{(bytesOf(t) / largest) * 100}%"
                  style:background-color={INK.mixed}
                ></span>
              </span>
            {/if}
          </td>
          {#if t.kind === "node"}
            <td class={[TABLE.num, "max-sm:hidden"]}>{formatCount(n.totals.files)}</td>
          {/if}
          {#if !silent}
            <td class="border-l border-hairline py-1.5 pr-2 pl-4 leading-snug max-lg:hidden"
              >{noteOf(t)}</td
            >
          {/if}
        </tr>
      {/each}
    </tbody>
  </table>

  {#if rows.length > PAGE}
    <nav
      aria-label="Listing pages"
      class="flex flex-wrap items-center justify-end gap-1 text-sm tabular-nums"
    >
      <span class="mr-2 text-secondary">
        {page * PAGE + 1}–{Math.min(rows.length, page * PAGE + PAGE)} of {rows.length}
      </span>
      {#each { length: Math.ceil(rows.length / PAGE) }, i (i)}
        <button
          type="button"
          class={[
            "min-w-7 cursor-pointer rounded px-1.5 py-0.5",
            i === page ? "bg-ink text-surface" : "hover:bg-wash",
          ]}
          aria-current={i === page ? "page" : undefined}
          onclick={() => {
            page = i;
            shown = { rows, page };
          }}>{i + 1}</button
        >
      {/each}
    </nav>
  {/if}
</div>
