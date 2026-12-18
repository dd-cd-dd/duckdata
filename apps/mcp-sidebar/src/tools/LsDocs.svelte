<script lang="ts">
  // The listing as a terminal shows it, line for line what the model read: the command, then each
  // block's size, name and title. A file's name links to its docs page. The listing is bounded by
  // the docs (every file once), so it is drawn whole.
  import type { Listing } from "./ls_docs";

  let { args, shown }: { args: { paths: string[] }; shown: Listing } = $props();

  const quoted = (path: string): string =>
    /^[\w./*?{},[\]!:-]+$/.test(path) ? path : `'${path.replaceAll("'", `'\\''`)}'`;
</script>

<div class="mono">
  <p class="prompt">$ ls {args.paths.map(quoted).join(" ")}</p>
  {#each shown.missing as line (line)}
    <p class="note">{line}</p>
  {/each}
  {#each shown.blocks as block, i (i)}
    <div class="block">
      {#if block.kind === "dir"}<div class="heading">{block.dir}:</div>{/if}
      <div class="grid">
        {#each block.entries as entry (entry.name)}
          {#if entry.kind === "dir"}
            <span></span><span class="dir">{entry.name}/</span><span></span>
          {:else}
            <span class="size muted">{entry.file.bytes}</span>
            <a href={entry.file.url} target="_blank" rel="noreferrer" title={entry.file.url}
              >{entry.name}</a
            >
            <span class="title muted" title={entry.file.title}>{entry.file.title}</span>
          {/if}
        {/each}
      </div>
    </div>
  {/each}
</div>

<style>
  .block {
    margin-top: 8px;
  }
  .heading {
    font-weight: 600;
  }
  .grid {
    display: grid;
    grid-template-columns: max-content max-content minmax(0, 1fr);
    column-gap: 2ch;
  }
  .size {
    text-align: right;
  }
  .title {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  a {
    color: var(--color-text-info, LinkText);
    text-decoration: none;
  }
  a:hover {
    text-decoration: underline;
  }
  .dir {
    font-weight: 600;
  }
</style>
