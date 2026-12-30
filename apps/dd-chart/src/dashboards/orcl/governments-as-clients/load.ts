import type { Int32, Utf8 } from "apache-arrow";
import { palette, type CssColor } from "../../../palette";
import { NOT_MISDATED, TABLE, quarterSql, quarterYear, read, readAny, sqlText } from "../data";

// The register has no client type: a client is a line of free text. Which names are governments is
// therefore a reading, made once by hand over every client name and typed in here as exact strings.
// The lake then says which firm named each of them, and for which quarters.

export type Kind = "foreign" | "territory" | "devolved";

/** The three kinds in the order the key lists them, each with the hue of its dots. */
export const KINDS: Readonly<
  Record<Kind, { readonly label: string; readonly one: string; readonly colour: CssColor }>
> = {
  foreign: { label: "Foreign states", one: "Foreign state", colour: palette.categorical[0] },
  territory: {
    label: "UK overseas territories and Crown dependencies",
    one: "UK overseas territory or Crown dependency",
    colour: palette.categorical[1],
  },
  devolved: {
    label: "Devolved governments",
    one: "Devolved government",
    colour: palette.categorical[2],
  },
};
export const KIND_ORDER: readonly Kind[] = ["foreign", "territory", "devolved"];

/**
 * The reading: each government and every client name taken to be it. The rule is a national,
 * territorial or devolved government and its ministries, parliament, embassies and high commissions;
 * state agencies, state-owned bodies and local government are left out (`LEFT_OUT`). A name is matched
 * whole, so a new spelling is missed until it is added. Most names are on a return; one or two are
 * held only by a quarterly file or a client's page, and those make no dot (`Unreturned`).
 */
export const READING: readonly {
  readonly government: string;
  readonly kind: Kind;
  readonly names: readonly string[];
  /** What a reader of the row should know about how it was put together. */
  readonly gloss?: string;
}[] = [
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
  {
    government: "Libya",
    kind: "foreign",
    names: ["Libyan Government of National Unity", "House of Representatives, Libya"],
    gloss:
      "One row for two bodies that were rivals: the House of Representatives, the parliament in the east, and the Government of National Unity in Tripoli.",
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
  { government: "Gibraltar", kind: "territory", names: ["His Majesty's Government of Gibraltar"] },
  { government: "Wales", kind: "devolved", names: ["Welsh Government"] },
];

/**
 * What the reading leaves out, each name exactly as returns have it; only those the lake still holds
 * are listed or counted under the chart. State agencies and state-owned bodies; UK local government
 * (councils, London boroughs, combined authorities, the City's corporation), which is typed out as
 * no pattern tells `Medway Council` from `Design Council`; and names a search for "ministry", "crown"
 * or a country also finds: a nightclub, a property estate, an airline and (as its later returns under
 * another firm say, `Iceland Foods`) a grocer.
 */
const LEFT_OUT = {
  agencies: [
    "Board of Investment Mauritius",
    "South Africa Tourism",
    "South African Tourism",
    "Guernsey Finance",
    "The Guernsey Development Agency",
    "Libyan Post, Telecommunication & IT Holding Company",
    "Canada Pension Plan Investment Board",
  ],
  local: [
    "Argyll and Bute Council",
    "Birmingham City Council",
    "Cheshire and Warrington Combined Authority",
    "City of London Corporation",
    "City of York Council",
    "Corporation of London",
    "Coventry City Council",
    "Doncaster Metropolitan Borough Council",
    "East Devon District Council",
    "Essex County Council",
    "Gloucestershire County Council",
    "Kent County Council",
    "Liverpool City Council",
    "Liverpool City Region Combined Authority",
    "London Borough of Barking & Dagenham",
    "London Borough of Barking and Dagenham",
    "London Borough of Bexley",
    "London Borough of Hammersmith & Fulham",
    "London Borough of Hounslow",
    "London Borough of Thurrock",
    "London borough of Havering",
    "The London borough of Havering",
    "Medway Council",
    "North East Combined Authority",
    "Rotherham Metropolitan Borough Council",
    "Salford City Council",
    "Sedgemoor District Council",
    "Sheffield City Council",
    "South Tyneside Council",
    "Southend Council",
    "Staffordshire County Council",
    "Stockport Metropolitan Borough Council",
    "Suffolk County Council",
    "Sunderland City Council",
    "Swindon Borough Council",
    "Tameside Metropolitan Borough Council",
    "Tees Valley Combined Authority",
    "Wandsworth Council",
    "Wandsworth London Borough Council",
    "West Midlands Combined Authority",
    "West of England Combined Authority",
    "Wiltshire Council",
    "York and North Yorkshire Combined Authority",
  ],
  lookalikes: ["Ministry of Sound", "The Crown Estate", "Qatar Airways", "Iceland"],
} as const;
/** How the sentence under the chart puts a left-out name that needs a word more, or fewer. */
const SHOWN: Readonly<Partial<Record<string, string>>> = {
  "South Africa Tourism": "South African Tourism",
  "Libyan Post, Telecommunication & IT Holding Company": "Libyan Post",
  Iceland: "Iceland (the grocer)",
};

/**
 * Rows of the reading that may be no client at all: the name is a government's, but the list it
 * stands in reads as something else. They stay dots, and each count that leans on one says so.
 */
const DOUBTS: readonly { readonly firm: string; readonly name: string; readonly reads: string }[] =
  [{ firm: "SME4Labour Limited", name: "Qatar Embassy", reads: "sponsors or partners" }];

/** A firm as its line is named: today's register name without its legal form. */
const SHORT: Readonly<Partial<Record<string, string>>> = {
  "Lansons Communications Holdings Limited": "Lansons",
  "Lexington Communications Limited": "Lexington",
  "Portland PR Limited": "Portland",
  "AA Access Partnership Limited": "Access Partnership",
  "WPP Brands (UK) Limited": "WPP Brands",
  "Fullbrook Strategies Limited": "Fullbrook",
  "Whitehouse Communications Limited": "Whitehouse",
  "Shearwater Global Ltd": "Shearwater",
  "Garnish Hall Enterprises Ltd": "Garnish Hall",
  "APCO Worldwide Ltd": "APCO",
  "Eterna Partners Limited": "Eterna",
  "College Green Group Ltd": "College Green",
  "PricewaterhouseCoopers LLP (PWC)": "PwC",
};
export const short = (firm: string): string =>
  SHORT[firm] ?? firm.replace(/\s+(Limited|Ltd\.?|LLP|PLC)$/i, "");

const groupBy = <T, K>(items: readonly T[], key: (item: T) => K): Map<K, T[]> => {
  const groups = new Map<K, T[]>();
  for (const item of items) groups.set(key(item), [...(groups.get(key(item)) ?? []), item]);
  return groups;
};

/** One client row: a firm's return for a quarter names the government. A dot. */
export interface Mark {
  /** Its government's place in `Clients.governments`, and its span's in that government's `spans`. */
  readonly row: number;
  readonly span: number;
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  /** The firm under the name the register gives it today, whatever it was called then. */
  readonly firm: string;
  /** The client exactly as the return shows it. */
  readonly listed: string;
  /** How many clients that return names, this one among them. */
  readonly among: number;
  /** Whether the reading doubts that the row is a client (`DOUBTS`). */
  readonly doubt: boolean;
}

/** Where a declaration that no return shows is held: a quarterly file, or the client's own page. */
export type Source = "file" | "page";
/** What the firm's returns show for that quarter instead (`return_shows`). */
export type Shows = "no_profile" | "no_return" | "nil" | "other_clients" | "blank";
const isSource = (text: string): text is Source => text === "file" || text === "page";
const isShows = (text: string): text is Shows =>
  ["no_profile", "no_return", "nil", "other_clients", "blank"].includes(text);

/**
 * A declaration of the reading that no return shows: the firm has left the register, or its return
 * for the quarter is missing or was rewritten. A ring, never a dot, and in no count: the files and the
 * client pages repeat the returns, so they are read only for what the returns lack.
 */
export interface Unreturned {
  /** Its government's place among `Clients.governments` followed by `Clients.offReturns`. */
  readonly row: number;
  readonly quarter: number;
  readonly source: Source;
  readonly shows: Shows;
  /** The firm's entry, and its name today or, for an entry that is gone, the last one the files give. */
  readonly id: string;
  readonly firm: string;
  /** The client as the file or the page has it. */
  readonly listed: string;
}

/** A name other than today's that the register's yearly files give an entry, and the files' years. */
export interface Former {
  readonly name: string;
  readonly first: number;
  readonly last: number;
}

/** One firm's quarters with one government: a line from its first to its last. */
export interface Span {
  /** The firm's entry on the register, which is what a return belongs to. */
  readonly id: string;
  readonly firm: string;
  readonly short: string;
  readonly first: number;
  readonly last: number;
  /** The quarters named, in order: fewer than `last − first + 1` where the line has gaps. */
  readonly on: readonly number[];
  /** 0, or higher where another firm's span for the same government runs alongside. */
  readonly lane: number;
  readonly formerly: readonly Former[];
}

export interface Government {
  readonly name: string;
  readonly kind: Kind;
  readonly first: number;
  readonly last: number;
  /** The quarters with at least one firm's return naming it: none for one of `Clients.offReturns`. */
  readonly quarters: number;
  /** The ways returns type it, in the order they first appear. */
  readonly names: readonly string[];
  /** In order of first quarter. */
  readonly spans: readonly Span[];
  readonly lanes: number;
  /** A word on how the row was put together, or nothing. */
  readonly gloss: string;
}

export interface Clients {
  /** Those a return names, in order of the first quarter named, then by name. */
  readonly governments: readonly Government[];
  /** By government, quarter and firm. */
  readonly marks: readonly Mark[];
  /** Governments that only a quarterly file or a client's page names: under the others, uncounted. */
  readonly offReturns: readonly Government[];
  /** By government and quarter. */
  readonly unreturned: readonly Unreturned[];
  /** The first and last quarter of any return on the register: the x axis. */
  readonly first: number;
  readonly last: number;
  /** Quarters between them that no firm's returns show. */
  readonly missing: readonly number[];
  /** Every client row and distinct client name on the register, of which the reading is a sliver. */
  readonly rows: number;
  readonly clientNames: number;
  /** The names of the reading that a return uses. */
  readonly readNames: number;
  readonly kinds: Readonly<Record<Kind, number>>;
  /**
   * The quarters with the most governments named. `high` is the most; `low` is the most without the
   * rows in doubt, and `quarters` are all that reach `low`. With no doubt the two are one number.
   */
  readonly peak: {
    readonly quarters: readonly number[];
    readonly low: number;
    readonly high: number;
  };
  /** The calendar year with the most, and how many it has without the rows in doubt. */
  readonly year: { readonly year: number; readonly governments: number; readonly sure: number };
  /** The longest unbroken run of quarters up to the last one, if any is a year or longer. */
  readonly run: { readonly government: string; readonly since: number } | undefined;
  /** The rows in doubt, and what the list each stands in reads as. */
  readonly doubts: readonly { readonly mark: Mark; readonly reads: string }[];
  /** Names of the reading that are a place and nothing more, and the rows under them. */
  readonly bare: { readonly names: readonly string[]; readonly rows: number };
  /** What the reading leaves out and the lake holds: two lists for a sentence, and a count of names. */
  readonly leftOut: {
    readonly agencies: readonly string[];
    readonly local: number;
    readonly lookalikes: readonly string[];
  };
}

/** The governments named on returns, and what else the lake holds of them, from five reads. */
export async function loadClients(): Promise<Clients> {
  const reading = `with reading(government, client_name) as (values
  ${READING.flatMap((g, i) => g.names.map((name) => `(${String(i)}, ${sqlText(name)})`)).join(",\n  ")})`;
  const [named, quarters, others, elsewhere, former] = await Promise.all([
    // `among` counts a return's clients before the reading narrows them to one.
    read<{
      government: Int32;
      quarter: Int32;
      id: Utf8;
      firm: Utf8;
      client: Utf8;
      listed: Utf8;
      among: Int32;
    }>(
      `${reading},
sized as (
  select registrant_id, registrant_name, quarter_start, client_name, client_name_as_listed,
    count(*) over (partition by registrant_id, quarter_start, return_no)::int as among
  from ${TABLE.return_clients}
  where ${NOT_MISDATED}
)
select r.government::int as government, ${quarterSql("c.quarter_start")} as quarter,
  c.registrant_id as id, c.registrant_name as firm, c.client_name as client,
  c.client_name_as_listed as listed, c.among
from sized as c
inner join reading as r using (client_name)
order by government, quarter, firm`,
      "returns naming a government",
    ),
    read<{ quarter: Int32; rows: Int32; names: Int32 }>(
      `select ${quarterSql()} as quarter, count(*)::int as rows,
  (select count(distinct client_name)::int from ${TABLE.return_clients}) as names
from ${TABLE.return_clients}
group by all
order by quarter`,
      "client rows by quarter",
    ),
    readAny<{ name: Utf8 }>(
      `select distinct client_name as name from ${TABLE.return_clients}
where client_name in (${Object.values(LEFT_OUT).flat().map(sqlText).join(", ")})`,
    ),
    // The same declarations as the files and the client pages hold them, where no return shows one.
    readAny<{
      government: Int32;
      quarter: Int32;
      source: Utf8;
      shows: Utf8;
      id: Utf8;
      firm: Utf8;
      listed: Utf8;
    }>(
      `${reading}
select r.government::int as government, ${quarterSql("f.quarter_start")} as quarter, 'file' as source,
  f.return_shows as shows, f.registrant_id as id, g.registrant_name as firm,
  f.client_name_as_listed as listed
from ${TABLE.quarterly_file_clients} as f
inner join reading as r using (client_name)
inner join ${TABLE.registrants} as g on g.registrant_id = f.registrant_id
where f.return_shows <> 'this_client'
union all
select r.government::int, ${quarterSql("p.quarter_start")}, 'page',
  p.return_shows, p.registrant_id, p.registrant_name, p.client_name
from ${TABLE.client_page_registrants} as p
inner join reading as r using (client_name)
where p.return_shows <> 'this_client'
order by government, quarter, source`,
    ),
    // Names are today's on old returns; the yearly files keep the name of their day.
    readAny<{ id: Utf8; name: Utf8; first: Int32; last: Int32 }>(
      `${reading}
select e.registrant_id as id, e.registrant_name as name,
  min(e.register_year)::int as first, max(e.register_year)::int as last
from ${TABLE.register_editions} as e
inner join ${TABLE.registrants} as g on g.registrant_id = e.registrant_id
where lower(e.registrant_name) <> lower(g.registrant_name)
  and e.registrant_id in (
    select c.registrant_id from ${TABLE.return_clients} as c inner join reading using (client_name)
  )
group by all
order by id, first`,
    ),
  ]);

  const [first, last] = [quarters[0]?.quarter ?? 0, quarters.at(-1)?.quarter ?? 0];
  const published = new Set(quarters.map((q) => q.quarter));
  const missing = Array.from({ length: last - first + 1 }, (_, i) => first + i).filter(
    (q) => !published.has(q),
  );

  // A government of the reading that no return names has no row here: see `offReturns`.
  const governments = READING.map((g, i) => ({
    ...g,
    rows: named.filter((r) => r.government === i),
  }))
    .filter((g) => g.rows.length > 0)
    .map(({ government, kind, gloss = "", rows }): Government => {
      const lanes: number[] = [];
      const spans = [...groupBy(rows, (r) => r.id)]
        .map(([id, its]) => {
          const on = [...new Set(its.map((r) => r.quarter))].toSorted((a, b) => a - b);
          const firm = its[0]?.firm ?? "";
          return {
            id,
            firm,
            short: short(firm),
            first: on[0] ?? first,
            last: on.at(-1) ?? first,
            on,
            formerly: former.filter((f) => f.id === id),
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
      return {
        name: government,
        kind,
        first: Math.min(...spans.map((s) => s.first)),
        last: Math.max(...spans.map((s) => s.last)),
        quarters: new Set(rows.map((r) => r.quarter)).size,
        names: [...new Set(rows.map((r) => r.client))],
        spans,
        lanes: lanes.length,
        gloss,
      };
    })
    .toSorted((a, b) => a.first - b.first || a.name.localeCompare(b.name));

  const nameOf = (government: number): string => READING[government]?.government ?? "";
  const returned = new Map(governments.map((g, i) => [g.name, i]));
  const dotted = named
    .map((r) => {
      const row = returned.get(nameOf(r.government)) ?? 0;
      const doubt = DOUBTS.find((d) => d.firm === r.firm && d.name === r.client);
      const mark: Mark = {
        row,
        span: governments[row]?.spans.findIndex((s) => s.id === r.id) ?? 0,
        quarter: r.quarter,
        firm: r.firm,
        listed: r.listed,
        among: r.among,
        doubt: doubt !== undefined,
      };
      return { mark, reads: doubt?.reads };
    })
    .toSorted(
      (a, b) =>
        a.mark.row - b.mark.row || a.mark.quarter - b.mark.quarter || a.mark.span - b.mark.span,
    );
  const marks = dotted.map((r) => r.mark);

  // What only a file or a client page holds: not a respelling of what the same firm's return for the
  // quarter already names, and once where both hold it.
  const key = (r: { government: number; quarter: number; id: string }): string =>
    `${String(r.government)}|${String(r.quarter)}|${r.id}`;
  const onReturn = new Set(named.map(key));
  const lacking = [...groupBy(elsewhere, key)]
    .flatMap(([at, its]) => (onReturn.has(at) ? [] : its.slice(0, 1)))
    .flatMap(({ source, shows, ...r }) =>
      isSource(source) && isShows(shows) ? [{ ...r, source, shows }] : [],
    );
  const offReturns = READING.map((g, i) => ({
    ...g,
    on: lacking.filter((r) => r.government === i).map((r) => r.quarter),
  }))
    .filter((g) => !returned.has(g.government) && g.on.length > 0)
    .map(({ government, kind, gloss = "", on }): Government => ({
      name: government,
      kind,
      first: Math.min(...on),
      last: Math.max(...on),
      quarters: 0,
      names: [],
      spans: [],
      lanes: 1,
      gloss,
    }))
    .toSorted((a, b) => a.first - b.first || a.name.localeCompare(b.name));
  const drawn = new Map([...governments, ...offReturns].map((g, i) => [g.name, i]));
  const unreturned = lacking
    .map((r): Unreturned => ({
      row: drawn.get(nameOf(r.government)) ?? 0,
      quarter: r.quarter,
      source: r.source,
      shows: r.shows,
      id: r.id,
      firm: r.firm,
      listed: r.listed,
    }))
    .toSorted((a, b) => a.row - b.row || a.quarter - b.quarter);

  /** How many governments each quarter or year has, with the rows in doubt and without them. */
  const tally = <K>(of: readonly Mark[], by: (mark: Mark) => K): Map<K, number> =>
    new Map([...groupBy(of, by)].map(([at, its]) => [at, new Set(its.map((m) => m.row)).size]));
  const sure = marks.filter((m) => !m.doubt);
  const yearOf = (m: Mark): number => quarterYear(m.quarter);
  const inQuarter = tally(marks, (m) => m.quarter);
  const low = Math.max(0, ...tally(sure, (m) => m.quarter).values());
  const [year, most] = [...tally(marks, yearOf)].toSorted(
    (a, b) => b[1] - a[1] || a[0] - b[0],
  )[0] ?? [quarterYear(first), 0];

  // How far back from the last quarter each government is on a return without a break.
  const runs = governments
    .map((g, row) => {
      const on = new Set(marks.filter((m) => m.row === row).map((m) => m.quarter));
      let since = last + 1;
      while (on.has(since - 1)) since -= 1;
      return { government: g.name, since };
    })
    .filter((r) => last - r.since + 1 >= 4)
    .toSorted((a, b) => a.since - b.since);

  const count = (kind: Kind): number => governments.filter((g) => g.kind === kind).length;
  const bare = named.filter((r) => r.client === nameOf(r.government));
  const held = new Set(others.map((o) => o.name));
  const shown = (names: readonly string[]): readonly string[] => [
    ...new Set(names.filter((name) => held.has(name)).map((name) => SHOWN[name] ?? name)),
  ];
  return {
    governments,
    marks,
    offReturns,
    unreturned,
    first,
    last,
    missing,
    rows: quarters.reduce((sum, q) => sum + q.rows, 0),
    clientNames: quarters[0]?.names ?? 0,
    readNames: governments.reduce((sum, g) => sum + g.names.length, 0),
    kinds: {
      foreign: count("foreign"),
      territory: count("territory"),
      devolved: count("devolved"),
    },
    peak: {
      quarters: [...inQuarter]
        .filter(([, n]) => n >= low)
        .map(([quarter]) => quarter)
        .toSorted((a, b) => a - b),
      low,
      high: Math.max(0, ...inQuarter.values()),
    },
    year: { year, governments: most, sure: tally(sure, yearOf).get(year) ?? 0 },
    run: runs[0],
    doubts: dotted.flatMap(({ mark, reads }) => (reads === undefined ? [] : [{ mark, reads }])),
    bare: { names: [...new Set(bare.map((r) => r.client))], rows: bare.length },
    leftOut: {
      agencies: shown(LEFT_OUT.agencies),
      local: LEFT_OUT.local.filter((name) => held.has(name)).length,
      lookalikes: shown(LEFT_OUT.lookalikes),
    },
  };
}
