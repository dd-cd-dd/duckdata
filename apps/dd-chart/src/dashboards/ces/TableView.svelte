<script lang="ts">
  // A chart's data as a table, closed until asked for. The first `text` columns are text, the
  // rest numbers. Given `onhover`, a row under the pointer is reported by key and `active` is lit.
  let {
    summary,
    columns,
    rows,
    text = 1,
    active,
    onhover,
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
    onhover?: (key: string | undefined) => void;
  } = $props();
</script>

<details class="text-sm">
  <summary class="cursor-pointer select-none">Table view ({summary})</summary>
  <div class="mt-2 max-h-96 overflow-auto">
    <table class="w-full border-collapse text-[13px]">
      <thead class="sticky top-0 bg-white">
        <tr class="border-b border-[#c2c2c2]">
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
              "border-b border-[#e7e7e7]",
              row.strong && "font-semibold",
              active === row.key ? "bg-[#ececec]" : "hover:bg-[#f5f5f5]",
            ]}
            onpointerenter={() => {
              onhover?.(row.key);
            }}
            onpointerleave={() => {
              onhover?.(undefined);
            }}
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
