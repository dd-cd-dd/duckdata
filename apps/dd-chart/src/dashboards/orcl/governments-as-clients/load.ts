import type { Int32, Utf8 } from "apache-arrow";
import {
  LAST_QUARTER,
  MISSING_QUARTER,
  NOT_MISDATED,
  TABLE,
  dayOf,
  loadFirms,
  once,
  quarterSql,
  read,
  readAny,
  sqlText,
  type TypedIn,
} from "../data";

// The register has no client type: a client is a line of free text. Which client names are a
// government is therefore a reading, made once by hand over every name and typed in below as exact
// strings. The data then says which firm named each of them, and for which quarters.

/** The three groups of rows, in the order they are drawn, each under its subhead. */
export type Group = "foreign" | "territory" | "devolved";
export const GROUPS = {
  foreign: "Foreign",
  territory: "UK overseas territories and Crown dependencies",
  devolved: "Devolved",
} as const satisfies Readonly<Record<Group, string>>;
const GROUP_ORDER: readonly Group[] = ["foreign", "territory", "devolved"];

/**
 * The reading: each government and every client name taken to be it, 20 governments and 35 names.
 * The rule is a national, territorial or devolved government and its ministries, parliament,
 * embassies and high commissions; state agencies, state-owned bodies and UK councils are left out.
 * A name is matched whole, so a new spelling is missed until it is added. Two of the names are held
 * only by a quarterly file or a client's page, and those make no dot.
 *
 * With it, what else of the reading the table's caption states: two names that only sound official
 * (`lookalikes`), a place's name with nothing after it that is left out, as it may as well be a
 * company (`placesOnly`), the row that stands for more than one body (`joined`), and the
 * declarations whose list reads as something other than clients (`doubts`, each a firm's id, the
 * name and what its list reads as).
 */
export const GOVERNMENT_NAMES = {
  typedOn: dayOf(2026, 12, 30),
  from: "a reading by hand of every client name on a return",
  governments: [
    {
      government: "Qatar",
      kind: "foreign",
      names: [
        "The Government of Qatar",
        "State of Qatar",
        "Embassy of the State of Qatar in the UK",
        "Qatar Embassy",
        "Embassy of the State of Qatar",
      ],
    },
    {
      government: "Saudi Arabia",
      kind: "foreign",
      names: [
        "Embassy of the Kingdom of Saudi Arabia in the UK",
        "Minister of Communications and IT of the Kingdom of Saudi Arabia",
      ],
    },
    {
      government: "Morocco",
      kind: "foreign",
      names: [
        "Embassy of the Kingdom of Morocco in the United Kingdom",
        "The Embassy of the Kingdom of Morocco in the United Kingdom",
      ],
    },
    { government: "Japan", kind: "foreign", names: ["Embassy of Japan"] },
    { government: "Poland", kind: "foreign", names: ["The Embassy of the Republic of Poland"] },
    {
      government: "United Arab Emirates",
      kind: "foreign",
      names: ["The Embassy of the United Arab Embassy"],
    },
    { government: "Turkey", kind: "foreign", names: ["The Turkish Embassy"] },
    { government: "India", kind: "foreign", names: ["High Commission of India"] },
    { government: "Armenia", kind: "foreign", names: ["Government of Armenia"] },
    {
      government: "Kosovo",
      kind: "foreign",
      names: ["Government of Kosovo", "Ministry of Foreign Affairs of Kosovo"],
    },
    { government: "Pakistan", kind: "foreign", names: ["Government of Pakistan"] },
    {
      government: "St Kitts and Nevis",
      kind: "foreign",
      names: ["Government of St. Kitts & Nevis"],
    },
    { government: "Saint Lucia", kind: "foreign", names: ["The Government of Saint Lucia"] },
    // One row for two bodies: `joined` says which.
    {
      government: "Libya",
      kind: "foreign",
      names: ["Libyan Government of National Unity", "House of Representatives, Libya"],
    },
    { government: "South Africa", kind: "foreign", names: ["South African Government"] },
    {
      government: "Cayman Islands",
      kind: "territory",
      names: [
        "Cayman Islands Government",
        "Cayman Islands Government Office UK",
        "The Government of the Cayman Islands (London)",
        "Ministry of Financial Services and Commerce, Cayman Islands Govt",
        "Ministry of Financial Services and Commerce, Cayman Islands Government",
        "Cayman Islands",
      ],
    },
    {
      government: "British Virgin Islands",
      kind: "territory",
      names: ["Government of the British Virgin Islands", "British Virgin Islands"],
    },
    {
      government: "Isle of Man",
      kind: "territory",
      names: ["Isle of Man Government", "Isle of Man Cabinet Office"],
    },
    {
      government: "Gibraltar",
      kind: "territory",
      names: ["His Majesty's Government of Gibraltar"],
    },
    { government: "Wales", kind: "devolved", names: ["Welsh Government"] },
  ],
  lookalikes: ["Ministry of Sound", "Qatar Airways"],
  placesOnly: ["Iceland"],
  joined: [
    {
      government: "Libya",
      bodies: "two rival bodies, the House of Representatives and the Government of National Unity",
    },
  ],
  doubts: [{ firm: "001Tu00000DcXZoIAN", name: "Qatar Embassy", reads: "sponsors" }],
} as const satisfies TypedIn & {
  readonly governments: readonly {
    readonly government: string;
    readonly kind: Group;
    readonly names: readonly string[];
  }[];
  readonly lookalikes: readonly string[];
  readonly placesOnly: readonly string[];
  readonly joined: readonly { readonly government: string; readonly bodies: string }[];
  readonly doubts: readonly {
    readonly firm: string;
    readonly name: string;
    readonly reads: string;
  }[];
};

/**
 * What the reading finds in the data as read on 30 Dec 2026: the numbers in the title, deck and
 * note until the data is in, after which they are counted from it.
 */
export const AS_READ = { governments: 19, foreign: 15, names: 33 } as const;

/** One firm's quarters with one government: a line from its first to its last. */
export interface Span {
  /** The firm's id, which is what a return belongs to: two firms share a short name. */
  readonly id: string;
  /** The firm's name today, also on its old returns, and its one short name. */
  readonly firm: string;
  readonly short: string;
  readonly first: number;
  readonly last: number;
  /** The quarters named, in order: fewer than `last - first + 1` where the line has gaps. */
  readonly on: readonly number[];
  /** 0, or higher where another firm's span for the same government runs alongside. */
  readonly lane: number;
}

/** A row: a government that at least one return names. */
export interface Government {
  readonly name: string;
  readonly group: Group;
  readonly first: number;
  readonly last: number;
  /** The quarters with at least one firm's return naming it. */
  readonly quarters: number;
  /** In order of first quarter. */
  readonly spans: readonly Span[];
  readonly lanes: number;
}

/** A dot: one client name of the reading on one firm's return for one quarter. */
export interface Declared {
  /** Its government's place in `Governments.rows`, and its span's in that government's `spans`. */
  readonly row: number;
  readonly span: number;
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  /** The client name exactly as the return has it. */
  readonly typed: string;
  /** How many client names that return has, this one among them. */
  readonly among: number;
  /** What the list it stands in reads as, where that is not clients (`GOVERNMENT_NAMES.doubts`). */
  readonly doubt: string | undefined;
}

/**
 * A declaration of the reading that no return shows: only a quarterly file or a client's own page
 * holds it. No dot, and in no count: those two tables repeat the returns, so they are read only for
 * what the returns lack.
 */
export interface Elsewhere {
  readonly government: string;
  /** Whether a return names the government at all: if not, it has no row. */
  readonly row: boolean;
  readonly quarter: number;
  readonly source: "file" | "page";
  readonly short: string;
  readonly typed: string;
}

export interface Governments {
  /** Those a return names: by group, then by the first quarter named, then by name. */
  readonly rows: readonly Government[];
  /** How many rows each group has. */
  readonly groups: Readonly<Record<Group, number>>;
  /** By row, quarter and span. */
  readonly declared: readonly Declared[];
  /** The client names of the reading that a return has. */
  readonly names: number;
  /** The reading itself: how many governments and client names are typed in. */
  readonly listed: { readonly governments: number; readonly names: number };
  /** By government and quarter. */
  readonly elsewhere: readonly Elsewhere[];
  /** The names that only sound official, where a return has them. */
  readonly lookalikes: readonly string[];
  /** The places' names with nothing after them that are left out, where a return has them. */
  readonly placesOnly: readonly string[];
  /**
   * The client names of the reading that are a government's own name with nothing after it, in the
   * order of the rows, and how many declarations are typed so.
   */
  readonly bare: { readonly names: readonly string[]; readonly declarations: number };
  /** The rows that stand for more than one body, and which bodies. */
  readonly joined: readonly { readonly government: string; readonly bodies: string }[];
  /** The longest unbroken run of quarters up to the last one, where it is a year or longer. */
  readonly run: { readonly row: number; readonly since: number } | undefined;
}

/** Map.groupBy, which the ES2023 target lacks: members in input order, keys in first-seen order. */
const groupBy = <T, K>(items: readonly T[], key: (item: T) => K): Map<K, T[]> => {
  const groups = new Map<K, T[]>();
  for (const item of items) groups.set(key(item), [...(groups.get(key(item)) ?? []), item]);
  return groups;
};

const isSource = (text: string): text is Elsewhere["source"] => text === "file" || text === "page";

/** The governments named on returns, and what else the data holds of them, from three reads. */
export const loadGovernments = once(async (): Promise<Governments> => {
  const listed = GOVERNMENT_NAMES.governments;
  const reading = `with reading(government, client_name) as (values
  ${listed.flatMap((g, i) => g.names.map((name) => `(${String(i)}, ${sqlText(name)})`)).join(",\n  ")})`;
  // As plain strings, to ask of a name read from the data which of the two lists has it.
  const lookalike: readonly string[] = GOVERNMENT_NAMES.lookalikes;
  const placeOnly: readonly string[] = GOVERNMENT_NAMES.placesOnly;
  const [firms, named, others, unread] = await Promise.all([
    loadFirms(),
    // `among` counts a return's client names before the reading narrows them to one.
    read<{
      government: Int32;
      quarter: Int32;
      firm: Utf8;
      name: Utf8;
      typed: Utf8;
      among: Int32;
    }>(
      `${reading},
sized as (
  select registrant_id, quarter_start, client_name, client_name_as_listed,
    count(*) over (partition by registrant_id, quarter_start, return_no)::int as among
  from ${TABLE.return_clients}
  where ${NOT_MISDATED}
)
select r.government::int as government, ${quarterSql("c.quarter_start")} as quarter,
  c.registrant_id as firm, c.client_name as name, c.client_name_as_listed as typed, c.among
from sized as c
inner join reading as r using (client_name)
order by government, quarter, firm`,
      "returns naming a government",
    ),
    // The same declarations as the files and the client pages hold them, where no return of the
    // same firm names the government for the quarter. Read for the caption only, never added.
    readAny<{ government: Int32; quarter: Int32; source: Utf8; firm: Utf8; typed: Utf8 }>(
      `${reading},
on_return as (
  select distinct r.government, c.quarter_start, c.registrant_id
  from ${TABLE.return_clients} as c
  inner join reading as r using (client_name)
),
elsewhere as (
  select r.government, f.quarter_start, 'file' as source, f.registrant_id,
    f.client_name_as_listed as typed
  from ${TABLE.quarterly_file_clients} as f
  inner join reading as r using (client_name)
  union all
  select r.government, p.quarter_start, 'page', p.registrant_id, p.client_name
  from ${TABLE.client_page_registrants} as p
  inner join reading as r using (client_name)
)
select distinct on (government, quarter_start, registrant_id)
  government::int as government, ${quarterSql()} as quarter, source, registrant_id as firm, typed
from elsewhere
anti join on_return using (government, quarter_start, registrant_id)
order by government, quarter_start, registrant_id, source`,
    ),
    readAny<{ name: Utf8 }>(
      `select distinct client_name as name from ${TABLE.return_clients}
where client_name in (${[...lookalike, ...placeOnly].map(sqlText).join(", ")})
order by name`,
    ),
  ]);

  // A government of the reading that no return names has no row.
  const rows = listed
    .flatMap((g, i): Government[] => {
      const its = named.filter((r) => r.government === i);
      if (its.length === 0) return [];
      const lanes: number[] = [];
      const spans = [...groupBy(its, (r) => r.firm)]
        .map(([id, by]) => {
          const on = [...new Set(by.map((r) => r.quarter))].toSorted((a, b) => a - b);
          const firm = firms.get(id);
          return {
            id,
            firm: firm?.name ?? id,
            short: firm?.short ?? id,
            first: Math.min(...on),
            last: Math.max(...on),
            on,
          };
        })
        .toSorted((a, b) => a.first - b.first || a.firm.localeCompare(b.firm))
        .map((span): Span => {
          // The first lane whose last span ended before this one began.
          const free = lanes.findIndex((end) => end < span.first);
          const lane = free === -1 ? lanes.length : free;
          lanes[lane] = span.last;
          return { ...span, lane };
        });
      return [
        {
          name: g.government,
          group: g.kind,
          first: Math.min(...spans.map((s) => s.first)),
          last: Math.max(...spans.map((s) => s.last)),
          quarters: new Set(its.map((r) => r.quarter)).size,
          spans,
          lanes: lanes.length,
        },
      ];
    })
    .toSorted(
      (a, b) =>
        GROUP_ORDER.indexOf(a.group) - GROUP_ORDER.indexOf(b.group) ||
        a.first - b.first ||
        a.name.localeCompare(b.name),
    );

  const rowOf = new Map(rows.map((g, at) => [g.name, at]));
  const nameOf = (government: number): string => listed[government]?.government ?? "";
  const declared = named
    .map((r): Declared => {
      const row = rowOf.get(nameOf(r.government)) ?? 0;
      return {
        row,
        span: rows[row]?.spans.findIndex((s) => s.id === r.firm) ?? 0,
        quarter: r.quarter,
        typed: r.typed,
        among: r.among,
        doubt: GOVERNMENT_NAMES.doubts.find((d) => d.firm === r.firm && d.name === r.name)?.reads,
      };
    })
    .toSorted((a, b) => a.row - b.row || a.quarter - b.quarter || a.span - b.span);

  // How far back from the last quarter each government is on a return without a break; the quarter
  // that was never published breaks no run.
  const runs = rows
    .map((_, row) => {
      const on = new Set(declared.filter((d) => d.row === row).map((d) => d.quarter));
      let since = LAST_QUARTER + 1;
      while (on.has(since - 1) || (since - 1 === MISSING_QUARTER && on.has(since - 2))) since -= 1;
      return { row, since };
    })
    .filter((r) => LAST_QUARTER - r.since + 1 >= 4)
    .toSorted((a, b) => a.since - b.since);

  const count = (group: Group): number => rows.filter((g) => g.group === group).length;
  const bare = named.filter((r) => r.name === nameOf(r.government));
  return {
    rows,
    groups: {
      foreign: count("foreign"),
      territory: count("territory"),
      devolved: count("devolved"),
    },
    declared,
    names: new Set(named.map((r) => r.name)).size,
    listed: {
      governments: listed.length,
      names: listed.reduce((sum, g) => sum + g.names.length, 0),
    },
    elsewhere: others
      .flatMap(({ government, source, firm, ...r }): Elsewhere[] =>
        isSource(source)
          ? [
              {
                ...r,
                government: nameOf(government),
                row: rowOf.has(nameOf(government)),
                source,
                short: firms.get(firm)?.short ?? firm,
              },
            ]
          : [],
      )
      .toSorted((a, b) => a.quarter - b.quarter || a.government.localeCompare(b.government)),
    lookalikes: unread.map((u) => u.name).filter((name) => lookalike.includes(name)),
    placesOnly: unread.map((u) => u.name).filter((name) => placeOnly.includes(name)),
    bare: {
      names: rows.map((g) => g.name).filter((name) => bare.some((r) => r.name === name)),
      declarations: bare.length,
    },
    joined: GOVERNMENT_NAMES.joined.filter((j) => rowOf.has(j.government)),
    run: runs[0],
  };
});
