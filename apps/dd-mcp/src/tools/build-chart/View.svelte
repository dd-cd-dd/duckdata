<script lang="ts">
  // The chart the run drew, moved from where it was measured into the view, and a download of it
  // as SVG where the host offers downloads (Claude asks the user first).
  import type { Shown } from "./chart";
  import { svgOf } from "./svg";

  let { shown }: { shown: Shown } = $props();
  const { box, release, host } = $derived(shown);
  let note = $state("");

  async function download(): Promise<void> {
    const svg = svgOf(box);
    if (host === undefined || svg === undefined) return;
    const { isError } = await host.downloadFile({
      contents: [
        {
          type: "resource",
          resource: { uri: "file:///chart.svg", mimeType: "image/svg+xml", text: svg },
        },
      ],
    });
    note = isError === true ? "The download was not made." : "";
  }
</script>

<figure
  {@attach (figure: HTMLElement) => {
    box.style.cssText = "";
    figure.append(box);
    return release;
  }}
></figure>
{#if host?.getHostCapabilities()?.downloadFile}
  <p>
    <button type="button" onclick={download}>Download SVG</button>
    {note}
  </p>
{/if}

<style>
  figure {
    margin: 12px 0 0;
  }
  p {
    color: GrayText;
  }
</style>
