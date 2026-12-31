<script lang="ts">
  // How far the register reaches and where most of it is: every country and territory with an LEI
  // under its law, current or lapsed. The title is written from the rows.
  import { formatCount, formatPercent, formatPercentWhole, listed } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadWorld, type World } from "./load";

  let { position }: { position: number } = $props();

  const load = loadWorld();

  const title = (w?: World): string =>
    w === undefined
      ? "The countries and territories whose law entities with an LEI are under"
      : `Current LEIs span ${formatCount(w.reach)} countries and territories, but the ten with most LEIs hold ${formatPercentWhole(w.topShare)} of them`;
</script>

<Frame
  {position}
  {title}
  deck="A circle per country or territory, its area the LEIs of entities under its law: blue current, grey lapsed."
  {load}
  what="entities by country"
  height="460px"
  note="Counts follow who must hold an LEI as much as where business is. Circles are moved apart, and the smallest enlarged."
>
  {#snippet children(world: World)}
    <Chart {world} />
  {/snippet}
  {#snippet table(world: World)}
    <TableView
      summary="{formatCount(world.places.length)} countries and territories"
      caption="The place is the one whose law the entity is under, not where it is run from. Hong Kong, Jersey, Puerto Rico and others with a code of their own are counted separately. In {formatCount(
        world.places.length - world.reach,
      )} of the places every LEI has lapsed. Retired, duplicate, annulled and pending records are left out. The last {world
        .others.length} rows are codes of no country, and are not on the map."
      detail={world.absent.length === 0
        ? []
        : [`Members of the United Nations with no current or lapsed LEI: ${listed(world.absent)}.`]}
    >
      <thead>
        <tr>
          <th>Country or territory</th>
          <th>Current</th>
          <th>Lapsed</th>
          <th>LEIs</th>
          <th>Share current</th>
          <th>Share that are funds</th>
          <th>Share of all current</th>
        </tr>
      </thead>
      <tbody>
        {#each [...world.places, ...world.others] as p (p.code)}
          <tr>
            <td>{p.name}</td>
            <td>{formatCount(p.current)}</td>
            <td>{formatCount(p.lapsed)}</td>
            <td>{formatCount(p.total)}</td>
            <td>{formatPercent(p.current / p.total)}</td>
            <td>{formatPercent(p.funds / p.total)}</td>
            <td>{formatPercent(p.current / world.current, 2)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
