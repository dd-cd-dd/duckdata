<script lang="ts">
  // How far the register reaches and where most of it is: every country and territory with an LEI
  // under its law, current or lapsed. The title and the words of the table are written from the rows.
  import { formatCount, formatPercent, formatPercentWhole } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { SIZED, loadWorld, type World } from "./load";

  let { position }: { position: number } = $props();

  const load = loadWorld();

  const headline = (w: Pick<World, "reach" | "topCurrent" | "current">): string =>
    `Current LEIs span ${formatCount(w.reach)} countries and territories, but ten places hold ${formatPercentWhole(w.topCurrent / w.current)}`;
  // As the data of 30 December 2026 gives it, until the rows are read; if they cannot be, words that
  // quote none of them.
  let title = $state(headline({ reach: 216, topCurrent: 1_425_443, current: 2_028_770 }));
  load.then(
    (w) => {
      title = headline(w);
    },
    () => {
      title = "The countries and territories whose law entities with an LEI are under";
    },
  );

  // Two things the page does not read, as the columns are large (19 to 31 MB): counted by hand in
  // the data of 30 December 2026, over the current and lapsed LEIs of the chart.
  /** Under Cayman law, and those of them whose headquarters address is in the United States. */
  const CAYMAN = { all: 45_403, american: 13_731 } as const;
  /** Under Chinese law and first registered in 2020 to 2022, and those of them that are current. */
  const CHINA = { all: 85_301, current: 474 } as const;

  const listed = new Intl.ListFormat("en-GB", { type: "conjunction" });

  const words = (w: World): { caption: string[]; detail: string[] } => ({
    caption: [
      `The place is the one whose law the entity is under, not where it is run from: on 30 December 2026, ${formatCount(CAYMAN.american)} of the ${formatCount(CAYMAN.all)} under Cayman law have their headquarters in the United States. ${formatCount(w.places.length)} countries and territories have a current or lapsed LEI, ${formatCount(w.reach)} a current one; Hong Kong, Jersey, Puerto Rico and others with a code of their own are counted separately.`,
      `Left out: ${formatCount(w.leftOut)} records that are retired, duplicate, annulled or pending. The last ${String(w.others.length)} rows are codes that belong to no country, and are not on the map.`,
    ],
    detail: [
      `In the ${formatCount(w.sized)} places with ${formatCount(SIZED)} LEIs or more, the median share that is current is ${formatPercentWhole(w.median)}. Of China's LEIs first registered in 2020 to 2022, ${formatCount(CHINA.current)} of ${formatCount(CHINA.all)} were current on 30 December 2026, ${formatPercent(CHINA.current / CHINA.all)}; the data does not say why the rest were not renewed.`,
      ...(w.absent.length === 0
        ? []
        : [
            `Members of the United Nations with no current or lapsed LEI under their law: ${listed.format(w.absent)}.`,
          ]),
    ],
  });
</script>

<Frame
  kind="gleif"
  {position}
  {title}
  deck="Each circle is a country or territory, its area the entities under its law that hold an LEI: blue where the LEI is current, grey where it has lapsed."
  {load}
  what="entities by country"
  height="460px"
  note="Lapsed means not renewed, not closed, and the counts follow who must hold an LEI as much as where business is. Circles are moved apart where they would overlap, and the smallest are enlarged."
>
  {#snippet children(world: World)}
    <Chart {world} />
  {/snippet}
  {#snippet table(world: World)}
    <TableView
      summary="{formatCount(world.places.length)} countries and territories"
      {...words(world)}
    >
      <thead>
        <tr>
          <th>Country or territory</th>
          <th>Current</th>
          <th>Lapsed</th>
          <th>Together</th>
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
