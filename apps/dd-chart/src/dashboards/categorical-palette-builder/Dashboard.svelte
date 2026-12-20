<script lang="ts">
  import Page from "../palette/Page.svelte";
  import Builder from "./builder/Section.svelte";
  import Comparisons from "./comparisons/Section.svelte";
  import Tuning from "./tuning/Section.svelte";
</script>

<Page
  title="Categorical palette builder"
  intro="Build a palette of seven colours and see how far apart they are. Everything here follows the palette, its order, the figure background and the marker colour."
  other={{ route: "categorical-palette-examples", link: "See the palette on real charts" }}
>
  <Builder />
  <Tuning />
  <Comparisons />
</Page>
