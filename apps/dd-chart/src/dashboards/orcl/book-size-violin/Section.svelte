<script lang="ts">
  // How long the client lists of one quarter are, firm by firm: the page's one comparison of whole
  // distributions, on the quarter and the firms of the treemap before it.
  import { LAST_QUARTER, SURVIVORSHIP_POINTER, dayOf, type TypedIn } from "../data";
  import { formatCount, formatDay, formatQuarter, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { BANDWIDTH, loadBooks, type Books, type Group } from "./load";

  const load = loadBooks();
  const QUARTER = formatQuarter(LAST_QUARTER);
  /** What was read, for the numbers in the title and the note; the Frame says so if the read fails. */
  let loaded = $state.raw<Books>();
  let failed = $state(false);
  load.then(
    (books) => (loaded = books),
    () => (failed = true),
  );

  /**
   * What the title and the note state, typed in as counted for 2026 Q3: held only while the read is
   * on its way, which then states them itself. A read that fails takes them down again.
   */
  const MEASURED = {
    typedOn: dayOf(2026, 12, 30),
    from: "the returns for 2026 Q3 in the data, as counted when this chart was built",
    median: 4,
    newest: 2,
    since: 2024,
    fewest: 27,
    most: 61,
  } as const satisfies TypedIn & {
    readonly median: number;
    readonly newest: number;
    readonly since: number;
    readonly fewest: number;
    readonly most: number;
  };
  const facts = $derived.by(() => {
    const newest = loaded?.groups.at(-1);
    if (loaded === undefined || newest === undefined) return MEASURED;
    const sizes = loaded.groups.map((g) => g.naming.length);
    return {
      median: loaded.overall.median,
      newest: newest.median,
      since: newest.from,
      fewest: Math.min(...sizes),
      most: Math.max(...sizes),
    };
  });

  const filed = (g: Group): number => g.naming.length + g.nil.length;
  /**
   * What the table says around its rows. Above it: what was counted, whose medians these are and
   * how a shape is made. Under it: the four groups in figures and the checks on the newest one.
   */
  function words({ overall, groups, blank, early, checks }: Books): {
    caption: string[];
    detail: string[];
  } {
    const q = `Q${String(checks.quarter)}`;
    const { all, young, oldest } = checks;
    const same = young.medians.every((m) => m === young.medians[0]);
    const newest = groups.at(-1);
    return {
      caption: [
        `Every firm with a return for ${QUARTER}, the quarter and the firms of chart 3: ${plural(overall.naming, "firm")} naming clients and ${formatCount(overall.nil)} filing nil${
          blank === 0 ? "" : `, and not the ${formatCount(blank)} whose return is blank`
        }. Medians and quartiles are of the firms naming clients: a median list of ${formatCount(overall.median)} names, the middle half ${formatCount(overall.q1)} to ${formatCount(overall.q3)}. With a nil return counted as a list of none, the median of all ${formatCount(overall.naming + overall.nil)} is ${formatCount(overall.medianFiled)}${
          newest === undefined
            ? ""
            : `, and ${formatCount(newest.medianFiled)} for firms registered since ${String(newest.from)}`
        }.`,
        `Each shape is a Gaussian kernel estimate on log10 of the lists, bandwidth ${String(BANDWIDTH)}, reflected at one client and cut at the group's shortest and longest list; the four are drawn on one scale, so the area of a shape follows its number of firms.`,
      ],
      detail: [
        `Among the ${formatCount(overall.naming)} naming clients, ${formatCount(overall.upToFour)} name four or fewer, ${formatCount(overall.one)} name one and ${formatCount(overall.twentyPlus)} name twenty or more. By year of registration: ${groups
          .map(
            (g) =>
              `${g.label}, ${formatCount(filed(g))} filed, ${formatCount(g.nil.length)} nil and ${formatCount(g.naming.length)} naming clients, median ${formatCount(g.median)}, middle half ${formatCount(g.q1)} to ${formatCount(g.q3)}, largest ${formatCount(g.largest.clients)} (${g.largest.short})`,
          )
          .join(
            "; ",
          )}. The day of registration is the one the Registrar holds; ${plural(early, "firm")} ${
          early === 1 ? "has" : "have"
        } returns from more than a quarter before it.`,
        `Two checks on the newest group's short lists, on the returns for ${q} of each year. Firms within about three years of registering, in the year of the return or the two before, named ${
          same
            ? `a median of ${formatCount(young.medians[0] ?? 0)} in every ${q} from ${String(young.from)} to ${String(young.to)}`
            : `medians of ${young.medians.map(formatCount).join(", ")} in the ${q}s of ${String(young.from)} to ${String(young.to)}`
        }. The firms of ${oldest.label} that are still here named a median of ${formatCount(oldest.early.median)} in the ${q}s of ${String(oldest.early.from)} to ${String(oldest.early.to)} and ${formatCount(oldest.late.median)} in those of ${String(oldest.late.from)} to ${String(oldest.late.to)}. Among all firms naming clients, the ${q} median was ${
          all.low === all.high
            ? formatCount(all.low)
            : `between ${formatCount(all.low)} and ${formatCount(all.high)}`
        } in every year from ${String(all.from)} to ${String(all.to)}.`,
      ],
    };
  }
</script>

<Frame
  kind="understanding"
  position={4}
  title={failed
    ? `Client lists for ${QUARTER}: how many clients each firm named, by the year it registered`
    : `Firms that named clients for ${QUARTER} listed a median of ${formatCount(facts.median)}, and ${formatCount(facts.newest)} if registered since ${String(facts.since)}`}
  deck="Each dot is a firm at the number of clients it named for {QUARTER}, in four groups by the year it registered; the shape behind is the group's spread, and nil returns sit below the axis."
  {load}
  what="returns for {QUARTER}"
  height="480px"
  note="The older groups are survivors: {SURVIVORSHIP_POINTER}, so this does not show that lists grow with age.{failed
    ? ''
    : ` Each shape is smoothed from ${formatCount(facts.fewest)} to ${formatCount(facts.most)} firms: the dots are the data.`}"
>
  {#snippet children(books: Books)}
    <Chart {books} />
  {/snippet}
  {#snippet table(books: Books)}
    <TableView
      summary="{plural(
        books.overall.naming + books.overall.nil,
        'firm',
      )} for {QUARTER}: {formatCount(books.overall.naming)} naming clients and {formatCount(
        books.overall.nil,
      )} filing nil, as in chart 3"
      {...words(books)}
    >
      <thead>
        <tr>
          <th>Firm</th>
          <th class="text-left">Group, by year registered</th>
          <th>Registered on</th>
          <th>Clients named, {QUARTER}</th>
        </tr>
      </thead>
      <tbody>
        {#each books.groups as g (g.key)}
          {#each [...g.naming.toReversed(), ...g.nil] as firm (firm.id)}
            <tr>
              <td>{firm.name}</td>
              <td class="text-left">{g.label}</td>
              <td>{formatDay(firm.registered)}</td>
              <td>{firm.clients === 0 ? "nil" : formatCount(firm.clients)}</td>
            </tr>
          {/each}
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
