<script lang="ts">
  // A chart's data as a table, closed until asked for. The first `text` columns are text, the
  // rest numbers. `active` is the key of the lit row, the one under the pointer, or "".
  let {
    summary,
    columns,
    rows,
    text = 1,
    active = $bindable(""),
  }: {
    /** "13 downturns": the summary reads "Table view (13 downturns)". */
    summary: string;
    columns: readonly string[];
    rows: readonly {
      readonly key: string;
      readonly cells: readonly string[];
      readonly strong?: boolean;
    }[];
    text?: number;
    active?: string;
  } = $props();
</script>

<details class="text-sm">
  <summary class="cursor-pointer select-none">Table view ({summary})</summary>
  <div class="mt-2 max-h-96 overflow-auto">
    <table class="w-full border-collapse text-[13px]">
      <thead class="sticky top-0 bg-surface">
        <tr class="border-b border-axis">
          {#each columns as column, i (i)}
            <th
              class={[
                "px-2 py-1.5 align-bottom font-medium",
                i < text ? "text-left" : "text-right",
              ]}>{column}</th
            >
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each rows as row (row.key)}
          <tr
            class={[
              "border-b border-hairline",
              row.strong && "font-semibold",
              active === row.key && "bg-track",
            ]}
            onpointerenter={() => (active = row.key)}
            onpointerleave={() => (active = "")}
          >
            {#each row.cells as cell, i (i)}
              <td
                class={[
                  "px-2 py-1.5",
                  i < text ? "min-w-40" : "text-right whitespace-nowrap tabular-nums",
                ]}>{cell}</td
              >
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
</details>
