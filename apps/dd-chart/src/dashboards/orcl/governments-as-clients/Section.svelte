<script lang="ts">
  // The register read for its purpose, who hired whom, for the one kind of client a reader can pick
  // out by name: governments. The numbers in the words are counted from what the chart draws.
  import { FIRST_QUARTER, SURVIVORSHIP_POINTER, quarterYear } from "../data";
  import { formatCount, formatQuarter, plural, typedIn } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { AS_READ, GOVERNMENT_NAMES, loadGovernments, type Governments } from "./load";

  const load = loadGovernments();
  /** The data once read, for the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Governments>();
  void load.then(
    (governments) => (read = governments),
    () => undefined,
  );
  const counted = $derived(
    read === undefined
      ? AS_READ
      : { governments: read.rows.length, foreign: read.groups.foreign, names: read.names },
  );

  /** "“A”", "“A” and “B”", "“A”, “B” and “C”": client names as typed, in a sentence. */
  const quoted = (names: readonly string[]): string =>
    new Intl.ListFormat("en-GB", { type: "conjunction" }).format(names.map((name) => `“${name}”`));

  /**
   * What the title, deck and note have no room for. Above the table: the rule and the typed-in
   * list. Under it: the names with nothing after them, the row of two bodies, the doubt, and
   * what makes no dot.
   */
  const words = (g: Governments): { caption: string[]; detail: string[] } => ({
    caption: [
      `Counted: national, territorial or devolved governments, their ministries, parliaments, embassies and high commissions. Not counted: state agencies and state-owned bodies, UK councils, and names that only sound official${
        g.lookalikes.length > 0 ? ` (${g.lookalikes.join(", ")})` : ""
      }.`,
      `The list of names is ${typedIn(GOVERNMENT_NAMES)}, from ${GOVERNMENT_NAMES.from}: ${formatCount(g.listed.names)} client names read as ${formatCount(g.listed.governments)} governments, of which ${formatCount(g.names)} names and ${formatCount(g.rows.length)} governments are on a return. A name is matched whole, so a new spelling is missed until it is added.`,
    ],
    detail: [
      ...(g.bare.names.length > 0
        ? [
            `${quoted(g.bare.names)} with nothing after ${g.bare.names.length === 1 ? "it is read as the government" : "them are read as the governments"} (${plural(g.bare.declarations, "declaration")})${
              g.placesOnly.length > 0
                ? `; ${quoted(g.placesOnly)} with nothing after ${g.placesOnly.length === 1 ? "it is not" : "them are not"}`
                : ""
            }.`,
          ]
        : []),
      ...g.joined.map((j) => `${j.government} is one row for ${j.bodies}.`),
      ...g.declared
        .filter((d) => d.doubt !== undefined)
        .map(
          (d) =>
            `In doubt: “${d.typed}” on ${g.rows[d.row]?.spans[d.span]?.short ?? ""}'s ${formatQuarter(d.quarter)} list of ${formatCount(d.among)} names, which reads as ${d.doubt ?? ""}.`,
        ),
      ...(g.elsewhere.length > 0
        ? [
            `No return shows ${plural(g.elsewhere.length, "declaration")} that a quarterly file or a client's page holds, so ${g.elsewhere.length === 1 ? "it makes" : "they make"} no dot: ${g.elsewhere
              .map(
                (e) =>
                  `${e.government} for ${formatQuarter(e.quarter)}, ${e.source === "file" ? "in a quarterly file" : "on a client's page"} under ${e.short}${e.row ? "" : " (its only declaration, so it has no row)"}`,
              )
              .join("; ")}.`,
          ]
        : []),
    ],
  });
</script>

<Frame
  kind="notable"
  position={8}
  title="At least {counted.governments} governments have been named as clients of UK lobbying firms, {counted.foreign} of them foreign"
  deck="Each row is a government named as a client since {quarterYear(
    FIRST_QUARTER,
  )}: a dot for each quarter named, a line for each firm's span, dashed over a year or more unnamed; the {counted.names} government names were picked by hand."
  {load}
  what="returns naming a government"
  height="520px"
  note="The list is a reading of free-text client names, so {counted.governments} is a floor: the table says what was counted and what was not. Early years are thin partly because {SURVIVORSHIP_POINTER}."
>
  {#snippet children(governments: Governments)}
    <Chart {governments} />
  {/snippet}
  {#snippet table(governments: Governments)}
    <TableView summary={plural(governments.declared.length, "declaration")} {...words(governments)}>
      <thead>
        <tr>
          <th>Government</th>
          <th class="text-left">Name as typed</th>
          <th class="text-left">Firm</th>
          <th>Quarter</th>
        </tr>
      </thead>
      <tbody>
        {#each governments.declared as d, i (i)}
          {@const g = governments.rows[d.row]}
          <tr class="align-top">
            <td class="whitespace-nowrap">{g?.name}</td>
            <td class="text-left">{d.typed}{d.doubt === undefined ? "" : " (in doubt)"}</td>
            <td class="text-left">{g?.spans[d.span]?.short}</td>
            <td class="whitespace-nowrap">{formatQuarter(d.quarter)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
