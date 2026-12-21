<script lang="ts">
  import { untrack } from "svelte";
  import type { ColumnInfo, Stat } from "../catalog";
  import { formatBytes, formatCount, plural } from "../format";
  import type { TableNode } from "../hierarchy";
  import { INK } from "../palette";
  import Swatch from "../Swatch.svelte";
  import { TABLE } from "../ui";
  import { storageKey, type ColumnStorage, type Load, type Storage } from "./load";
  import {
    columnKey,
    named,
    nullFraction,
    nullShare,
    relativePath,
    stat,
    statTitle,
    type Node,
  } from "./model";

  // The explorer's listing: the tables under the focus, or an open table's columns, 20 to a page.
  let {
    focus,
    storage,
    selectedColumn,
    subjectKey,
    onopen,
    onselect,
    onhighlight,
  }: {
    focus: Node;
    storage: Load<Storage>;
    selectedColumn: number | undefined;
    /** The band pointed at on the chart: its row is tinted */
    subjectKey: string;
    onopen: (id: string) => void;
    onselect: (columnId: number) => void;
    onhighlight: (key: string | undefined) => void;
  } = $props();

  const PAGE = 20;

  type TableKey = "chart" | "name" | "columns" | "rows" | "bytes" | "files";
  type ColumnKey = "chart" | "name" | "nulls" | "bytes";
  interface Sort<K> {
    readonly key: K;
    /** 1 ascending, -1 descending */
    readonly dir: 1 | -1;
  }
  interface TableRow {
    readonly key: string;
    readonly table: TableNode;
    /** Schema path below the focus, with a trailing dot: "bls.qcew." at the `data` focus */
    readonly rel: string;
  }
  interface ColumnRow {
    readonly key: string;
    readonly column: ColumnInfo;
    readonly storage: ColumnStorage | undefined;
  }

  const at = $derived(focus.data);
  const inlined = $derived(at.totals.files === 0);
  const tableRows = $derived(
    focus.leaves().flatMap((n): TableRow[] => {
      const t = n.data;
      return t.level === "table" ? [{ key: t.id, table: t, rel: relativePath(t, at) }] : [];
    }),
  );
  const columnRows = $derived(
    at.level === "table"
      ? at.table.columns.map((c): ColumnRow => ({
          key: columnKey(at, c.id),
          column: c,
          storage:
            storage.state === "ready"
              ? storage.value.get(storageKey(at.table.id, c.id))
              : undefined,
        }))
      : [],
  );

  // Each sort belongs to the focus it was made under, so a new focus starts in chart order.
  let tableSort = $derived<Sort<TableKey> & { readonly focus: string }>({
    key: "chart",
    dir: 1,
    focus: at.id,
  });
  let columnSort = $derived<Sort<ColumnKey> & { readonly focus: string }>({
    key: "chart",
    dir: 1,
    focus: at.id,
  });

  const byTable: Record<TableKey, (r: TableRow) => number | string> = {
    chart: () => 0,
    name: (r) => `${r.rel}${r.table.name}`,
    columns: (r) => r.table.totals.columns,
    rows: (r) => r.table.totals.rows,
    bytes: (r) => r.table.totals.bytes,
    files: (r) => r.table.totals.files,
  };
  const byColumn: Record<ColumnKey, (r: ColumnRow) => number | string> = {
    chart: (r) => r.column.ordinal,
    name: (r) => r.column.name,
    nulls: (r) => nullFraction(r.column, r.storage, inlined),
    bytes: (r) => r.storage?.bytes ?? -1,
  };
  function sorted<R>(rows: readonly R[], value: (r: R) => number | string, dir: 1 | -1): R[] {
    return [...rows].sort((a, b) => {
      const [x, y] = [value(a), value(b)];
      return (
        dir *
        (typeof x === "number" && typeof y === "number"
          ? x - y
          : String(x).localeCompare(String(y)))
      );
    });
  }
  const tables = $derived(sorted(tableRows, byTable[tableSort.key], tableSort.dir));
  const columns = $derived(sorted(columnRows, byColumn[columnSort.key], columnSort.dir));
  const count = $derived(at.level === "table" ? columns.length : tables.length);
  const pages = $derived(Math.max(1, Math.ceil(count / PAGE)));
  /** No listed row on any page has a note: the Notes column folds away */
  const silent = $derived(
    at.level === "table"
      ? columnRows.every((r) => r.column.comment === "")
      : tableRows.every((r) => r.table.comment.headline === ""),
  );

  // The page turns to a column when it becomes selected (from the chart, the rail, a link or the
  // search); clearing the selection keeps the page. A new focus or sort starts at the first page.
  // Storage landing reorders columns only under a storage sort, so only then may it move the page.
  let shown = { view: "", page: 0 };
  let page = $derived.by(() => {
    const sort = at.level === "table" ? columnSort : tableSort;
    const view = `${at.id}\u0000${sort.key}\u0000${String(sort.dir)}`;
    const id = selectedColumn;
    const rows =
      columnSort.key === "nulls" || columnSort.key === "bytes" ? columns : untrack(() => columns);
    const hit =
      at.level === "table" && id !== undefined ? rows.findIndex((r) => r.column.id === id) : -1;
    const next = hit >= 0 ? Math.floor(hit / PAGE) : view === shown.view ? shown.page : 0;
    shown = { view, page: next };
    return next;
  });
  function turn(to: number) {
    page = to;
    shown = { view: shown.view, page: to };
  }

  const maxTableBytes = $derived(Math.max(0, ...tableRows.map((r) => r.table.totals.bytes)));
  // Bars against the largest table say nothing when it dwarfs the rest (lar is 14 GB, the median
  // table a few MB): past 100 times the median they are left out and the bytes speak alone.
  const tableBars = $derived.by(() => {
    const sizes = tableRows
      .map((r) => r.table.totals.bytes)
      .filter((b) => b > 0)
      .sort((a, b) => a - b);
    const median = sizes[Math.floor(sizes.length / 2)] ?? 0;
    return median > 0 && maxTableBytes / median <= 100;
  });
  const maxColumnBytes = $derived(Math.max(0, ...columnRows.map((r) => r.storage?.bytes ?? 0)));

  function toggle<K extends string>(sort: Sort<K>, key: K, numeric: boolean): Sort<K> {
    return sort.key === key
      ? { key, dir: sort.dir === 1 ? -1 : 1 }
      : { key, dir: numeric ? -1 : 1 };
  }
  /** The Table header cycles chart order, name ascending, name descending, chart order. */
  const cycleName = (sort: Sort<TableKey>): Sort<TableKey> =>
    sort.key !== "name"
      ? { key: "name", dir: 1 }
      : sort.dir === 1
        ? { key: "name", dir: -1 }
        : { key: "chart", dir: 1 };
  const ariaSort = (active: boolean, dir: 1 | -1) =>
    active ? (dir === 1 ? "ascending" : "descending") : undefined;
  const glyph = (active: boolean, dir: 1 | -1) => (active ? (dir === 1 ? "▲" : "▼") : "");
  const rowTint = (key: string, selected: boolean) =>
    selected ? "bg-track font-medium" : key === subjectKey ? "bg-wash" : "";
</script>

<!-- Phones drop the bars, Files and Type so the rest fits without scrolling sideways. -->
{#snippet header(
  label: string,
  active: boolean,
  dir: 1 | -1,
  onclick: () => void,
  right = false,
  narrow = true,
)}
  <th
    scope="col"
    aria-sort={ariaSort(active, dir)}
    class={[right ? TABLE.thNum : TABLE.th, !narrow && "max-sm:px-0"]}
  >
    <button
      type="button"
      class={[
        "inline-flex cursor-pointer items-center gap-1 font-medium hover:underline",
        right && "flex-row-reverse",
        !narrow && "max-sm:hidden",
      ]}
      {onclick}
    >
      {label}<span class="w-2 text-[9px] text-secondary" aria-hidden="true"
        >{glyph(active, dir)}</span
      >
    </button>
  </th>
{/snippet}

<!-- Neutral: the source's colour is on the row's swatch, and one open table has only one source. -->
{#snippet bar(value: number, max: number)}
  <span
    class="inline-block h-1 w-12 shrink-0 overflow-hidden rounded-full max-sm:hidden"
    style:background-color={INK.track}
  >
    <span
      class="block h-full rounded-full"
      style:width="{max > 0 ? (value / max) * 100 : 0}%"
      style:background-color={INK.mixed}
    ></span>
  </span>
{/snippet}

<!-- Notes sit in their own lane under the rail on wide screens, on a line under the row otherwise;
     with no note on any row the lane folds to nothing. Narrowed columns keep their (empty,
     zero-width) cells so the table's grid never shifts. -->
{#snippet notesHeader()}
  <th
    scope="col"
    class={[
      "py-1.5 text-left font-medium",
      !silent && "lg:border-l lg:border-hairline lg:pr-2 lg:pl-4",
    ]}><span class={silent ? "sr-only" : "max-lg:hidden"}>Notes</span></th
  >
{/snippet}
{#snippet noteCell(note: string)}
  <td
    class={[
      "py-1.5 align-top leading-snug",
      !silent && "lg:border-l lg:border-hairline lg:pr-2 lg:pl-4",
    ]}
  >
    <span class="max-lg:hidden">{note}</span>
  </td>
{/snippet}
{#snippet noteRow(note: string, span: number, tint: string)}
  {#if note !== ""}
    <tr class={["border-b border-hairline lg:hidden", tint]}>
      <td colspan={span} class="px-2 pb-1.5 text-[12.5px] leading-snug font-normal">{note}</td>
    </tr>
  {/if}
{/snippet}
{#snippet range(min: Stat, max: Stat)}
  {#each stat(min) === stat(max) ? [min] : [min, max] as s, i (i)}
    <span class={["block truncate", s.kind === "none" && "text-secondary"]} title={statTitle(s)}
      >{stat(s)}</span
    >
  {/each}
{/snippet}

<div class="space-y-2">
  <div>
    <div class="flex items-baseline gap-2">
      <h3 class="text-sm font-semibold">
        {at.id === ""
          ? "Every table in the lake"
          : at.level === "table"
            ? `Columns of ${at.id}`
            : `Tables in ${named(at)}`}
      </h3>
      <span class="text-sm text-secondary">
        {at.level === "table" ? plural(count, "column") : plural(count, "table")}
      </span>
    </div>
    {#if silent && count > 0}
      <p class="text-sm text-secondary">
        The catalog has no comments on {at.level === "table" ? "these columns" : "these tables"}.
      </p>
    {/if}
  </div>

  <div class="overflow-x-auto">
    <table class={[TABLE.table, "min-w-[26rem] table-fixed lg:min-w-0"]}>
      {#if at.level === "table"}
        {@const sort = columnSort}
        <colgroup>
          <col class="w-10" />
          <col />
          <col class="w-0 sm:w-28" />
          <col class="w-[4.5rem]" />
          <col class="w-32 sm:w-44" />
          <col class={inlined ? "w-40" : "w-20 sm:w-32"} />
          <col class={silent ? "w-0" : "w-0 lg:w-80"} />
        </colgroup>
        <thead class={TABLE.head}>
          <tr>
            {@render header(
              "#",
              sort.key === "chart",
              sort.dir,
              () => {
                columnSort = { ...toggle(sort, "chart", false), focus: sort.focus };
              },
              true,
            )}
            {@render header("Column", sort.key === "name", sort.dir, () => {
              columnSort = { ...toggle(sort, "name", false), focus: sort.focus };
            })}
            <th scope="col" class={[TABLE.th, "max-sm:px-0"]}>
              <span class="max-sm:hidden">Type</span>
            </th>
            {@render header(
              "Nulls",
              sort.key === "nulls",
              sort.dir,
              () => {
                columnSort = { ...toggle(sort, "nulls", true), focus: sort.focus };
              },
              true,
            )}
            <th scope="col" class={TABLE.th}>Min / max</th>
            {@render header(
              "On disk",
              sort.key === "bytes",
              sort.dir,
              () => {
                columnSort = { ...toggle(sort, "bytes", true), focus: sort.focus };
              },
              true,
            )}
            {@render notesHeader()}
          </tr>
        </thead>
        <tbody>
          {#each columns.slice(page * PAGE, page * PAGE + PAGE) as row (row.key)}
            {@const c = row.column}
            {@const selected = c.id === selectedColumn}
            {@const tint = rowTint(row.key, selected)}
            <tr
              class={[
                "hover:bg-wash",
                c.comment === "" ? TABLE.row : "lg:border-b lg:border-hairline",
                tint,
              ]}
              onpointerenter={() => {
                onhighlight(row.key);
              }}
              onpointerleave={() => {
                onhighlight(undefined);
              }}
            >
              <td class={[TABLE.num, "align-top text-secondary"]}>{c.ordinal}</td>
              <td class={[TABLE.td, "align-top"]}>
                <span class="flex min-w-0 items-baseline gap-1.5">
                  <button
                    type="button"
                    class="cursor-pointer truncate text-left font-mono hover:underline"
                    title={c.name}
                    aria-pressed={selected}
                    onclick={() => {
                      onselect(c.id);
                    }}
                    onfocus={() => {
                      onhighlight(row.key);
                    }}
                    onblur={() => {
                      onhighlight(undefined);
                    }}>{c.name}</button
                  >
                  {#if c.partitionKey}
                    <span
                      class="shrink-0 rounded bg-track px-1 text-[10px] font-normal text-tinted uppercase"
                      >partition</span
                    >
                  {/if}
                </span>
              </td>
              <td
                class={[
                  TABLE.td,
                  "truncate align-top font-mono text-[12px] text-secondary max-sm:px-0",
                ]}
                title={c.type}><span class="max-sm:hidden">{c.type}</span></td
              >
              <td class={[TABLE.num, "align-top", !c.nullable && "text-secondary"]}
                >{nullShare(c, row.storage, storage, inlined)}</td
              >
              <td class={[TABLE.td, "align-top font-mono text-[12px]"]}
                >{@render range(c.min, c.max)}</td
              >
              <td class={[TABLE.num, "align-top"]}>
                {#if inlined}
                  <span class="text-secondary">inline in the catalog</span>
                {:else if storage.state === "loading"}
                  …
                {:else if row.storage === undefined}
                  <span class="text-secondary">—</span>
                {:else}
                  <span class="inline-flex items-center gap-2">
                    {formatBytes(row.storage.bytes)}
                    {@render bar(row.storage.bytes, maxColumnBytes)}
                  </span>
                {/if}
              </td>
              {@render noteCell(c.comment)}
            </tr>
            {@render noteRow(c.comment, 7, tint)}
          {/each}
        </tbody>
      {:else}
        {@const sort = tableSort}
        <colgroup>
          <col />
          <col class="w-20" />
          <col class="w-28" />
          <col class="w-40" />
          <col class="w-0 sm:w-16" />
          <col class={silent ? "w-0" : "w-0 lg:w-80"} />
        </colgroup>
        <thead class={TABLE.head}>
          <tr>
            {@render header("Table", sort.key === "name", sort.dir, () => {
              tableSort = { ...cycleName(sort), focus: sort.focus };
            })}
            {@render header(
              "Columns",
              sort.key === "columns",
              sort.dir,
              () => {
                tableSort = { ...toggle(sort, "columns", true), focus: sort.focus };
              },
              true,
            )}
            {@render header(
              "Rows",
              sort.key === "rows",
              sort.dir,
              () => {
                tableSort = { ...toggle(sort, "rows", true), focus: sort.focus };
              },
              true,
            )}
            {@render header(
              "On disk",
              sort.key === "bytes",
              sort.dir,
              () => {
                tableSort = { ...toggle(sort, "bytes", true), focus: sort.focus };
              },
              true,
            )}
            {@render header(
              "Files",
              sort.key === "files",
              sort.dir,
              () => {
                tableSort = { ...toggle(sort, "files", true), focus: sort.focus };
              },
              true,
              false,
            )}
            {@render notesHeader()}
          </tr>
        </thead>
        <tbody>
          {#each tables.slice(page * PAGE, page * PAGE + PAGE) as row (row.key)}
            {@const t = row.table}
            {@const tint = rowTint(row.key, false)}
            <tr
              class={[
                "hover:bg-wash",
                t.comment.headline === "" ? TABLE.row : "lg:border-b lg:border-hairline",
                tint,
              ]}
              onpointerenter={() => {
                onhighlight(row.key);
              }}
              onpointerleave={() => {
                onhighlight(undefined);
              }}
            >
              <td class={[TABLE.td, "align-top"]}>
                <span class="flex min-w-0 items-center gap-1.5">
                  <Swatch paint={t.paint} />
                  <button
                    type="button"
                    class="cursor-pointer truncate text-left font-mono hover:underline"
                    title={t.id}
                    onclick={() => {
                      onopen(row.key);
                    }}
                    onfocus={() => {
                      onhighlight(row.key);
                    }}
                    onblur={() => {
                      onhighlight(undefined);
                    }}><span class="text-secondary">{row.rel}</span>{t.name}</button
                  >
                </span>
              </td>
              <td class={[TABLE.num, "align-top"]}>{formatCount(t.totals.columns)}</td>
              <td class={[TABLE.num, "align-top"]}>{formatCount(t.totals.rows)}</td>
              <td class={[TABLE.num, "align-top"]}>
                {#if t.totals.files === 0}
                  <span class="text-secondary">inline in the catalog</span>
                {:else if tableBars}
                  <span class="inline-flex items-center gap-2">
                    {formatBytes(t.totals.bytes)}
                    {@render bar(t.totals.bytes, maxTableBytes)}
                  </span>
                {:else}
                  {formatBytes(t.totals.bytes)}
                {/if}
              </td>
              <td class={[TABLE.num, "align-top max-sm:px-0"]}>
                <span class="max-sm:hidden">{formatCount(t.totals.files)}</span>
              </td>
              {@render noteCell(t.comment.headline)}
            </tr>
            {@render noteRow(t.comment.headline, 6, tint)}
          {/each}
        </tbody>
      {/if}
    </table>
  </div>

  {#if pages > 1}
    <nav aria-label="Listing pages" class="flex flex-wrap items-center justify-end gap-2 text-sm">
      <span class="mr-2 text-secondary tabular-nums">
        {formatCount(page * PAGE + 1)}–{formatCount(Math.min(count, page * PAGE + PAGE))} of {formatCount(
          count,
        )}
      </span>
      <button
        type="button"
        class="cursor-pointer rounded border border-axis px-2 py-0.5 hover:bg-wash disabled:cursor-default disabled:border-hairline disabled:text-axis disabled:hover:bg-transparent"
        disabled={page === 0}
        onclick={() => {
          turn(page - 1);
        }}>Previous</button
      >
      {#if pages <= 9}
        {#each { length: pages }, i (i)}
          <button
            type="button"
            class={[
              "min-w-7 cursor-pointer rounded px-1.5 py-0.5 tabular-nums",
              i === page ? "bg-ink text-surface" : "hover:bg-wash",
            ]}
            aria-current={i === page ? "page" : undefined}
            onclick={() => {
              turn(i);
            }}>{i + 1}</button
          >
        {/each}
      {/if}
      <button
        type="button"
        class="cursor-pointer rounded border border-axis px-2 py-0.5 hover:bg-wash disabled:cursor-default disabled:border-hairline disabled:text-axis disabled:hover:bg-transparent"
        disabled={page >= pages - 1}
        onclick={() => {
          turn(page + 1);
        }}>Next</button
      >
    </nav>
  {/if}
</div>
