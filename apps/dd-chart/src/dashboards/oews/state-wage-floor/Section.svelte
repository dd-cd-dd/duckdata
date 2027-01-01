<script lang="ts">
  import { LESS, MORE } from "../data";
  import { formatChange } from "../format";
  import Frame from "../Frame.svelte";
  import Panel from "./Panel.svelte";
  import { at, EDGE, formatHourly, loadFloor, MEASURES, type Floor, type Pointed } from "./load";

  const load = loadFloor();
  let pointed = $state.raw<Pointed>();
</script>

<Frame
  title="The lowest wages have drifted apart across states"
  deck="Hourly pay in the 50 states each May, not adjusted for inflation. A state's floor is its 10th percentile: a tenth of jobs pay less."
  {load}
  reading="every state's wages for every May"
  height="h-[736px] md:h-[448px]"
  summary={(f: Floor) => `${String(f.states.length)} states`}
>
  {#snippet children(f: Floor)}
    <ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
      {#each [["Highest", MORE], ["Lowest", LESS]] as const as [end, color] (end)}
        <li class="inline-flex items-center gap-1.5">
          <span class="on-white rounded-[2px] px-1 py-1.5">
            <span class="block h-0.5 w-3" style:background-color={color}></span>
          </span>
          {end}
          {EDGE} floors in {f.to}
        </li>
      {/each}
    </ul>
    <div class="grid gap-6 md:grid-cols-2">
      {#each MEASURES as [measure, label] (measure)}
        <Panel floor={f} {measure} title="{label}, $ an hour (log scale)" bind:pointed />
      {/each}
    </div>
  {/snippet}
  {#snippet table(f: Floor)}
    <thead>
      <tr>
        <th>State</th>
        {#each MEASURES as [measure, label] (measure)}
          <th>{label} {f.from}</th>
          <th>{label} {f.to}</th>
          <th>Change</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each [f.nation, ...f.states.toReversed()] as s (s.name)}
        {@const [p, q] = [at(s, f.from), at(s, f.to)]}
        <tr class={s === f.nation ? "font-semibold" : ""}>
          <td>{s.name}</td>
          {#each MEASURES as [m] (m)}
            <td>{p ? formatHourly(p[m]) : "–"}</td>
            <td>{q ? formatHourly(q[m]) : "–"}</td>
            <td>{p && q ? formatChange(q[m] / p[m]) : "–"}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
