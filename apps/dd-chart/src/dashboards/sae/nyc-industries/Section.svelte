<script lang="ts">
  import { formatCompact, formatCount, formatMultiple, formatSignedCount } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { formatGrowth, loadNycIndustries, type NycIndustries, type Part } from "./model";
  import Trend from "./Trend.svelte";

  // The part under the pointer, on the chart or in the table view, and the group picked.
  let pointed = $state("");
  let group = $state("");

  const multiple = (p: Part) => p.after / p.before;
  const total = (d: NycIndustries, year: number) =>
    d.totals.find((t) => t.year === year)?.jobs ?? 0;

  function takeaway(d: NycIndustries): string {
    const [a, b] = [total(d, d.first), total(d, d.last)];
    const gained = d.parts.reduce((s, p) => s + Math.max(0, p.after - p.before), 0);
    const lost = d.parts.reduce((s, p) => s + Math.max(0, p.before - p.after), 0);
    return `New York City had ${formatCompact(b)} jobs in ${String(d.last)}, ${String(Math.round((b / a - 1) * 100))}% more than in ${String(d.first)}, but to get there its growing industries added ${formatCompact(gained)} jobs while its shrinking ones lost ${formatCompact(lost)}.`;
  }

  function caption(d: NycIndustries): string {
    const ranked = d.parts.filter((p) => !p.rest).toSorted((x, y) => multiple(y) - multiple(x));
    const [up, down] = [ranked[0], ranked.at(-1)];
    const doubled = d.parts.filter((p) => multiple(p) >= 2).length;
    const halved = d.parts.filter((p) => multiple(p) <= 0.5).length;
    const city = total(d, d.last) / total(d, d.first);
    const faster = d.parts.filter((p) => multiple(p) > city).length;
    return [
      up && down
        ? `${up.short} went from ${formatCount(up.before)} jobs to ${formatCount(up.after)} (${formatMultiple(multiple(up))}); ${down.short.toLowerCase()} from ${formatCount(down.before)} to ${formatCount(down.after)}.`
        : "",
      `Of ${String(d.parts.length)} industries, ${String(faster)} grew faster than the city, ${String(doubled)} at least doubled and ${String(halved)} lost half or more.`,
      "New York City is the only city BLS publishes on its own. Each dot is the finest industry it publishes in both years; a ring is what the detail leaves of a broader industry, so together they add up to the city.",
    ]
      .filter((t) => t !== "")
      .join(" ");
  }
</script>

<Section
  title="One city in detail: New York City's industries, 1990 and now"
  deck="Each dot is an industry: its annual average jobs in the first year with industry detail (across) and the latest (up), both on log scales. On the solid diagonal nothing changed; the grey dashed lines mark multiples, the black one the growth of the city as a whole. Colours mark seven of BLS's ten supersectors, in four groups, and grey the other three; the key runs from the group that grew most to the one that shrank most."
  load={loadNycIndustries()}
  reading="New York City's industries"
  height="h-[700px] lg:h-[760px]"
>
  {#snippet children(data: NycIndustries)}
    <p class="text-sm">{takeaway(data)}</p>
    <!-- Narrow: key, chart, history. Wide: the chart, with the key and the history beside it. -->
    <div class="grid gap-x-6 gap-y-3 lg:grid-cols-[730px_minmax(0,1fr)] lg:grid-rows-[auto_1fr]">
      <Key
        items={data.groups.map((g) => ({ id: g.name, label: g.name, colour: g.colour }))}
        bind:picked={group}
        label="Colour key: pick a group of industries"
        class="self-start lg:col-start-2 lg:row-start-1 lg:flex-col lg:items-start lg:pt-5"
      />
      <div class="min-w-0 lg:col-start-1 lg:row-span-2 lg:row-start-1">
        <Chart {data} bind:pointed {group} />
      </div>
      <div class="min-w-0 lg:col-start-2">
        <p class="text-xs font-medium">All jobs in the city, {data.totals[0]?.year}–{data.last}</p>
        <Trend {data} />
      </div>
    </div>
  {/snippet}
  {#snippet notes(data: NycIndustries)}
    <p class="text-sm text-secondary">{caption(data)}</p>
    <TableView summary="{data.parts.length} industries">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Industry</th>
          <th class={TABLE.th}>Supersector</th>
          <th class={TABLE.thNum}>{data.first}</th>
          <th class={TABLE.thNum}>{data.last}</th>
          <th class={TABLE.thNum}>Change</th>
          <th class={TABLE.thNum}>Growth</th>
        </tr>
      </thead>
      <tbody>
        {#each data.parts.toSorted((a, b) => multiple(b) - multiple(a)) as p (p.key)}
          <tr
            class="{TABLE.row} {p.key === pointed ? 'bg-track' : ''}"
            onpointerenter={() => (pointed = p.key)}
            onpointerleave={() => (pointed = "")}
          >
            <td class={TABLE.td}>{p.name}</td>
            <td class="{TABLE.td} whitespace-nowrap text-secondary">{p.supersector.name}</td>
            <td class={TABLE.num}>{formatCount(p.before)}</td>
            <td class={TABLE.num}>{formatCount(p.after)}</td>
            <td class={TABLE.num}>{formatSignedCount(p.after - p.before)}</td>
            <td class={TABLE.num}>{formatGrowth(multiple(p))}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
