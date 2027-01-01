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
  export interface TipText {
    /** The thing the pointer is on: a firm's short name, a quarter, a client name. */
    readonly title: string;
    /** A few words after it, not bold: "Jul to Sep 2026". */
    readonly sub?: string;
    readonly rows: readonly TipRow[];
  }
</script>

<script lang="ts">
  // What every tooltip on the page holds, inside a LayerChart `Tooltip.Root classes={ROOT}` or the
  // shared `Tip`: the thing in bold, then a few rows.
  let { title, sub, rows }: TipText = $props();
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
