<script lang="ts">
  import { YEAR } from "../data";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { loadMatrix, type Matrix } from "./load";

  const load = loadMatrix();
  /** The sector whose industries are shown under it, or "". */
  let open = $state("");
</script>

<Frame
  title="Some industries run on one kind of work, others on many"
  deck="Percent of each sector's jobs in May {YEAR} in each of the 22 major occupation groups. A dash is a share BLS did not publish."
  {load}
  reading="May {YEAR} staffing patterns by industry"
  height="h-[704px] md:h-[639px]"
>
  {#snippet children(matrix: Matrix)}
    <Chart {matrix} bind:open />
  {/snippet}
</Frame>
