<script lang="ts">
  import { formatDenialRate } from "../data";
  import { formatCompact } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { GROUPS, TABLE_GROUPS, loadDenials, type Denials } from "./load";
</script>

<Section
  title="Black and Hispanic applicants are denied more often than White applicants for every kind of loan"
  deck={(denials?: Denials) =>
    `Share of decided applications denied${denials ? ` in ${String(denials.year)}` : ""}, not adjusted for income, debt or credit score. Business loans and reverse mortgages are left out.`}
  what="the latest year's applications"
  load={loadDenials}
  height="h-[474px] sm:h-[378px]"
  summary={(denials: Denials) => `${String(denials.products.length)} products`}
>
  {#snippet controls()}<Key items={GROUPS} mark="dot" label="Applicant groups" />{/snippet}
  {#snippet children(denials: Denials)}<Chart {denials} />{/snippet}
  {#snippet table({ products, total }: Denials)}
    <thead>
      <tr class="{TABLE.head} align-bottom whitespace-normal">
        <th class={TABLE.th}>Group</th>
        {#each [...products, total] as p (p.key)}
          <th class={TABLE.thNum} title={p.gloss}>{p.label}</th>
        {/each}
        <th class={TABLE.thNum}>Decided</th>
      </tr>
    </thead>
    <tbody>
      {#each TABLE_GROUPS as g (g.key)}
        <tr class={[TABLE.row, g.key === "all" && "font-medium"]}>
          <td class="{TABLE.td} min-w-36 whitespace-normal">{g.label}</td>
          {#each [...products, total] as p (p.key)}
            {@const c = p.groups.get(g.key)}
            <td
              class={TABLE.num}
              title={c && `${formatCompact(c.denied)} of ${formatCompact(c.decided)}`}
              >{c ? formatDenialRate(c) : "–"}</td
            >
          {/each}
          <td class="{TABLE.num} {TABLE.aside}"
            >{formatCompact(total.groups.get(g.key)?.decided ?? 0)}</td
          >
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
