<script lang="ts">
  import { formatJobs } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Heatmap from "./Heatmap.svelte";
  import { formatGrowth, loadGrowth, ordered, type Growth, type Order } from "./model";

  const load = loadGrowth();
  let order = $state<Order>("growth");
</script>

<Frame
  title="The 2009 and 2020 downturns reached over four in five industries"
  deck="Change in each industry's annual average payroll jobs from the year before."
  {load}
  what="annual employment by industry"
  height="1182px"
>
  {#snippet controls()}
    <RadioGroup
      label="Rows"
      options={[
        { value: "growth", label: "Long-run growth" },
        { value: "supersector", label: "Grouped by supersector" },
      ]}
      bind:value={order}
    />
  {/snippet}
  {#snippet children(growth: Growth)}
    <Heatmap {growth} {order} />
  {/snippet}
  {#snippet table(growth: Growth)}
    <TableView
      summary="{growth.industries.length} industries"
      columns={[
        "Industry",
        "Supersector",
        `Jobs ${String(growth.first)}`,
        `Jobs ${String(growth.last)}`,
        "Change",
        "Years shrinking",
      ]}
      text={2}
      rows={ordered(growth, order).map((i) => {
        const [from, to] = [i.jobs.get(growth.first), i.jobs.get(growth.last)];
        return {
          key: i.code,
          cells: [
            i.name,
            i.supersector,
            from === undefined ? "–" : formatJobs(from),
            to === undefined ? "–" : formatJobs(to),
            i.longRun === undefined ? "–" : formatGrowth(i.longRun),
            i.shrinking,
          ],
        };
      })}
    />
  {/snippet}
</Frame>
