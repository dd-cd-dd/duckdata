<script lang="ts">
  // The one chart of a free-text column, and the one where each mark is a piece of text to read:
  // what a return shows in the `Funded by` box of a client, every different text once. It shows the
  // form of the field, which is why the lake does not split it into funders. Every figure in the
  // words is counted from what was read.
  import { EARLIEST_CEASED, MISSING_QUARTER } from "../data";
  import { formatCount, formatDay, formatQuarter, formatQuarters, plural } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import {
    PATTERNS,
    SINCE_YEAR,
    loadFunders,
    type ColourBy,
    type FunderText,
    type Funders,
  } from "./load";

  const load = loadFunders();
  /** The texts once read, for the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Funders>();
  void load.then(
    (funders) => (read = funders),
    () => undefined,
  );
  let colourBy = $state<ColourBy>("separator");
  const OPTIONS: readonly { readonly value: ColourBy; readonly label: string }[] = [
    { value: "separator", label: "separator found" },
    { value: "era", label: "first return it stands on" },
  ];

  /** The patterns a text matches, in words. */
  const found = (t: FunderText): string =>
    t.found.length === 0 ? "none" : t.found.map((p) => PATTERNS[p].label).join("; ");
  /** `a, b or c`. */
  const either = (words: readonly string[]): string =>
    words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} or ${words.at(-1) ?? ""}`;

  /**
   * Two texts the note quotes if they still stand as it says: one that matches no pattern and yet
   * holds two names, and one a return shows on one line that its client's record holds on several.
   */
  const JOINED = "AbbVie and Regeneron";
  const RUN_TOGETHER = "AXA Burges Salmon WSP Wayve";

  const title = $derived(
    read === undefined
      ? "The ‘Funded by’ box is free text, with no fixed separator to split it on"
      : `The ‘Funded by’ box is free text: ${formatCount(read.texts.length)} different texts, from ${formatCount(read.shortest.characters)} characters to ${formatCount(read.longest.characters)}, split by ${either(read.splits)}`,
  );
  const deck = $derived(
    `Each dot is one text as a return shows it under ‘Funded by’ beside a client, placed by its length; a bigger dot stands on more client rows.${
      read === undefined
        ? ""
        : ` ${formatCount(read.fundedRows)} of the ${formatCount(read.clientRows)} client rows carry a text, ${formatCount(read.fundedSince)} of them on returns for ${SINCE_YEAR} or later.`
    } These are the returns as the register shows them today, so without those of firms that left it before ${formatDay(EARLIEST_CEASED)}. It shows the form of the field, not who funds what.`,
  );
  const note = $derived.by(() => {
    if (read === undefined)
      return "Length is characters, not a number of funders, and the separator is a pattern match, not a reading. The text is not as at the quarter. An empty box is not ‘unfunded’, and a filled one can say ‘No funders’. The box is used for coalitions and business councils as well as all-party groups, and it names no amounts.";
    const { texts } = read;
    const joined = texts.find((t) => t.text === JOINED && t.separator === "none");
    const run = texts.find((t) => t.text === RUN_TOGETHER && t.found.includes("recorded"));
    return `Length is characters, not a number of funders, and the separator is a pattern match, not a reading: a text with commas can be a sentence, and one with none can hold several names${
      joined === undefined ? "" : ` (‘${joined.text}’)`
    }. Texts that differ only in spacing count as one. A return seldom shows a line break (${
      read.brokenRows === 0
        ? "none does"
        : `${plural(read.brokenRows, "client row")}, ${read.brokenFirst === read.brokenLast ? `all for ${formatQuarter(read.brokenLast)}` : `for ${formatQuarters(read.brokenFirst, read.brokenLast)}`}`
    }): ${formatCount(read.recordedOnly)} texts count as lists only because a client’s own record holds the same words on several lines${
      run === undefined ? "" : ` (‘${run.text}’ is ${formatCount(run.recordLines)} lines there)`
    }. The text is not as at the quarter: of the ${formatCount(read.clients)} client names that show a text on more than one quarter, ${formatCount(read.unchanged)} show the same one on all of them, and a big dot cannot tell a stable set of funders from a text nobody updated${
      read.tiktok === undefined
        ? "."
        : `; one that names TikTok stands on a return for ${formatQuarter(read.tiktok)}.`
    } An empty box is not ‘unfunded’, and a filled one can say ‘No funders’; only ${formatCount(read.fundedRows - read.fundedSince)} of the ${formatCount(read.fundedRows)} rows with a text are on returns for quarters before ${SINCE_YEAR}, which says how the box came into use, not who pays. The box is used for coalitions and business councils as well as all-party groups, and it names no amounts.`;
  });
</script>

<Frame {title} {deck} {load} what="funder texts" height="476px" {note}>
  {#snippet controls()}
    <RadioGroup label="Colour by" options={OPTIONS} bind:value={colourBy} />
  {/snippet}
  {#snippet children(funders: Funders)}
    <Chart {funders} {colourBy} />
  {/snippet}
  {#snippet table(funders: Funders)}
    <TableView
      summary="{funders.texts.length} texts, shortest first; no return for {formatQuarter(
        MISSING_QUARTER,
      )} is in the data"
    >
      <thead>
        <tr>
          <th>Text as a return shows it</th>
          <th>Characters</th>
          <th class="text-left">Separator found</th>
          <th>Client rows</th>
          <th>Returns</th>
          <th>Client names</th>
          <th>First and last quarter</th>
          <th class="text-left">First stands under</th>
          <th class="text-left">First declared by</th>
        </tr>
      </thead>
      <tbody>
        {#each funders.texts as t (t.id)}
          <tr class="align-top">
            <td class="max-w-sm min-w-56 [overflow-wrap:anywhere] whitespace-pre-line"
              >{t.text.length > 300
                ? `${t.text.slice(0, 300)}… (${plural(t.characters, "character")})`
                : t.text}</td
            >
            <td>{formatCount(t.characters)}</td>
            <td class="min-w-28 text-left">{found(t)}</td>
            <td>{formatCount(t.rows)}</td>
            <td>{formatCount(t.returns)}</td>
            <td>{formatCount(t.clientNames)}</td>
            <td class="whitespace-nowrap">{formatQuarters(t.first, t.last)}</td>
            <td class="min-w-40 text-left">{t.client}</td>
            <td class="min-w-32 text-left"
              >{t.firm}{t.firms > 1 ? ` and ${plural(t.firms - 1, "other firm")}` : ""}</td
            >
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
