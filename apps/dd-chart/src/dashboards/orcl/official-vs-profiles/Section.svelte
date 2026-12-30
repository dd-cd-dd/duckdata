<script lang="ts">
  // Chart 1: how big the register was, by the Registrar's own count of each 31 March, and how much
  // of it the data can still show. It owns the caveat every later count over time leans on: firms
  // that left before the first ceasing day on record are gone with all their returns. The words
  // are written from the counts read, as the next reading of the register can change them.
  import { toDate } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatQuarter,
    formatQuarters,
    formatSigned,
    plural,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import {
    loadRegister,
    type FileCheck,
    type Register,
    type RegisterFile,
    type Year,
  } from "./load";

  const load = loadRegister();
  let read = $state.raw<Register>();
  let failed = $state(false);
  load.then(
    (register) => {
      read = register;
    },
    () => {
      failed = true;
    },
  );

  /**
   * The title's five numbers as they stood on 21 Dec 2026, for the time the data is being read and
   * no longer: a read that fails leaves a title with no finding in it.
   */
  const HELD = {
    from: { year: 2016, count: 116, shown: 69 },
    to: { year: 2026, count: 247 },
  } as const satisfies {
    from: Pick<Year, "year" | "count" | "shown">;
    to: Pick<Year, "year" | "count">;
  };
  const title = $derived.by(() => {
    if (failed) return "The Registrar's count of firms each 31 March, and the firms the data shows";
    const { from, to } = read === undefined ? HELD : { from: read.widest, to: read.last };
    return `The register grew from ${formatCount(from.count)} firms in ${String(from.year)} to ${formatCount(to.count)} in ${String(to.year)}; the data still shows ${formatCount(from.shown)} of the ${formatCount(from.count)}`;
  });
  /** The note, once the data is read: Frame takes a string or no note at all. */
  const noted = $derived(
    read === undefined
      ? {}
      : {
          note: `Before ${String(toDate(read.ceasing.earliest).getUTCFullYear())} the gap is firms that left and were removed with their returns, so counts over time taken from the returns start too low. Of ${formatCount(read.leavers.left)} firms that filed for ${formatQuarter(read.leavers.quarter)} and have since left, ${formatCount(read.leavers.small)} named one client or none on it, against ${formatCount(read.leavers.smallFiled)} of all ${formatCount(read.leavers.filed)}.`,
        },
  );

  /** "a, b and c". */
  const listed = (parts: readonly string[]): string =>
    parts.length < 2
      ? parts.join("")
      : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1) ?? ""}`;
  /** A register file in the caption: its count, then which file and the day of its newest record. */
  const fileWords = (f: RegisterFile, i: number): string =>
    `${formatCount(f.names)}${i === 0 ? " firms" : ""} (${f.edition.toLowerCase().includes("current") ? "the current register" : `the ${String(f.year)} file`}, newest record ${formatDay(f.newest)})`;

  /** A register file made within days of a count, set against the data's line of that day by name. */
  const checkWords = (c: FileCheck): string => {
    const named = [
      `${formatCount(c.onLine)} are on the data's line that day`,
      ...(c.fileOnly > 0
        ? [`${formatCount(c.fileOnly)} are named only by the Registrar's files`]
        : []),
      ...(c.ceased > 0 ? [`${formatCount(c.ceased)} have a ceasing day on or before it`] : []),
    ];
    const why = [
      ...(c.rejoined > 0 ? [`${formatCount(c.rejoined)} with a note of rejoining`] : []),
      ...(c.madeLater > 0 ? [`${formatCount(c.madeLater)} with a record made after that day`] : []),
    ];
    return `Of the ${formatCount(c.file.names)} firms the ${String(c.file.year)} file names, against the count of ${formatCount(c.year.count)} for ${formatDay(c.year.day)}, ${listed(named)}; the line holds ${plural(c.unnamed, "firm")} the file does not name${why.length > 0 ? `, ${listed(why)}` : ""}.`;
  };

  /**
   * What the title, deck and note have no room for. Above the table: the method, what the gap is
   * and the one borrowed count. Under it: the register files set against the line by name, how the
   * line can run high, and who left.
   */
  function words(register: Register): { caption: string[]; detail: string[] } {
    const { ceasing, checks, fileOnly, files, leavers, years } = register;
    const borrowed = years.filter((y) => !y.ownStatement);
    const over = years.filter((y) => y.missing < 0);
    return {
      caption: [
        `A firm is on the data's line at a 31 March when its registration day is that day or earlier and it has no ceasing day or a later one. ${plural(ceasing.firms, "firm has", "firms have")} a ceasing day, the earliest ${formatDay(ceasing.earliest)}${ceasing.ahead.length > 0 ? `; ${listed(ceasing.ahead.map((f) => `${f.name}'s is ${formatDay(f.day)}`))}, after the day the register was read, so it counts as still registered` : ""}.`,
        `The gap is a difference of two counts, not a list of firms. ${plural(fileOnly.firms, "firm is", "firms are")} named only by the Registrar's files, have no dates and are on neither line${fileOnly.given === undefined ? "" : `; the quarterly files give back ${plural(fileOnly.given.declarations, "declaration")} of ${formatCount(fileOnly.given.firms)} of them, for ${formatQuarters(fileOnly.given.from, fileOnly.given.to)}`}.`,
        ...borrowed.map(
          (y) =>
            `The count of ${formatCount(y.count)} for ${formatDay(y.day)} is read from the ${y.statedIn} statement, so its point is hollow.`,
        ),
      ],
      detail: [
        ...(files.length > 0
          ? [`The yearly register files name ${listed(files.map(fileWords))}.`]
          : []),
        ...(checks.length > 0
          ? [
              [
                `${plural(checks.length, "register file was", "register files were")} made in the days before a count, and there the firms can be told by name.`,
                ...checks.map(checkWords),
              ].join(" "),
            ]
          : []),
        [
          "The data's line can run high, so the gap can understate the firms missing: a firm that left and rejoined can keep its first registration day and is then counted through its absence (its notes say when), and a registration day can be earlier than the day the firm's record was made.",
          ...(over.length > 0
            ? [
                `At 31 March ${listed(over.map((y) => String(y.year)))} the data shows ${listed(over.map((y) => formatCount(-y.missing)))} more than the count.`,
              ]
            : []),
        ].join(" "),
        `Of the ${plural(leavers.filed, "firm")} with a return for ${formatQuarter(leavers.quarter)}, ${formatCount(leavers.left)} have left the register: ${listed(leavers.bands.map((b) => `${formatCount(b.left)} of ${formatCount(b.filed)} ${b.label}`))}.`,
      ],
    };
  }
</script>

<Frame
  kind="understanding"
  position={1}
  {title}
  deck="Firms on the register each 31 March: the Registrar's own count, from the statements of accounts, against the firms the data still shows as registered that day."
  {load}
  what="the Registrar's counts and the firms"
  height="360px"
  {...noted}
>
  {#snippet children(register: Register)}
    <Chart {register} />
  {/snippet}
  {#snippet table(register: Register)}
    <TableView summary="{register.years.length} years" {...words(register)}>
      <thead>
        <tr>
          <th>31 March</th>
          <th>The Registrar's count</th>
          <th>Firms the data shows</th>
          <th>Short of the count</th>
          <th>Share short</th>
        </tr>
      </thead>
      <tbody>
        {#each register.years as y (y.year)}
          <tr>
            <td>{formatDay(y.day)}</td>
            <td>{formatCount(y.count)}</td>
            <td>{formatCount(y.shown)}</td>
            <td>{y.missing < 0 ? formatSigned(y.missing) : formatCount(y.missing)}</td>
            <td>{y.missing > 0 ? formatPercent(y.missing / y.count) : "–"}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
