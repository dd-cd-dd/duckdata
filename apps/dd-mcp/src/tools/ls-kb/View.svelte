<script lang="ts">
  // The listing as the agent got it, each file a link to the docs page it renders to, with its
  // title beside it (in the short form too: the user can read what the agent chose not to).
  import { count } from "../../answer";
  import type { Shown } from "./view";

  let { shown, openLink }: { shown: Shown; openLink: (url: string) => void } = $props();
</script>

{#each shown.missing as path (path)}
  <p class="missing">ls: cannot access '{path}': No such file or directory</p>
{/each}
{#each shown.sections as section, i (i)}
  <section>
    {#if section.kind === "dir" && shown.headed}
      <h2>{section.dir}:</h2>
    {/if}
    <ul>
      {#each section.entries as entry (entry.name)}
        <li>
          {#if entry.kind === "dir"}
            <span class="dir">{entry.name}/</span>
          {:else}
            <a
              href={entry.file.url}
              onclick={(event) => {
                event.preventDefault();
                openLink(entry.file.url);
              }}>{entry.name}</a
            >
            <span class="title">{entry.file.title}</span>
            <span class="size">{count(entry.file.bytes)} bytes</span>
          {/if}
        </li>
      {/each}
    </ul>
  </section>
{/each}

<style>
  section + section {
    margin-top: 10px;
  }
  h2 {
    font: inherit;
    font-weight: 600;
    margin: 0 0 4px;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    font-size: 13px;
  }
  li {
    display: flex;
    gap: 10px;
    align-items: baseline;
  }
  a,
  .dir {
    font-family: ui-monospace, monospace;
  }
  a {
    color: LinkText;
  }
  .dir {
    font-weight: 600;
  }
  .title {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .title,
  .size,
  .missing {
    color: GrayText;
  }
  .size {
    font-size: 12px;
    white-space: nowrap;
  }
</style>
