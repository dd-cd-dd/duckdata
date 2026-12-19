<script lang="ts">
  import { change } from "../../../palette";
  import { formatMonth } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { formatIndex, formatYears, loadSpells, type Diffusion } from "./model";

  /** A collapse takes the 12-month states index below this; a dip does not. */
  const DEEP = 15;
  const WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six"];

  function caption(d: Diffusion): string {
    const deep = d.spells.filter((s) => s.low.index.states[12] < DEEP);
    const byLength = deep.toSorted((a, b) => a.below - b.below);
    const [short, long] = [byLength.at(0), byLength.at(-1)];
    // The collapse whose shorter spans turned furthest ahead of the 12-month one, span by span.
    const lead = deep
      .flatMap((s) => {
        const [one, three, six, twelve] = [s.turns[1], s.turns[3], s.turns[6], s.turns[12]];
        return one && three && six && twelve
          ? [{ one, three, six, twelve, months: twelve.t - one.t }]
          : [];
      })
      .toSorted((a, b) => b.months - a.months)
      .at(0);
    const last = d.spells.at(-1);
    const dip =
      last && last.low.index.states[12] >= DEEP && !deep.includes(last) ? last : undefined;
    return [
      `${WORDS[deep.length] ?? String(deep.length)} collapses took the states index below ${String(DEEP)}${
        short && long && short !== long
          ? `; ${formatYears(short)} spent ${String(short.below)} months under 50, ${formatYears(long)} ${String(long.below)}.`
          : "."
      }`,
      lead
        ? `Shorter spans, in the strips, turn first: the 1-month index was over 50 for good from ${formatMonth(lead.one, true)}, the 3-month from ${formatMonth(lead.three, true)}, the 6-month from ${formatMonth(lead.six, true)}, the 12-month only from ${formatMonth(lead.twelve, true)}.`
        : "",
      dip
        ? `The dip of ${formatMonth(dip.from, true)} to ${formatMonth(dip.to, true)} (low ${formatIndex(dip.low.index.states[12])} in ${formatMonth(dip.low, true)}) came without a collapse; metros went no lower than ${formatIndex(dip.metroLow.index.msas[12])}.`
        : "",
      "Every place counts the same, Wyoming as much as California, and so does every gain, one job or thousands.",
    ]
      .filter((t) => t !== "")
      .join(" ");
  }
</script>

<Section
  title="How widespread is job growth?"
  deck="The diffusion index: of the 50 states and DC, or of the 387 U.S. metros, the share with more jobs than a year earlier (seasonally adjusted total nonfarm, an unchanged place counting half). Over 50, more places grew than shrank."
  load={loadSpells()}
  reading="the diffusion index"
  height="h-[400px] sm:h-[460px]"
>
  {#snippet children(data: Diffusion)}
    <p class="text-sm">
      In {formatMonth(data.latest, true)}{data.latest.preliminary ? " (preliminary)" : ""} the index stood
      at {formatIndex(data.latest.index.states[12])} for states and
      {formatIndex(data.latest.index.msas[12])} for metros.
    </p>
    <div class="on-black space-y-3">
      <div class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
        <span class="inline-flex items-center gap-1.5">
          <span class="inline-block size-2.5 rounded-[2px]" style:background-color={change(-6)}
          ></span>
          States index under 50
        </span>
        <Ramp low="Strips: 0" high="100" />
      </div>
      <Chart {data} />
    </div>
    <p class="text-sm text-secondary">{caption(data)}</p>
    <TableView summary="{data.spells.length} spells under 50">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>States index under 50</th>
          <th class={TABLE.thNum}>Months</th>
          <th class={TABLE.thNum}>Low</th>
          <th class={TABLE.thNum}>Metros low</th>
          <th class={TABLE.thNum}>1-month over 50 from</th>
          <th class={TABLE.thNum}>12-month over 50 from</th>
        </tr>
      </thead>
      <tbody>
        {#each data.spells as s (s.from.t)}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{formatMonth(s.from)} to {formatMonth(s.to)}</td>
            <td class={TABLE.num}>{s.below}</td>
            <td class={TABLE.num}>{formatIndex(s.low.index.states[12])}, {formatMonth(s.low)}</td>
            <td class={TABLE.num}
              >{formatIndex(s.metroLow.index.msas[12])}, {formatMonth(s.metroLow)}</td
            >
            <td class={TABLE.num}>{s.turns[1] ? formatMonth(s.turns[1]) : "–"}</td>
            <td class={TABLE.num}>{s.back ? formatMonth(s.back) : "not yet"}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
