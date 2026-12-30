<script lang="ts">
  // How long the client lists of one quarter are, firm by firm: the only section that compares whole
  // distributions rather than totals.
  import { EARLIEST_CEASED, LAST_QUARTER, quarterStart } from "../data";
  import {
    formatCount,
    formatDay,
    formatQuarter,
    formatQuarterMonths,
    formatShare,
    plural,
  } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { GROUPINGS, loadBooks, type Books, type Group, type Grouping } from "./load";

  const load = loadBooks();
  /** The quarter the loader reads, and the titles' figures are of. */
  const MONTHS = formatQuarterMonths(LAST_QUARTER);
  let grouping = $state<Grouping>("cohort");
  /** What was read, for the note's counts; the Frame says so if the read fails. */
  let loaded = $state.raw<Books>();
  load.then(
    (books) => (loaded = books),
    () => undefined,
  );

  const OPTIONS: readonly { readonly value: Grouping; readonly label: string }[] = [
    { value: "cohort", label: GROUPINGS.cohort.label },
    { value: "code", label: GROUPINGS.code.label },
  ];
  /** Each view's own medians: the two violins its title names, measured on the crawl of 2026-12-21. */
  const TITLE: Readonly<Record<Grouping, string>> = {
    cohort:
      "a median of 6 among firms registered in 2015 or 2016, and 2 among those registered since 2024",
    code: "a median of 7 among firms that declare a code of conduct, and 3 among those that declare none",
  };
  const DECK: Readonly<Record<Grouping, string>> = {
    cohort: "by the year the firm joined the register",
    code: "by whether the firm declares a code of conduct",
  };
  const filed = (group: Group): number => group.naming.length + group.nil.length;
  /** The caveat of each view, its counts taken from what was read: the register is rewritten in place. */
  const NOTE: Readonly<Record<Grouping, (books: Books) => string>> = {
    cohort: ({ groups: { cohort }, leavers, quarter }) => {
      const sizes = cohort.map((group) => group.naming.length);
      const newest = cohort.at(-1);
      if (newest === undefined) return "";
      const late = [...newest.naming, ...newest.nil].filter(
        (firm) => firm.registered >= quarterStart(quarter),
      ).length;
      return `The older groups are survivors: a firm that left before ${formatDay(EARLIEST_CEASED)} is gone from the register with its returns. Of the ${formatCount(leavers.firms)} that have ceased since and still show returns, ${formatCount(leavers.small)} never named more than one client in a quarter, ${formatCount(leavers.smallNewest)} of them registered in ${newest.label}. So the gap may be partly selection: it is no proof that firms grow with age. Newer firms have also had few quarters to build a list (${formatCount(late)} of the ${formatCount(filed(newest))} registered in ${newest.label} did so in ${formatQuarter(quarter)} or later), and a registration date can be backdated or hide a time away. Shapes drawn from ${formatCount(Math.min(...sizes))} to ${formatCount(Math.max(...sizes))} firms are rough: the dots are the data.`;
    },
    code: ({ groups: { cohort } }) => {
      const declaring = (group: Group): string =>
        `${formatCount([...group.naming, ...group.nil].filter((firm) => firm.code).length)} of the ${formatCount(filed(group))}`;
      const [oldest, newest] = [cohort[0], cohort.at(-1)];
      return `This is what the profiles say today, and an association only.${
        oldest === undefined || newest === undefined
          ? ""
          : ` Firms that declare a code are older: ${declaring(oldest)} here that registered in ${oldest.label} declare one, against ${declaring(newest)} that registered in ${newest.label}.`
      } The test for a code tightened in 2020 and 2023, and no law requires one.`;
    },
  };
  /** The Frame's note once the counts are in, and no note before. */
  const note = $derived(
    loaded === undefined
      ? {}
      : {
          note: `${NOTE[grouping](loaded)}${
            loaded.blank === 0
              ? ""
              : ` ${plural(loaded.blank, "firm")} whose return is blank, neither clients nor nil, ${loaded.blank === 1 ? "is" : "are"} left out.`
          }`,
        },
  );
  /** A quartile lies between two firms, so it can end in a fraction. */
  const formatList = (v: number): string => (Number.isInteger(v) ? formatCount(v) : v.toFixed(1));
</script>

<Frame
  title="A firm that names clients usually names a handful: {TITLE[grouping]}"
  deck="Every firm that filed a return for {MONTHS}, {DECK[
    grouping
  ]}: a dot at the number of clients it named, a square beneath if it filed nil; the length of a list is a count of names declared, not of lobbying, fees or staff."
  {load}
  what="returns for {MONTHS}"
  height="560px"
  {...note}
>
  {#snippet controls()}
    <RadioGroup label="Group by" options={OPTIONS} bind:value={grouping} />
  {/snippet}
  {#snippet children(books: Books)}
    <Chart {books} {grouping} />
  {/snippet}
  {#snippet table(books: Books)}
    {@const groups = books.groups[grouping]}
    <TableView summary="{groups.length} groups and all firms">
      <thead>
        <tr>
          <th>{grouping === "cohort" ? "Registered" : "Code of conduct"}</th>
          <th>Filed</th>
          <th>Filed nil</th>
          <th>Nil share</th>
          <th>Named clients</th>
          <th>Named one</th>
          <th>25th pct</th>
          <th>Median</th>
          <th>75th pct</th>
          <th>90th pct</th>
          <th>Longest list</th>
          <th class="text-left">Named by</th>
        </tr>
      </thead>
      <tbody>
        {#each [...groups, books.all] as g (g.key)}
          <tr class={[g === books.all && "font-semibold"]}>
            <td>{g.label}</td>
            <td>{formatCount(filed(g))}</td>
            <td>{formatCount(g.nil.length)}</td>
            <td>{formatShare(g.nil.length, filed(g))}</td>
            <td>{formatCount(g.naming.length)}</td>
            <td>{formatCount(g.one)}</td>
            <td>{formatList(g.q1)}</td>
            <td>{formatList(g.median)}</td>
            <td>{formatList(g.q3)}</td>
            <td>{formatList(g.p90)}</td>
            <td>{formatCount(g.largest.clients)}</td>
            <td class="text-left font-normal">{g.largest.name}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
    <TableView summary="{filed(books.all)} firms, {formatQuarter(books.quarter)}">
      <thead>
        <tr>
          <th>Firm</th>
          <th>Clients named</th>
          <th>Registered since</th>
          <th class="text-left">Code of conduct</th>
        </tr>
      </thead>
      <tbody>
        {#each [...books.all.naming.toSorted((a, b) => b.clients - a.clients || a.name.localeCompare(b.name)), ...books.all.nil] as firm (firm.id)}
          <tr>
            <td>{firm.name}</td>
            <td>{firm.clients === 0 ? "nil" : formatCount(firm.clients)}</td>
            <td>{formatDay(firm.registered)}</td>
            <td class="text-left">{firm.code ? "declared" : "none declared"}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
