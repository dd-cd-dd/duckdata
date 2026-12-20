<script lang="ts">
  import Frame from "../../palette/Frame.svelte";
  import Averages from "./Averages.svelte";
  import Grid from "./Grid.svelte";
  import { draw } from "./layout";
  import PageAndMarker from "./PageAndMarker.svelte";
  import SideBySide from "./SideBySide.svelte";

  // Drawn apart from the palette, so a change of colour moves nothing.
  const drawAll = () => [5, 6, 7].map(draw);
  let layouts = $state.raw(drawAll());
</script>

<Frame
  figure
  title="Colours against each other"
  deck="How far apart the colours are: on average, pair by pair, against the background and the marker, then as bubbles with space between them and bars almost touching. Places and heights are random."
>
  <Averages />
  <Grid />
  <PageAndMarker />
  <button
    type="button"
    class="cursor-pointer text-sm underline underline-offset-2"
    onclick={() => (layouts = drawAll())}>Shuffle the bubbles and bars</button
  >
  <div class="grid gap-x-8 gap-y-10 lg:grid-cols-3">
    {#each layouts as layout (layout.spots.length)}
      <SideBySide {layout} />
    {/each}
  </div>
</Frame>
