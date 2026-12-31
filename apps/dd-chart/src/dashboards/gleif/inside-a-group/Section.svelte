<script lang="ts">
  import { countryName } from "../data";
  import { formatCount, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import type { GroupId } from "./groups";
  import { loadGroups, TIES, type Group } from "./load";
  import { inWords } from "./words";

  let { position }: { position: number } = $props();

  const load = loadGroups();
  let picked = $state<GroupId>("standard-chartered");
  /** The one picked, or, had its head left the register, the first there is. */
  const shown = (groups: readonly Group[]): Group | undefined =>
    groups.find((g) => g.id === picked) ?? groups[0];

  const title = (groups?: readonly Group[]): string => {
    const flat = groups?.find((g) => g.id === "siemens");
    const deep = groups?.find((g) => g.id === "standard-chartered");
    return flat === undefined || deep === undefined
      ? "How six groups are built, from the parent at the top down"
      : `Siemens' ${formatCount(flat.entities.length)} entities go ${inWords(flat.levels)} levels deep; Standard Chartered's ${formatCount(deep.entities.length)} go ${inWords(deep.levels)}`;
  };

  const KINDS: ReadonlyMap<string, string> = new Map([
    ["FUND", "Fund"],
    ["BRANCH", "Branch"],
  ]);
</script>

<!-- The height is the chart's with the six small drawings over it, in one row or, to 900 px, two. -->
<Frame
  {position}
  {title}
  deck="Each dot is an entity with an LEI, clustered round its parent or joined to it by a line; a fund's parent here may be its umbrella, master fund or manager."
  {load}
  what="the entities of six groups"
  height="clamp(790px, calc((900px - 100vw) * 1000), calc(712px + 39vw))"
  note="A parent is one whose consolidated accounts include the child, so a holding company that draws up none is skipped and a group can look flatter than it is. Entities without an LEI are missing."
>
  {#snippet children(groups: readonly Group[])}
    {@const group = shown(groups)}
    {#if group !== undefined}
      <Chart {groups} {group} bind:picked />
    {/if}
  {/snippet}
  {#snippet table(groups: readonly Group[])}
    {@const group = shown(groups)}
    {#if group !== undefined}
      <TableView
        summary="{plural(group.entities.length, 'entity', 'entities')} of {group.label}"
        caption={[
          "An entity is drawn once: under its direct parent if that is in the group, else its umbrella fund, master fund, manager or head office. Dot sizes compare nothing.",
          ...(group.leftOut === 0
            ? []
            : [
                `Not drawn: ${plural(group.leftOut, "entity", "entities")} with ${group.head.name} as ultimate parent but no chain of parents up to it.`,
              ]),
        ]}
        detail={[
          `${formatCount(group.entities.filter((e) => e.lapsed).length)} of the ${formatCount(group.entities.length)} entities have an LEI that was not renewed, and are drawn like the rest.`,
        ]}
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
              <td class="min-w-40">{e.name}</td>
              <td class="text-left whitespace-nowrap">{countryName(e.country)}</td>
              <td class="text-left whitespace-nowrap"
                >{KINDS.get(e.category) ?? "Company or other"}</td
              >
              <td>{e.level}</td>
              <td class="text-left whitespace-nowrap"
                >{e.above === undefined ? "" : TIES[e.above.tie].label}</td
              >
              <td class="min-w-40 text-left">{e.above?.entity.name ?? ""}</td>
              <td>{formatCount(e.children.length)}</td>
              <td>{formatCount(e.under)}</td>
              <td class="text-left whitespace-nowrap">{e.lei}{e.lapsed ? ", lapsed" : ""}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Frame>
