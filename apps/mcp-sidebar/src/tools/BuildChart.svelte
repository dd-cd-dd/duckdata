<script lang="ts">
  // The code, then the element it returned, moved into the sidebar: it stays the code's, so a
  // chart it mounted keeps running there until the next call replaces this view.
  let { args, shown }: { args: { code: string }; shown: Element } = $props();
  const place = (target: HTMLElement): void => {
    target.replaceChildren(shown);
  };
</script>

<div class="view">
  <pre class="code">{args.code}</pre>
  <div class="chart" {@attach place}></div>
</div>

<style>
  .code {
    max-height: 8em;
    overflow: auto;
    margin-bottom: 6px;
    padding: 6px 8px;
    border-radius: 4px;
    background: var(--color-background-secondary, color-mix(in srgb, GrayText 10%, transparent));
  }
  .chart {
    width: 100%;
  }
</style>
