import type { Int32, Utf8 } from "apache-arrow";
import {
  NOT_MISDATED,
  RCL,
  groupBy,
  lastQuarter,
  loadFirms,
  loadReturns,
  once,
  quarterSql,
  read,
  sqlText,
} from "../data";

/**
 * The register has no client type: a client is a line of free text. Which names are a government is
 * a reading, made by hand over every client name and typed in here, by group in the order drawn.
 * The table's caption gives its rule and its day. A name is matched whole, so a new spelling is
 * missed until it is added. Gibraltar is so far only in a quarterly file, which makes no row.
 */
const READING = [
  {
    group: "Foreign",
    governments: {
      Qatar: [
        "The Government of Qatar",
        "State of Qatar",
        "Embassy of the State of Qatar in the UK",
        "Qatar Embassy",
        "Embassy of the State of Qatar",
      ],
      "Saudi Arabia": [
        "Embassy of the Kingdom of Saudi Arabia in the UK",
        "Minister of Communications and IT of the Kingdom of Saudi Arabia",
      ],
      Morocco: [
        "Embassy of the Kingdom of Morocco in the United Kingdom",
        "The Embassy of the Kingdom of Morocco in the United Kingdom",
      ],
      Japan: ["Embassy of Japan"],
      Poland: ["The Embassy of the Republic of Poland"],
      "United Arab Emirates": ["The Embassy of the United Arab Embassy"],
      Turkey: ["The Turkish Embassy"],
      India: ["High Commission of India"],
      Armenia: ["Government of Armenia"],
      Kosovo: ["Government of Kosovo", "Ministry of Foreign Affairs of Kosovo"],
      Pakistan: ["Government of Pakistan"],
      "St Kitts and Nevis": ["Government of St. Kitts & Nevis"],
      "Saint Lucia": ["The Government of Saint Lucia"],
      Libya: ["Libyan Government of National Unity", "House of Representatives, Libya"],
      "South Africa": ["South African Government"],
    },
  },
  {
    group: "UK overseas territories and Crown dependencies",
    governments: {
      "Cayman Islands": [
        "Cayman Islands Government",
        "Cayman Islands Government Office UK",
        "The Government of the Cayman Islands (London)",
        "Ministry of Financial Services and Commerce, Cayman Islands Govt",
        "Ministry of Financial Services and Commerce, Cayman Islands Government",
        "Cayman Islands",
      ],
      "British Virgin Islands": [
        "Government of the British Virgin Islands",
        "British Virgin Islands",
      ],
      "Isle of Man": ["Isle of Man Government", "Isle of Man Cabinet Office"],
      Gibraltar: ["His Majesty's Government of Gibraltar"],
    },
  },
  { group: "Devolved", governments: { Wales: ["Welsh Government"] } },
] as const satisfies readonly {
  readonly group: string;
  readonly governments: Readonly<Record<string, readonly string[]>>;
}[];

/** The one declaration in doubt: SME4Labour's list reads as its sponsors, not its clients. */
const IN_DOUBT = { firm: "001Tu00000DcXZoIAN", typed: "Qatar Embassy" } as const;

/** One firm's quarters with one government: a line from its first to its last. */
export interface Span {
  /** The firm's name today, also on its old returns, and its one short name. */
  readonly firm: string;
  readonly short: string;
  /** The quarters named, in order. */
  readonly on: readonly number[];
  readonly first: number;
  readonly last: number;
  /** 0, or higher where another firm's span for the same government runs alongside. */
  readonly lane: number;
}

/** A dot: a government's name on one firm's return for one quarter. */
export interface Declared {
  readonly span: Span;
  readonly quarter: number;
  /** The client name exactly as the return has it. */
  readonly typed: string;
  readonly doubt: boolean;
}

/** A row: a government that at least one return names. */
export interface Government {
  readonly name: string;
  readonly group: (typeof READING)[number]["group"];
  readonly first: number;
  readonly last: number;
  /** How many quarters have at least one firm's return naming it. */
  readonly quarters: number;
  /** In order of first quarter. */
  readonly spans: readonly Span[];
  readonly lanes: number;
  /** In order of quarter. */
  readonly declared: readonly Declared[];
}

export interface Governments {
  /** The last quarter with a return: the end of the axis. */
  readonly lastQuarter: number;
  /** By group, then by the first quarter named, then by name. */
  readonly rows: readonly Government[];
}

export const loadGovernments = once(async (): Promise<Governments> => {
  const names = READING.flatMap(({ governments }) =>
    Object.entries<readonly string[]>(governments).flatMap(([government, typed]) =>
      typed.map((name) => `(${sqlText(government)}, ${sqlText(name)})`),
    ),
  );
  const [firms, returns, named] = await Promise.all([
    loadFirms(),
    loadReturns(),
    read<{ government: Utf8; quarter: Int32; firm: Utf8; typed: Utf8 }>(
      `with reading(government, client_name) as (values
  ${names.join(",\n  ")})
select government, ${quarterSql()} as quarter, registrant_id as firm,
  client_name_as_listed as typed
from ${RCL}.return_clients
inner join reading using (client_name)
where ${NOT_MISDATED}
order by quarter, firm`,
      "returns naming a government",
    ),
  ]);

  const byGovernment = groupBy(named, (r) => r.government);
  const rows = READING.flatMap(({ group, governments }) =>
    Object.keys(governments)
      .flatMap((name): Government[] => {
        const its = byGovernment.get(name);
        if (its === undefined) return [];
        /** Each lane's last quarter so far. */
        const lanes: number[] = [];
        const spans: Span[] = [];
        const declared = [...groupBy(its, (r) => r.firm)].flatMap(([id, by]) => {
          const on = [...new Set(by.map((r) => r.quarter))];
          const [first, last] = [Math.min(...on), Math.max(...on)];
          const free = lanes.findIndex((end) => end < first);
          const lane = free === -1 ? lanes.length : free;
          lanes[lane] = last;
          const { name: firm, short } = firms.get(id) ?? { name: id, short: id };
          const span = { firm, short, on, first, last, lane };
          spans.push(span);
          return by.map(({ quarter, typed }): Declared => ({
            span,
            quarter,
            typed,
            doubt: id === IN_DOUBT.firm && typed === IN_DOUBT.typed,
          }));
        });
        return [
          {
            name,
            group,
            first: Math.min(...spans.map((s) => s.first)),
            last: Math.max(...lanes),
            quarters: new Set(its.map((r) => r.quarter)).size,
            spans,
            lanes: lanes.length,
            declared: declared.toSorted((a, b) => a.quarter - b.quarter),
          },
        ];
      })
      .toSorted((a, b) => a.first - b.first || a.name.localeCompare(b.name)),
  );
  return { lastQuarter: lastQuarter(returns), rows };
});
