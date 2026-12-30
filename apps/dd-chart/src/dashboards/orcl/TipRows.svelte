<script module lang="ts">
  /** A row of a tooltip under its heading. */
  export interface TipRow {
    /** What the value is; alone, a sentence across the box. */
    readonly label: string;
    /** The value, right-aligned in tabular figures. */
    readonly value?: string;
    /** A swatch before the label, in the colour of the mark the row is about. */
    readonly colour?: string;
  }
</script>

<script lang="ts">
  // What every tooltip on the page holds: the thing in bold, then at most five rows, six with it.
  // Inside a LayerChart `Tooltip.Root classes={ROOT}` or the shared `Tip`.
  let {
    title,
    sub,
    rows,
  }: {
    /** The thing the pointer is on: a firm's short name, a quarter, a client name. */
    title: string;
    /** A few words after it, not bold: "Jul to Sep 2026". */
    sub?: string;
    rows: readonly TipRow[];
  } = $props();

  $effect(() => {
    if (import.meta.env.DEV && rows.length > 5)
      console.warn(`Tooltip "${title}" has ${String(rows.length + 1)} rows, over 6`);
  });
</script>

<p class="max-w-64 text-[13px] font-semibold whitespace-normal">
  {title}
  {#if sub !== undefined}<span class="font-normal text-secondary">{sub}</span>{/if}
</p>
{#if rows.length > 0}
  <table class="mt-1 w-full text-xs tabular-nums">
    <tbody>
      {#each rows as row, i (i)}
        <tr class="align-baseline">
          {#if row.value === undefined}
            <td colspan="2" class="max-w-64 whitespace-normal text-secondary">{row.label}</td>
          {:else}
            <td class="max-w-44 pr-3 whitespace-normal">
              {#if row.colour !== undefined}
                <span
                  class="mr-1 inline-block size-2.5 rounded-[2px]"
                  style:background-color={row.colour}
                ></span>
              {/if}{row.label}
            </td>
            <td class="text-right whitespace-nowrap">{row.value}</td>
          {/if}
        </tr>
      {/each}
    </tbody>
  </table>
{/if}
