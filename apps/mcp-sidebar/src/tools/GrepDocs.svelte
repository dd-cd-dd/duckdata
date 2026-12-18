<script lang="ts">
  // The search as a terminal shows it, line for line what the model read: the rg command, the
  // note (paths that named nothing, the page's place), then the page's lines with each match
  // marked. A page is at most 400 lines of at most 1,000 characters (grep_docs.ts), so it is
  // drawn whole.
  import { type Args, command, printed, type Shown } from "./grep_docs";

  let { args, shown }: { args: Args; shown: Shown } = $props();
  const lines = $derived(shown.lines.map(printed));

  /** A line's text cut at its hits: [text, marked] pieces. */
  const pieces = ({ text, hits }: ReturnType<typeof printed>): (readonly [string, boolean])[] => {
    const out: (readonly [string, boolean])[] = [];
    let at = 0;
    for (const [start, end] of hits) {
      if (start < at) continue;
      if (start > at) out.push([text.slice(at, start), false]);
      if (end > start) out.push([text.slice(start, end), true]);
      at = end;
    }
    if (at < text.length) out.push([text.slice(at), false]);
    return out;
  };
</script>

<div class="mono">
  <p class="prompt">$ {command(args, shown)}</p>
  {#if shown.note !== ""}<p class="note">{shown.note}</p>{/if}
  {#each lines as line, i (i)}
    <div class="line">
      <span class="muted">{line.prefix}</span
      >{#each pieces(line) as [text, marked], j (j)}{#if marked}<mark>{text}</mark
          >{:else}{text}{/if}{/each}
    </div>
  {/each}
</div>

<style>
  .line {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  mark {
    color: inherit;
    background: color-mix(in srgb, var(--color-text-warning, #b54708) 25%, transparent);
    border-radius: 2px;
  }
</style>
