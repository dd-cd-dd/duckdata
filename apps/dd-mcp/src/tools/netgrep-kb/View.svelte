<script lang="ts">
  // The page of rg output the agent was given, as rg prints it, with each match marked and each
  // path a link to the docs page it renders to.
  import { count, counted } from "../../answer";
  import type { Line, Shown } from "./view";

  let { shown, openLink }: { shown: Shown; openLink: (url: string) => void } = $props();

  /** A line's text cut at its matches, so each can be marked. */
  const pieces = (
    text: string,
    ranges: readonly { start: number; end: number }[],
  ): { text: string; hit: boolean }[] =>
    ranges
      .reduce<{ out: { text: string; hit: boolean }[]; at: number }>(
        ({ out, at }, { start, end }) => ({
          out: [
            ...out,
            { text: text.slice(at, start), hit: false },
            { text: text.slice(start, end), hit: true },
          ],
          at: end,
        }),
        { out: [], at: 0 },
      )
      .out.concat({ text: text.slice(ranges.at(-1)?.end ?? 0), hit: false })
      .filter((piece) => piece.text !== "");

  const sameFile = (a: Line | undefined, b: Line): boolean =>
    a !== undefined && a.kind !== "separator" && b.kind !== "separator" && a.file === b.file;
</script>

<p class="note">
  {shown.total === 0
    ? `Nothing to show from ${counted(shown.searched, "file")}.`
    : shown.lines.length === 0
      ? `Offset ${count(shown.offset)} is past the ${counted(shown.total, "line")} from ${counted(shown.searched, "file")}.`
      : `Lines ${count(shown.offset + 1)}–${count(shown.offset + shown.lines.length)} of ${count(shown.total)}, from ${counted(shown.searched, "file")}.`}
  {#if shown.missing.length > 0}
    No file under {shown.missing.join(", ")}.
  {/if}
</p>
<div class="out">
  {#each shown.lines as line, i (i)}
    <!-- A flex row, so the template's whitespace between its parts is not drawn. -->
    <div class="line">
      {#if line.kind === "separator"}
        <span class="dim">--</span>
      {:else}
        {#if sameFile(shown.lines[i - 1], line)}
          <span class="dim">{line.file.path}</span>
        {:else}
          <a
            href={line.file.url}
            title={line.file.title}
            onclick={(event) => {
              event.preventDefault();
              openLink(line.file.url);
            }}>{line.file.path}</a
          >
        {/if}
        {#if line.kind === "count"}
          <span>:{line.count}</span>
        {:else if line.kind !== "path"}
          {@const mark = line.kind === "match" ? ":" : "-"}
          <span class="dim">{mark}{line.line}{mark}</span>
          <span class="text"
            >{#each pieces(line.text, line.ranges) as piece, j (j)}{#if piece.hit}<mark
                  >{piece.text}</mark
                >{:else}{piece.text}{/if}{/each}</span
          >
        {/if}
      {/if}
    </div>
  {/each}
</div>

<style>
  .out {
    font:
      12px/1.4 ui-monospace,
      monospace;
  }
  .line {
    display: flex;
  }
  .line > * {
    flex: none;
    white-space: pre;
  }
  .line > .text {
    flex: 1;
    min-width: 0;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  a {
    color: LinkText;
  }
  .dim {
    color: GrayText;
  }
  mark {
    background: color-mix(in srgb, Highlight 40%, transparent);
    color: inherit;
  }
  .note {
    color: GrayText;
    margin: 0 0 8px;
  }
</style>
