import { financialYearOfDay, quarterStart, toDate } from "../data";
import {
  formatCount,
  formatDay,
  formatFinancialYear,
  formatQuarter,
  formatQuarterMonths,
  plural,
} from "../format";
import type { Coverage, Quarter, State } from "./load";

// The loaded coverage as the chart draws it: ten sources on one axis of quarters, each a row of
// marks that already carry the words of their tooltip, and the notes that stand in a row's gaps.

/** What a row counts, beside its name: ["Firms with a return", "185"]. */
export type Fact = readonly [label: string, value: string];

export interface Mark {
  readonly key: string;
  /**
   * Where it stands, in quarters from the axis's first: a cell or a bar from `from` to `to`, a dot
   * where both are the same.
   */
  readonly from: number;
  readonly to: number;
  readonly state: State;
  /** What is written over a dot, and what where there is room for more; "" for nothing. */
  readonly label: string;
  readonly long: string;
  /** The quarter, year or day, as the tooltip's heading. */
  readonly when: string;
  readonly says: string;
  readonly facts: readonly Fact[];
  /** More lines under the facts: the firms fined that day. */
  readonly list: readonly string[];
}

/** Words on the chart: over a gap of the row, with a bracket, or in a stretch that has no marks. */
export interface Note {
  readonly text: string;
  readonly from: number;
  readonly to: number;
  readonly place: "over" | "in";
  readonly anchor: "start" | "middle" | "end";
}

export const GROUPS = {
  declared: "What firms declared",
  register: "Who was on the register",
  accounts: "The Registrar's accounts",
  undated: "No date at all",
} as const;
export type Group = keyof typeof GROUPS;

export interface Source {
  readonly key: string;
  readonly group: Group;
  readonly label: string;
  /** The tables, or the column, it is read from. */
  readonly tables: string;
  readonly shape: "cell" | "dot" | "bar";
  readonly marks: readonly Mark[];
  readonly notes: readonly Note[];
}

/** The band under the rows: what the Act does not ask a firm to state, so no table has it. */
export const NOWHERE = {
  label: "In no table",
  text: "who was lobbied, on what subject, how often, for what fee; lobbying by an organisation's own staff",
} as const;

/** What each state is called, in the key and in a tooltip. */
export const STATE_WORDS: Readonly<Record<State, string>> = {
  held: "Rows held",
  fragment: "Fragment of a file",
  unreadable: "Listed, but cannot be read",
  none: "No rows",
};

const longMonth = new Intl.DateTimeFormat("en-GB", { month: "long", timeZone: "UTC" });
/** "April to June 2023". */
export const months = (quarter: number): string =>
  `${longMonth.format(toDate(quarterStart(quarter)))} to ${longMonth.format(toDate(quarterStart(quarter + 1) - 1))} ${String(Math.floor(quarter / 4))}`;
/** "March 2020". */
export const monthOf = (day: number): string =>
  `${longMonth.format(toDate(day))} ${String(toDate(day).getUTCFullYear())}`;
export const quarterOfDay = (day: number): number =>
  toDate(day).getUTCFullYear() * 4 + Math.floor(toDate(day).getUTCMonth() / 3);

/**
 * How far the returns fall short of the register: the 31 March, before any leaving day is known,
 * at which the firms with a return for the quarter are the smallest part of the official count.
 */
export function shortfall(
  c: Coverage,
): { readonly quarter: number; readonly firms: number; readonly registrants: number } | undefined {
  return c.years
    .flatMap((y) => {
      const quarter = quarterOfDay(y.end);
      const firms = c.quarters.find((q) => q.quarter === quarter)?.firmsFiling ?? 0;
      return y.end < c.earliestCeased && firms > 0 && firms < y.registrants
        ? [{ quarter, firms, registrants: y.registrants }]
        : [];
    })
    .toSorted((a, b) => a.firms / a.registrants - b.firms / b.registrants)[0];
}

/**
 * Penalties in the statements of the years after the last that names a firm: the year with the
 * most pounds collected, and the latest year a statement counts the penalties issued.
 */
export function unnamedPenalties(c: Coverage): {
  readonly collected: { readonly year: number; readonly pounds: number } | undefined;
  readonly issued: { readonly year: number; readonly penalties: number } | undefined;
} {
  const last = c.penalties.at(-1);
  const later = c.years.filter((y) => last !== undefined && y.year > financialYearOfDay(last.day));
  return {
    collected: later
      .flatMap((y) =>
        y.penaltiesCollected !== undefined && y.penaltiesCollected > 0
          ? [{ year: y.year, pounds: y.penaltiesCollected }]
          : [],
      )
      .toSorted((a, b) => b.pounds - a.pounds)[0],
    issued: later
      .flatMap((y) =>
        y.penaltiesIssued !== undefined && y.penaltiesIssued > 0
          ? [{ year: y.year, penalties: y.penaltiesIssued }]
          : [],
      )
      .at(-1),
  };
}

/** The ten sources, in the order of the rows. */
export function sources(c: Coverage): readonly Source[] {
  const first = c.quarters[0].quarter;
  const n = c.quarters.length;
  const crawlQuarter = quarterOfDay(c.crawled);
  /** A day's place on the axis: its quarter, and how far through it the day is. */
  const slot = (day: number): number => {
    const q = quarterOfDay(day);
    return q - first + (day - quarterStart(q)) / (quarterStart(q + 1) - quarterStart(q));
  };
  const cells = (
    key: string,
    tell: (
      q: Quarter,
    ) => readonly [state: State, says: string, facts: readonly Fact[], list?: readonly string[]],
  ): readonly Mark[] =>
    c.quarters.map((q): Mark => {
      const [state, says, facts, list = []] = tell(q);
      return {
        key: `${key}-${String(q.quarter)}`,
        from: q.quarter - first,
        to: q.quarter - first + 1,
        state,
        label: "",
        long: "",
        when: `${formatQuarter(q.quarter)} · ${formatQuarterMonths(q.quarter)}`,
        says,
        facts,
        list,
      };
    });
  const dot = (
    key: string,
    at: number,
    state: State,
    when: string,
    says: string,
    facts: readonly Fact[],
    more: {
      readonly label?: string;
      readonly long?: string;
      readonly list?: readonly string[];
    } = {},
  ): Mark => ({
    key,
    from: at,
    to: at,
    state,
    label: more.label ?? "",
    long: more.long ?? more.label ?? "",
    when,
    says,
    facts,
    list: more.list ?? [],
  });
  /** Why a quarter has no return: it had not ended when the register was read, or it was never shown. */
  const absent = (q: Quarter, where: string): string =>
    q.quarter >= crawlQuarter
      ? `Not due yet: the quarter had not ended at the crawl of ${formatDay(c.crawled)}`
      : `On no ${where}, though returns were due`;

  const unpublished = c.quarters.find((q) => q.firmsFiling === 0 && q.quarter < crawlQuarter);
  const firstCeased = c.quarters.find((q) => q.ceased > 0) ?? c.quarters[0];
  const datedAhead = c.ceased - c.quarters.reduce((sum, q) => sum + q.ceased, 0);
  const lastPenalty = c.penalties.at(-1);
  const named = c.penalties.reduce((sum, p) => sum + p.firms.length, 0);
  const short = shortfall(c);
  const since = unnamedPenalties(c);
  const wentOn = since.collected !== undefined || since.issued !== undefined;

  return [
    {
      key: "returns",
      group: "declared",
      label: "Returns on firms' profiles",
      tables: "returns, return_clients",
      shape: "cell",
      marks: cells("returns", (q) =>
        q.firmsFiling > 0
          ? [
              "held",
              "Returns of firms whose profile still exists, as they read today",
              [
                ["Firms with a return", formatCount(q.firmsFiling)],
                ["Client rows on them", formatCount(q.clientRows)],
              ],
            ]
          : ["none", absent(q, "profile"), []],
      ),
      // Over every quarter that ended before the first leaving day: what is missing from them.
      notes:
        short === undefined
          ? []
          : [
              {
                text: `firms that left before ${formatDay(c.earliestCeased)} are missing: ${formatCount(short.firms)} have a return for ${formatQuarterMonths(short.quarter)}, when the register had ${formatCount(short.registrants)}`,
                from: 0,
                to: firstCeased.quarter - first,
                place: "over",
                anchor: "middle",
              },
            ],
    },
    {
      key: "client-pages",
      group: "declared",
      label: "Client pages",
      tables: "client_page_registrants",
      shape: "cell",
      marks: cells("client-pages", (q) =>
        q.clientPageRows > 0
          ? [
              "held",
              "The same declarations, as each client's own page lists them",
              [["Rows naming a firm", formatCount(q.clientPageRows)]],
            ]
          : ["none", absent(q, "client page"), []],
      ),
      // The hole of this row and of the one over it.
      notes:
        unpublished === undefined
          ? []
          : [
              {
                text: `${months(unpublished.quarter)}: on no profile and no client page`,
                from: unpublished.quarter - first,
                to: unpublished.quarter - first + 1,
                place: "over",
                anchor: "end",
              },
            ],
    },
    {
      key: "quarterly-files",
      group: "declared",
      label: "Quarterly bulk files",
      tables: "bulk_files, quarterly_file_clients",
      shape: "cell",
      marks: cells("quarterly-files", (q) => {
        const facts: readonly Fact[] = [
          ["Firms in the file", formatCount(q.fileFirms)],
          ["Client rows held", formatCount(q.fileRows)],
          ["On the firm's return for this quarter", formatCount(q.fileOwn)],
          ["On its return for the quarter before", formatCount(q.filePrevious)],
        ];
        // The declarations of a quarter that no profile shows are in its file alone.
        const only =
          q.firmsFiling === 0 ? ["The only declarations for this quarter in any table"] : [];
        return q.file === "held"
          ? ["held", "The quarter's file, held whole", facts, only]
          : q.file === "fragment"
            ? [
                "fragment",
                "A fragment: the file names under half the firms that named clients",
                facts,
                only,
              ]
            : q.file === "unreadable"
              ? ["unreadable", "A file is listed, but its link answers 403", []]
              : ["none", "No file is listed for this quarter", []];
      }),
      notes: [],
    },
    {
      key: "register-files",
      group: "register",
      label: "Register files",
      tables: "bulk_files, register_editions",
      shape: "dot",
      marks: c.files.map((f) =>
        f.held
          ? dot(
              `file-${f.name}`,
              slot(f.newest),
              "held",
              f.name,
              `No file is dated: it stands at its newest record, of ${formatDay(f.newest)}`,
              [["Firms it names", formatCount(f.firms)]],
              {
                label: formatCount(f.firms),
                long: `${f.current ? "current" : `${String(f.year)} file`} · ${formatCount(f.firms)}`,
              },
            )
          : dot(
              `file-${f.name}`,
              f.year * 4 + 2 - first,
              "unreadable",
              f.name,
              "Listed, but its link answers 403. Nothing dates it: it stands at mid-year",
              [],
            ),
      ),
      notes: [],
    },
    {
      key: "registered",
      group: "register",
      label: "Registration days",
      tables: "registrants.registered_since",
      shape: "cell",
      marks: cells("registered", (q) =>
        q.registered > 0
          ? [
              "held",
              "Registration days of profiles that still exist",
              [["Profiles registered", formatCount(q.registered)]],
            ]
          : [
              "none",
              "No profile that still exists was registered in this quarter: not a gap in the source",
              [],
            ],
      ),
      // A quarter without a mark here is a count of none, where two rows up it is a gap in the source.
      notes: c.quarters
        .filter((q) => q.registered === 0)
        .map((q): Note => ({
          text: "no surviving profile registered",
          from: q.quarter - first,
          to: q.quarter - first + 1,
          place: "over",
          anchor: "middle",
        })),
    },
    {
      key: "ceased",
      group: "register",
      label: "Leaving days",
      tables: "registrants.ceased_on",
      shape: "cell",
      marks: cells("ceased", (q) =>
        q.ceased > 0
          ? [
              "held",
              "Ceasing days on profiles",
              [["Profiles ceased", formatCount(q.ceased)]],
              q.quarter === first + n - 1 && datedAhead > 0
                ? [
                    `${plural(datedAhead, "more profile")} ${datedAhead === 1 ? "gives" : "give"} a day past this axis, ${formatDay(c.latestCeased)}`,
                  ]
                : [],
            ]
          : [
              "none",
              quarterStart(q.quarter) < c.earliestCeased
                ? `No profile gives a leaving day before ${formatDay(c.earliestCeased)}: firms that left earlier are gone`
                : "No profile ceased in this quarter",
              [],
            ],
      ),
      notes: [
        {
          text: `no leaving day before ${formatDay(c.earliestCeased)}: earlier leavers are gone, with all their returns`,
          from: 0,
          to: firstCeased.quarter - first,
          place: "in",
          anchor: "end",
        },
      ],
    },
    {
      key: "head-count",
      group: "register",
      label: "Official head count",
      tables: "accounts_years",
      shape: "dot",
      marks: c.years.map((y) =>
        dot(
          `count-${String(y.year)}`,
          slot(y.end),
          "held",
          formatDay(y.end),
          y.statedIn === formatFinancialYear(y.year)
            ? `Registrants that day, from the statement of accounts ${y.statedIn}`
            : `Registrants that day, read from the statement of ${y.statedIn}: that of ${formatFinancialYear(y.year)} is not on GOV.UK`,
          [["Registrants", formatCount(y.registrants)]],
          { label: formatCount(y.registrants) },
        ),
      ),
      notes: [],
    },
    {
      key: "statement-text",
      group: "accounts",
      label: "Statement text",
      tables: "accounts_pages, accounts_documents",
      shape: "bar",
      marks: c.years.map((y): Mark => ({
        key: `text-${String(y.year)}`,
        from: Math.max(0, y.year * 4 - 3 - first),
        to: y.year * 4 + 1 - first,
        state: y.pages > 0 ? "held" : "none",
        label: "",
        long: "",
        when: `${formatFinancialYear(y.year)} · year to ${formatDay(y.end)}`,
        says:
          y.pages > 0
            ? "The statement of accounts, its text by page"
            : "No statement of accounts on GOV.UK for this year, so no text",
        facts:
          y.pages > 0
            ? [
                ["Pages of text held", formatCount(y.pages)],
                ["Documents listed", `${formatCount(y.documents)}, ${plural(y.pdfs, "PDF")}`],
              ]
            : [],
        list: [],
      })),
      notes: c.years
        .filter((y) => y.pages === 0)
        .map((y): Note => ({
          text: "no statement",
          from: Math.max(0, y.year * 4 - 3 - first),
          to: y.year * 4 + 1 - first,
          place: "over",
          anchor: "middle",
        })),
    },
    {
      key: "penalties",
      group: "accounts",
      label: "Named penalties",
      tables: "civil_penalties",
      shape: "dot",
      // A dot a penalty, so the dots of a day stack and can be counted.
      marks: c.penalties.flatMap((p) =>
        p.firms.map((firm, i) =>
          dot(
            `penalty-${String(p.day)}-${String(i)}`,
            slot(p.day),
            "held",
            formatDay(p.day),
            "A penalty notice that a statement of accounts names",
            [["Named penalties of that day", formatCount(p.firms.length)]],
            { list: [firm] },
          ),
        ),
      ),
      notes:
        lastPenalty === undefined
          ? []
          : [
              {
                text: `${formatCount(named)} named; no statement names a firm after ${monthOf(lastPenalty.day)}${wentOn ? ", though penalties went on" : ""}`,
                from: slot(lastPenalty.day),
                to: n,
                place: "in",
                anchor: "start",
              },
            ],
    },
    {
      key: "undated",
      group: "undated",
      label: "Officers and client records",
      tables: "officers, clients",
      shape: "dot",
      marks: [
        dot(
          "undated",
          slot(c.crawled),
          "held",
          `Crawl of ${formatDay(c.crawled)}`,
          "One state, as crawled: no row of either table carries a date",
          [
            ["Officer rows", formatCount(c.officerRows)],
            ["Client records", formatCount(c.clientRecords)],
          ],
        ),
      ],
      notes: [
        {
          text: `as crawled on ${formatDay(c.crawled)}: no history`,
          from: 0,
          to: slot(c.crawled),
          place: "in",
          anchor: "end",
        },
      ],
    },
  ];
}
