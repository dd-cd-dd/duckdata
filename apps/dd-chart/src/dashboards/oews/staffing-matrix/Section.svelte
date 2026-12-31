<script lang="ts">
  import { formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { EVERYWHERE, loadMatrix, type Matrix } from "./load";
</script>

<Frame
  title="Some industries run on one kind of work, others on many"
  deck={(may: string) =>
    `Percent of each sector's jobs in each occupation group, ${may}. The groups at the far right are at least ${formatPercent(EVERYWHERE)} of every sector. A dash is a share BLS did not publish.`}
  load={loadMatrix()}
  reading="staffing patterns by industry"
  height="h-[704px] md:h-[639px]"
>
  {#snippet children(matrix: Matrix)}
    <Chart {matrix} />
  {/snippet}
</Frame>
