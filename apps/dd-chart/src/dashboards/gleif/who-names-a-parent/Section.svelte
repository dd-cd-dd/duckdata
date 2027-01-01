<script lang="ts">
  import { formatCount, formatPercent, formatPercentWhole, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { LISTED, REASONS, SAYS, loadRegister, type Group, type Register } from "./load";

  let { position }: { position: number } = $props();

  const title = (r?: Register): string => {
    if (r === undefined) return "How many current LEIs name a parent, and what the others say";
    const { total, named, unnamed } = r.all.counts;
    const alike = Math.abs(unnamed / named - 1) < 0.1;
    return `1 in ${formatCount(Math.round(total / named))} current LEIs names a parent, and ${alike ? "as many again" : formatPercentWhole(unnamed / total)} have one they leave unnamed`;
  };
  const caption = ({ all: { counts } }: Register): string[] => [
    "A current LEI is one whose registration is ISSUED: renewed, and not lapsed or retired. Each is counted once, in the first column that holds: it names a direct or an ultimate accounting parent; it names none and gives a reason that means one exists; it names only a fund manager, umbrella, master fund or head office; it says there is none.",
    `The last three columns split those that say there is none by the first reason given for the direct parent; ${formatCount(counts.none - counts.people - counts.exempt - counts.unknown)} LEIs give no such reason. Which reason is given goes with the issuer of the LEI as well as the country.`,
    `Country is that of the law the entity is formed under. Countries with fewer than ${formatCount(LISTED)} current LEIs are in the last row; public bodies, branches and international bodies are too few for a bar.`,
  ];
</script>

{#snippet row({ label, counts }: Group)}
  <tr>
    <td class="whitespace-nowrap">{label}</td>
    <td>{formatCount(counts.total)}</td>
    {#each SAYS as says (says)}
      <td>{formatCount(counts[says])}</td>
      <td>{formatPercent(counts[says] / counts.total)}</td>
    {/each}
    {#each REASONS as { reason } (reason)}<td>{formatCount(counts[reason])}</td>{/each}
  </tr>
{/snippet}

<Frame
  {position}
  {title}
  deck="Current LEIs by what they say of a parent company; country bars are as tall as their number of LEIs, those most often with a parent, named or not, first."
  load={loadRegister()}
  what="what current LEIs say of a parent"
  height="842px"
  note="A parent is one whose accounts take in the entity, so having none does not mean having no owner. Entities report this themselves, and can only name a parent that has an LEI."
>
  {#snippet children(register: Register)}
    <Chart {register} />
  {/snippet}
  {#snippet table(register: Register)}
    <TableView
      summary="{plural(register.kinds.length, 'kind of entity', 'kinds of entity')}, {plural(
        register.listed.length - 1,
        'country',
        'countries',
      )}"
      caption={caption(register)}
    >
      <thead>
        <tr>
          <th></th>
          <th>Current LEIs</th>
          <th>Name a parent</th>
          <th>%</th>
          <th class="whitespace-normal">Have one, not named</th>
          <th>%</th>
          <th class="whitespace-normal">Fund or branch tie only</th>
          <th>%</th>
          <th>Say none</th>
          <th>%</th>
          {#each REASONS as { reason, label } (reason)}
            <th class="whitespace-normal">{label}</th>
          {/each}
        </tr>
      </thead>
      <tbody>{@render row(register.all)}</tbody>
      {#each [{ of: "Kind of entity", groups: register.kinds }, { of: "Country", groups: register.listed }] as { of, groups } (of)}
        <tbody>
          <tr><th colspan="13" scope="rowgroup" class="pt-3!">{of}</th></tr>
          {#each groups as group (group.id)}{@render row(group)}{/each}
        </tbody>
      {/each}
    </TableView>
  {/snippet}
</Frame>
