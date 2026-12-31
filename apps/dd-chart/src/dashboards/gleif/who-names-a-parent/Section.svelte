<script lang="ts">
  import { formatCount, formatPercent, formatPercentWhole, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { LISTED, REASONS, loadRegister, type Group, type Register } from "./load";

  let { position }: { position: number } = $props();

  const load = loadRegister();
  /** The register once read, for the figures in the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Register>();
  load.then(
    (register) => {
      read = register;
    },
    () => undefined,
  );

  /** Until the data is in, the words hold the figures of the publish of 2026-12-30 16:00 UTC. */
  const facts = $derived(read?.all.counts ?? { total: 2_028_770, named: 99_443, unnamed: 97_836 });
  const alike = $derived(Math.abs(facts.unnamed / facts.named - 1) < 0.1);
  const title = $derived(
    `1 in ${formatCount(Math.round(facts.total / facts.named))} current LEIs names a parent, and ${alike ? "as many again" : formatPercentWhole(facts.unnamed / facts.total)} have one they leave unnamed`,
  );
  const DECK =
    "Each bar splits current LEIs by what they say of a parent company; a country's is as tall as its number of LEIs, and those most often with a parent, named or not, come first.";
  const NOTE =
    'A parent is one whose accounts take in the entity, so "none" does not mean no owner. Entities report this themselves, and can only name a parent that has an LEI.';

  const words = (r: Register): { caption: string[]; detail: string[] } => {
    const share = (part: number, whole: number): string => formatPercent(part / whole);
    const [bloomberg, ubisecure] = [r.issuer("US", "bloomberg"), r.issuer("US", "ubisecure")];
    const [publisher, eqs] = [r.issuer("DE", "bundesanzeiger", true), r.issuer("DE", "eqs", true)];
    const [dutch, kvk] = [r.issuer("NL", undefined, true), r.issuer("NL", "kvk", true)];
    const { counts: all } = r.all;
    return {
      caption: [
        "A current LEI is one whose registration is ISSUED: renewed, and not lapsed or retired. Each is counted once, in the first column that holds: it names a direct or an ultimate accounting parent; it names none and gives a reason that means one exists; it names only a fund manager, umbrella, master fund or head office; it says there is none.",
        `The last three columns split those that say there is none by the first reason given for the direct parent; ${formatCount(all.none - all.people - all.exempt - all.unknown)} LEIs give no such reason. Country is that of the law the entity is formed under. Countries with fewer than ${formatCount(LISTED)} current LEIs are in the last row; public bodies, branches and international bodies are too few for a bar.`,
      ],
      detail: [
        `${formatPercentWhole(r.funds.tie / r.funds.total)} of the ${formatCount(r.funds.total)} funds are counted under a tie: they name a manager, umbrella or master fund, and neither name nor imply an accounting parent. ${formatPercent(r.funds.named / r.funds.total)} name an accounting parent.`,
        `Reasons are the entity's own word, and which one is given goes with the issuer of the LEI as well as the country, so the chart tells the three apart only for all LEIs together. Of German companies that say there is no parent, ${share(publisher.unknown, publisher.none)} give "no known person" at Bundesanzeiger Verlag and ${share(eqs.unknown, eqs.none)} at EQS Group; of Dutch ones, ${share(kvk.exempt, kvk.none)} say that their owners need not consolidate at the Kamer van Koophandel and ${share(dutch.exempt - kvk.exempt, dutch.none - kvk.none)} elsewhere.`,
        `The unnamed parents of the United States go with the issuer too: ${formatPercent(bloomberg.unnamed / bloomberg.total)} of the ${formatCount(bloomberg.total)} US entities registered through Bloomberg have one, and ${formatPercent(ubisecure.unnamed / ubisecure.total)} of the ${formatCount(ubisecure.total)} through Ubisecure. The data does not say whether that is different clients or different practice.`,
      ],
    };
  };
</script>

{#snippet row({ label, counts }: Group)}
  <tr>
    <td class="whitespace-nowrap">{label}</td>
    <td>{formatCount(counts.total)}</td>
    {#each [counts.named, counts.unnamed, counts.tie, counts.none] as n, i (i)}
      <td>{formatCount(n)}</td>
      <td>{formatPercent(n / counts.total)}</td>
    {/each}
    <td>{formatCount(counts.people)}</td>
    <td>{formatCount(counts.exempt)}</td>
    <td>{formatCount(counts.unknown)}</td>
  </tr>
{/snippet}

<Frame
  kind="gleif"
  {position}
  {title}
  deck={DECK}
  {load}
  what="what current LEIs say of a parent"
  height="842px"
  note={NOTE}
>
  {#snippet children(register: Register)}
    <Chart {register} />
  {/snippet}
  {#snippet table(register: Register)}
    <TableView
      summary="{plural(register.kinds.length, 'kind of entity', 'kinds of entity')}, {plural(
        register.listed.filter((g) => g.id !== 'others').length,
        'country',
        'countries',
      )}"
      {...words(register)}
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
          <th class="whitespace-normal">{REASONS.people}</th>
          <th class="whitespace-normal">{REASONS.exempt}</th>
          <th class="whitespace-normal">{REASONS.unknown}</th>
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
