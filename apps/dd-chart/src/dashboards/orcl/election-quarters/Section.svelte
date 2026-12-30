<script lang="ts">
  // The one chart of change, not level: each quarter against the one before among the same firms,
  // with the general elections marked. The polling days are typed in (ELECTIONS of data.ts), not
  // read; every figure in the words comes from the changes the chart draws, and the sentences as
  // measured on 30 Dec 2026 stand in until those are read.
  import {
    ELECTIONS,
    FIRST_QUARTER,
    LAST_QUARTER,
    MISSING_QUARTER,
    quarterStart,
    quarterYear,
  } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatQuarter,
    formatSigned,
    typedIn,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadChanges, type Change, type Changes } from "./load";

  const load = loadChanges();
  /** The changes once read, for the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Changes>();
  void load.then(
    (model) => (read = model),
    () => undefined,
  );

  const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
  const word = (n: number): string => NUMBERS[n] ?? formatCount(n);
  const listed = (items: readonly string[]): string =>
    items.length < 2
      ? items.join("")
      : `${items.slice(0, -1).join(", ")} and ${items.at(-1) ?? ""}`;
  /** A change to one decimal with its sign, and as a size alone: "−15.6%", "15.6%". */
  const signed = (fraction: number): string => `${formatSigned(fraction * 100, 1)}%`;
  const size = (fraction: number, digits = 1): string => formatPercent(Math.abs(fraction), digits);
  const year = (c: Change): string => String(quarterYear(c.quarter));

  /** The falls of the campaigns measured like every other quarter: the title holds while each is one. */
  const title = $derived.by(() => {
    const falls = (read?.elections ?? [])
      .filter((e) => !e.campaign.fromFirst)
      .map((e) => Math.abs(e.campaign.change));
    return read === undefined ||
      falls.length < 2 ||
      read.elections.some((e) => !e.campaign.fromFirst && e.campaign.change >= 0)
      ? "In the last three election campaign quarters the same firms named 22% to 27% fewer clients"
      : `In the last ${word(falls.length)} election campaign quarters the same firms named ${formatPercent(Math.min(...falls), 0)} to ${formatPercent(Math.max(...falls), 0)} fewer clients`;
  });
  const deck = `Change in clients named from one quarter to the next among firms with a return in both, ${String(quarterYear(FIRST_QUARTER))} to ${String(quarterYear(LAST_QUARTER))}; Policy Connect and each firm's first return left out.`;
  /** The rebound is said only while one election alone left the same firms well above where they began. */
  const note = $derived.by(() => {
    const timing =
      "The link is one of timing: a return carries no dates or subjects, so the data cannot say why.";
    if (read === undefined)
      return `${timing} The rises are mostly rebound: only after 2024 did the same firms end well above the level before, at 136% of it.`;
    const above = read.elections.filter((e) => e.level.share >= 1.15);
    const [only] = above;
    return only === undefined || above.length > 1
      ? timing
      : `${timing} The rises are mostly rebound: only after ${year(only.campaign)} did the same firms end well above the level before, at ${formatPercent(only.level.share, 0)} of it.`;
  });

  /** The table's word for a bar of an election: which it is, and its polling day. */
  const role = (model: Changes, c: Change): string => {
    const election = model.elections.find((e) => e.campaign === c || e.after === c);
    return election === undefined
      ? ""
      : c.role === "campaign"
        ? `campaign, polling day ${formatDay(election.day)}${c.fromFirst ? ", from first returns" : ""}`
        : "after the campaign";
  };

  /**
   * What the title, deck and note have no room for. Above the table: the method and the typed-in
   * days. Under it: what is not drawn and why, and the checks on the falls.
   */
  function words(model: Changes): { caption: string[]; detail: string[] } {
    const falls = model.changes.toSorted((a, b) => a.change - b.change);
    const first = model.elections.filter((e) => e.campaign.fromFirst);
    const late = model.elections.filter((e) => e.day >= quarterStart(e.campaign.quarter + 1));
    const seasons = [
      ...new Map(model.elections.map((e) => [e.campaign.quarter % 4, e.season])).entries(),
    ].toSorted(([a], [b]) => a - b);
    const counter = falls.find((c) => c.role === "other" && !c.fromFirst && c.change < 0);
    return {
      caption: [
        "Each firm's distinct client names on its returns for a quarter are set against its own count the quarter before; a bar is the sum now over the sum before, less one, among the firms with a return in both. Policy Connect is left out, as are three misdated lists of 2015 Q4 and every pair of returns whose earlier one is the firm's first.",
        `The election days are ${typedIn(ELECTIONS)}, not read from the register: ${ELECTIONS.from} (${listed(ELECTIONS.days.map((e) => formatDay(e.day)))}).`,
      ],
      detail: [
        `The campaign quarter is the one most of the campaign fell in${late.map((e) => `; in ${year(e.campaign)} polling day fell ${word(e.day - quarterStart(e.campaign.quarter + 1) + 1)} days into the quarter after the campaign's`).join("")}.${first.map((e) => ` ${formatQuarter(e.campaign.quarter)} is the one exception to leaving out first returns: every earlier return is a first, so the ${year(e.campaign)} fall rests on ${formatCount(e.campaign.firms)} firms' first returns, and that election's two bars are outlined.`).join("")}${model.gap.length === 0 ? "" : ` ${listed(model.gap.map(formatQuarter))} ${model.gap.length === 1 ? "has" : "have"} no bar: ${formatQuarter(MISSING_QUARTER)} was not published, so there is nothing to compare.`}`,
        `${model.elections.every((e) => e.campaign.change < e.season.low.change) ? "Each campaign fall is the largest for its calendar quarter" : "The same calendar quarter in the other years"}: ${listed(seasons.map(([q, s], i) => `the other Q${String(q + 1)}s ${i === 0 ? "run " : ""}from ${signed(s.low.change)} (${year(s.low)}) to ${signed(s.high.change)} (${year(s.high)})`))}; campaign quarters and the quarters after them are in neither range.${counter === undefined ? "" : ` ${formatQuarter(counter.quarter)} fell ${size(counter.change)} with no election, the ${["", "second ", "third ", "fourth ", "fifth "][falls.indexOf(counter)] ?? ""}largest fall of the ${formatCount(falls.length)}; the five largest are ${listed(falls.slice(0, 5).map((c) => formatQuarter(c.quarter)))}.`}`,
        ...model.files.map(
          (f) =>
            `The ${formatQuarter(f.quarter)} fall is also in the Registrar's quarterly file for that quarter, which keeps an earlier state of the returns: ${formatCount(f.now)} declarations against ${formatCount(f.before)} in the file for ${formatQuarter(f.quarter - 1)}, Policy Connect included, so it is not a later rewrite.`,
        ),
        `Firms with a return in the quarter before the campaign, the campaign quarter and the one after stood afterwards at ${listed(model.elections.map((e) => formatPercent(e.level.share, 0)))} of the level before (${listed(model.elections.map((e) => `${formatCount(e.level.firms)} firms in ${year(e.campaign)}`))}).`,
      ],
    };
  }
</script>

<Frame
  kind="notable"
  position={7}
  {title}
  {deck}
  {load}
  what="quarters to compare"
  height="360px"
  {note}
>
  {#snippet children(model: Changes)}
    <Chart {model} />
  {/snippet}
  {#snippet table(model: Changes)}
    <TableView summary="{formatCount(model.changes.length)} quarters" {...words(model)}>
      <thead>
        <tr>
          <th>Quarter</th>
          <th class="text-left">Election</th>
          <th>Firms compared</th>
          <th>Clients named before</th>
          <th>Now</th>
          <th>Change</th>
        </tr>
      </thead>
      <tbody>
        {#each model.changes as c (c.quarter)}
          <tr>
            <td class="whitespace-nowrap">{formatQuarter(c.quarter)}</td>
            <td class="text-left">{role(model, c)}</td>
            <td>{formatCount(c.firms)}</td>
            <td>{formatCount(c.before)}</td>
            <td>{formatCount(c.now)}</td>
            <td>{signed(c.change)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
