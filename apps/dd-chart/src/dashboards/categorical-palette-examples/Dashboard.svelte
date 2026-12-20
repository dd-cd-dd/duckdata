<script lang="ts">
  import Page from "../palette/Page.svelte";
  import Distributions from "./distributions/Section.svelte";
  import StatesWeekdays from "./states-weekdays/Section.svelte";
</script>

<Page
  title="Categorical palette examples"
  intro="The palette at work on the kinds of charts that compare categories. Every chart follows the palette, its order, the figure background and the marker colour."
  other={{ route: "categorical-palette-builder", link: "Change the palette" }}
>
  <StatesWeekdays />
  <Distributions />
</Page>
