<script lang="ts">
  // The whole register as one treemap, split four ways. The words of each split are in words.ts.
  import { formatCount, plural } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { LOAD, SPLITS, type Group, type SplitId } from "./load";
  import { WORDS, formatShare } from "./words";

  let { position }: { position: number } = $props();

  let picked = $state<SplitId>("category");
  /** With the split's own id, as the chart of the last one stays until the next is read. */
  const read = async (id: SplitId) => ({ id, root: await LOAD[id]() });
  type Shown = Awaited<ReturnType<typeof read>>;
  const load = $derived(read(picked));
  const groups = (g: Group): number => g.inside.reduce((n, part) => n + 1 + groups(part), 0);
</script>

{#snippet rows(group: Group, holder: Group, all: number, depth: number)}
  <tr>
    <td style:padding-left="{0.5 + depth * 1.25}rem" class={[depth === 0 && "font-semibold"]}
      >{group.label}</td
    >
    <td>{formatCount(group.entities)}</td>
    <td>{formatShare(group.entities / holder.entities)}</td>
    <td>{formatShare(group.entities / all)}</td>
  </tr>
  {#each group.inside as part (part.id)}{@render rows(part, group, all, depth + 1)}{/each}
{/snippet}

<Frame
  {position}
  title={(shown?: Shown) =>
    shown === undefined
      ? "Every entity in the register, split four ways"
      : WORDS[shown.id].title(shown.root)}
  deck="Each tile's area is its number of entities, past or present holders of an LEI; one with parts opens on a click or Enter."
  {load}
  what="all entities by {picked}"
  height="566px"
  note={(shown?: Shown) => WORDS[shown?.id ?? picked].note}
>
  {#snippet controls()}
    <RadioGroup
      label="Split by"
      options={SPLITS.map((value) => ({ value, label: WORDS[value].name }))}
      bind:value={picked}
    />
  {/snippet}
  {#snippet children({ id, root }: Shown)}
    {#key id}
      <Chart {root} key={WORDS[id].key} />
    {/key}
  {/snippet}
  {#snippet table({ id, root }: Shown)}
    <TableView
      summary={plural(groups(root), "group")}
      caption={WORDS[id].caption(root)}
      detail={WORDS[id].detail}
    >
      <thead>
        <tr>
          <th>{WORDS[id].column}</th>
          <th>Entities</th>
          <th>Share of the group it is in</th>
          <th>Share of all</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>{root.label}</td>
          <td>{formatCount(root.entities)}</td>
          <td></td>
          <td>{formatShare(1)}</td>
        </tr>
        {#each root.inside as group (group.id)}{@render rows(group, root, root.entities, 0)}{/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
