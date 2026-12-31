<script lang="ts">
  import { formatCount, formatPercent, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import type { GroupId } from "./groups";
  import { loadGroups, TIES, type Entity, type Group, type Groups } from "./load";
  import { countryOf, inWords } from "./words";

  let { position }: { position: number } = $props();

  const load = loadGroups();
  /** The groups once read, for the figures in the title; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Groups>();
  load.then(
    (groups) => {
      read = groups;
    },
    () => undefined,
  );
  let picked = $state<GroupId>("standard-chartered");
  /** The one picked, or, had its head left the register, the first there is. */
  const shown = ({ groups }: Groups): Group | undefined =>
    groups.find((g) => g.id === picked) ?? groups[0];

  // The two figures the title sets against each other: the publish of 2026-12-30's until it is read.
  const sizes = $derived.by(() => {
    const of = (id: GroupId, entities: number, levels: number) => {
      const group = read?.groups.find((g) => g.id === id);
      return group === undefined
        ? { entities, levels }
        : { entities: group.entities.length, levels: group.levels };
    };
    return { flat: of("siemens", 606, 3), deep: of("standard-chartered", 237, 9) };
  });
  const title = $derived(
    `Siemens' ${formatCount(sizes.flat.entities)} entities go ${inWords(sizes.flat.levels)} levels deep; Standard Chartered's ${formatCount(sizes.deep.entities)} go ${inWords(sizes.deep.levels)}`,
  );

  const kind = (e: Entity): string =>
    e.category === "FUND" ? "Fund" : e.category === "BRANCH" ? "Branch" : "Company or other";
  const lei = (e: Entity): string =>
    e.status === "ISSUED" ? "Current" : e.status === "LAPSED" ? "Lapsed" : "Other";

  /** What a name must hold to be counted as housing, for the largest hub of Bank of America. */
  const HOUSING = /apartment|housing|home|residen|senior|tax credit|affordable/i;

  const words = (all: Groups, group: Group): { caption: string[]; detail: string[] } => {
    const total = all.depths.reduce((sum, d) => sum + d.groups, 0);
    const one = all.depths.find((d) => d.levels === 1)?.groups ?? 0;
    const most = all.depths.at(-1);
    const hub = group.entities.toSorted((a, b) => b.children.length - a.children.length)[0];
    const housed = hub?.children.filter((c) => HOUSING.test(c.name)).length ?? 0;
    return {
      caption: [
        "An entity is drawn once, though it may report several ties: under its direct parent if that is in the group, else its umbrella fund, master fund, manager or head office. The direct parent is the lowest entity whose consolidated accounts include it. Dots are sized to fit each group, so their size compares nothing.",
        ...(group.leftOut === 0
          ? []
          : [
              group.leftOut === 1
                ? `Another entity names ${group.head.name} as ultimate parent and is not drawn, as no chain of parents joins it to the group.`
                : `Another ${formatCount(group.leftOut)} entities name ${group.head.name} as ultimate parent and are not drawn, as no chain of parents joins them to the group.`,
            ]),
      ],
      detail: [
        ...(most === undefined
          ? []
          : [
              `The register holds ${formatCount(total)} groups, counted by their heads: entities named as a direct parent that name none. ${formatCount(one)} of them (${formatPercent(one / total)}) have one level under the head, and ${inWords(most.groups)} ${most.groups === 1 ? "has" : "have"} ${inWords(most.levels)}, the most there are.`,
            ]),
        `${formatCount(group.lapsed)} of the ${formatCount(group.entities.length)} entities have an LEI that was not renewed, and are drawn like the rest.`,
        ...(group.id === "bank-of-america" && hub !== undefined
          ? [
              `${formatCount(housed)} of the ${formatCount(hub.children.length)} entities directly under ${hub.name} have a word for housing in their name: apartments, housing, homes, residence, senior, affordable or tax credit.`,
            ]
          : []),
      ],
    };
  };
</script>

<!-- The height is the chart's with the six small drawings over it, in one row or, to 900 px, two. -->
<Frame
  kind="gleif"
  {position}
  {title}
  deck="Each dot is an entity with an LEI: small ones sit round their parent, larger ones have others round them and a line to their own; a fund's may be its umbrella, master fund or manager."
  {load}
  what="the entities of six groups"
  height="clamp(790px, calc((900px - 100vw) * 1000), calc(712px + 39vw))"
  note="A parent is one whose consolidated accounts include the child, so a holding company that draws up none is skipped and a group can look flatter than it is. Entities without an LEI are missing."
>
  {#snippet children(all: Groups)}
    {@const group = shown(all)}
    {#if group !== undefined}
      <Chart groups={all.groups} {group} bind:picked />
    {/if}
  {/snippet}
  {#snippet table(all: Groups)}
    {@const group = shown(all)}
    {#if group !== undefined}
      <TableView
        summary="{plural(group.entities.length, 'entity', 'entities')} of {group.label}"
        {...words(all, group)}
      >
        <thead>
          <tr>
            <th>Entity</th>
            <th class="text-left">Country</th>
            <th class="text-left">Kind</th>
            <th>Level</th>
            <th class="text-left">Tie</th>
            <th class="text-left">To</th>
            <th>Directly under it</th>
            <th>At any level</th>
            <th class="text-left">LEI</th>
          </tr>
        </thead>
        <tbody>
          {#each group.entities.toSorted((a, b) => a.level - b.level || b.under - a.under || a.name.localeCompare(b.name)) as e (e.lei)}
            <tr>
              <td class="min-w-48">{e.name}</td>
              <td class="text-left whitespace-nowrap">{countryOf(e)}</td>
              <td class="text-left whitespace-nowrap">{kind(e)}</td>
              <td>{e.level}</td>
              <td class="text-left whitespace-nowrap"
                >{e.above === undefined ? "" : TIES[e.above.tie].label}</td
              >
              <td class="min-w-48 text-left">{e.above?.entity.name ?? ""}</td>
              <td>{formatCount(e.children.length)}</td>
              <td>{formatCount(e.under)}</td>
              <td class="text-left">{lei(e)}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Frame>
