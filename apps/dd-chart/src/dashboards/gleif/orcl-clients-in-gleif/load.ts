import type { Bool, Int32, Utf8 } from "apache-arrow";
import { TABLE, once, read } from "../data";
import matchesCsv from "./matches.csv?raw";
import parentsCsv from "./parents.csv?raw";

// The clients that consultant lobbyists name have no identifier, only a typed name. matches.csv gives
// the entity in GLEIF that each name was matched to: matches.sql made it from the lake, with the pairs
// it leaves out read by hand, on ORCL of 2026-12-21 and GLEIF of 2026-12-30. The page joins it to
// what both hold today: who named each client and when, and the ultimate parent of each entity.

/** A row of a CSV file as its fields, a quoted one without its quotes. */
const fields = (line: string): string[] =>
  [...line.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)].map(
    (m) => m[1]?.replaceAll('""', '"') ?? m[2] ?? "",
  );
const rowsOf = (csv: string): string[][] => csv.trim().split(/\r?\n/).slice(1).map(fields);

/** The items of each key, in the order they come. Map.groupBy is not in the TypeScript lib this project compiles with. */
export function groupBy<K, T>(items: readonly T[], keyOf: (item: T) => K): Map<K, T[]> {
  const groups = new Map<K, T[]>();
  for (const item of items) {
    const key = keyOf(item);
    const group = groups.get(key);
    if (group === undefined) groups.set(key, [item]);
    else group.push(item);
  }
  return groups;
}

interface Match {
  /** The client's name as it is on the returns. */
  readonly client: string;
  readonly lei: string;
  readonly legalName: string;
  /** How the name was matched: "same name", "legal form ignored", "former name" ... */
  readonly method: string;
  readonly confidence: string;
}
const MATCHES: readonly Match[] = rowsOf(matchesCsv).map(
  ([client = "", lei = "", legalName = "", method = "", confidence = ""]) => {
    // The LEIs go into the SQL as they are, so nothing else may.
    if (!/^[0-9A-Z]{20}$/.test(lei)) throw new Error(`matches.csv: ${client} has no LEI`);
    return { client, lei, legalName, method, confidence };
  },
);
/** Short names of the ultimate parents by LEI, made by hand from GLEIF's: `legal_name` is 44 MB. */
const PARENTS: ReadonlyMap<string, string> = new Map(
  rowsOf(parentsCsv).map(([lei = "", name = ""]) => [lei, name]),
);

/** The country whose law makes an entity one of the United Kingdom's. */
export const UK = "GB";
/** The quarters up to the last one held in which a client is taken as recent. */
export const RECENT = 4;

/** An entity under UK law that names an ultimate parent: a dot. */
export interface Tied {
  readonly lei: string;
  readonly legalName: string;
  /** The names it has as a client, the one on most returns first. */
  readonly clients: readonly [Match, ...Match[]];
  readonly parent: { readonly lei: string; readonly name: string; readonly country: string };
  /** The lobbyists that named it, under any of its names. */
  readonly firms: number;
  /** The first and last quarters it was named in, as year × 4 + quarter − 1. */
  readonly first: number;
  readonly last: number;
  /** Named in one of the RECENT last quarters. */
  readonly recent: boolean;
}

/** A group with two or more entities among the clients, of any country. */
interface Group {
  readonly lei: string;
  /** The entities' names as clients, in alphabetical order. */
  readonly clients: readonly string[];
  readonly firms: number;
}

export interface Clients {
  /** UK entities whose ultimate parent is under UK law, and under another country's. */
  readonly home: readonly Tied[];
  readonly abroad: readonly Tied[];
  /** UK entities that name no ultimate parent, by LEI, and how many name one in a lapsed record alone. */
  readonly unnamed: readonly string[];
  readonly lapsed: number;
  /** All the UK entities matched, the four parts together, and the entities of any country. */
  readonly uk: number;
  readonly entities: number;
  /** The client names on the returns, and those matched. */
  readonly names: number;
  readonly matched: number;
  /** The rows of the returns, a client in a quarter, and those whose name is matched. */
  readonly rows: number;
  readonly matchedRows: number;
  /** The first and last quarters held. */
  readonly first: number;
  readonly last: number;
  readonly groups: readonly Group[];
}

/** 219 dots and the counts around them. Some 37.5 MB, 31 of them `lei` of the entities, which other charts share. */
export const loadClients = once(async (): Promise<Clients> => {
  const [named, ties] = await Promise.all([
    read<{ client: Utf8; firm: Utf8; first: Int32; last: Int32; rows: Int32 }>(
      `select client_name as client, registrant_id as firm,
  min(year(quarter_start) * 4 + quarter(quarter_start) - 1)::int as first,
  max(year(quarter_start) * 4 + quarter(quarter_start) - 1)::int as last,
  count(*)::int as rows
from ${TABLE.orcl_return_clients}
group by client_name, registrant_id`,
      "clients on the returns",
    ),
    // A lapsed record of a parent is one that nobody has confirmed for a year or more: it is counted, not drawn.
    read<{ lei: Utf8; country: Utf8; parent: Utf8; parent_country: Utf8; maintained: Bool }>(
      `with matched as (
  select unnest([${[...new Set(MATCHES.map((m) => m.lei))].map((lei) => `'${lei}'`).join(", ")}]) as lei
), ultimate as (
  select child_lei, parent_lei, registration_status = 'PUBLISHED' as maintained
  from ${TABLE.relationships}
  where relationship_type = 'IS_ULTIMATELY_CONSOLIDATED_BY' and child_lei <> parent_lei
)
select m.lei, coalesce(e.legal_jurisdiction_country, '') as country,
  coalesce(u.parent_lei, '') as parent,
  coalesce(p.legal_jurisdiction_country, '') as parent_country,
  coalesce(u.maintained, false) as maintained
from matched as m
inner join ${TABLE.entities} as e on e.lei = m.lei
left join ultimate as u on u.child_lei = m.lei
left join ${TABLE.entities} as p on p.lei = u.parent_lei`,
      "matched entities",
    ),
  ]);

  const byName = groupBy(named, (n) => n.client);
  const rowsUnder = (client: string): number =>
    (byName.get(client) ?? []).reduce((sum, n) => sum + n.rows, 0);
  const matches = MATCHES.filter((m) => byName.has(m.client));
  const byLei = groupBy(matches, (m) => m.lei);
  /** An entity's names as a client, the one on most returns first. */
  const clientsOf = (lei: string): readonly Match[] =>
    (byLei.get(lei) ?? []).toSorted(
      (a, b) =>
        rowsUnder(b.client) - rowsUnder(a.client) || a.client.localeCompare(b.client, "en-GB"),
    );
  const firmsOf = (clients: readonly Match[]): number =>
    new Set(clients.flatMap((m) => (byName.get(m.client) ?? []).map((n) => n.firm))).size;
  const last = named.reduce((max, n) => Math.max(max, n.last), 0);

  const uk = ties.filter((t) => t.country === UK && byLei.has(t.lei));
  const tied = uk
    .filter((t) => t.maintained)
    .flatMap((t): Tied[] => {
      const [main, ...others] = clientsOf(t.lei);
      if (main === undefined) return [];
      const on = [main, ...others].flatMap((m) => byName.get(m.client) ?? []);
      const until = Math.max(...on.map((n) => n.last));
      return [
        {
          lei: t.lei,
          legalName: main.legalName,
          clients: [main, ...others],
          parent: {
            lei: t.parent,
            name: PARENTS.get(t.parent) ?? t.parent,
            country: t.parent_country,
          },
          firms: firmsOf([main, ...others]),
          first: Math.min(...on.map((n) => n.first)),
          last: until,
          recent: until > last - RECENT,
        },
      ];
    });
  return {
    home: tied.filter((t) => t.parent.country === UK),
    abroad: tied.filter((t) => t.parent.country !== UK),
    unnamed: uk.filter((t) => t.parent === "").map((t) => t.lei),
    lapsed: uk.filter((t) => t.parent !== "" && !t.maintained).length,
    uk: uk.length,
    entities: byLei.size,
    names: byName.size,
    matched: matches.length,
    rows: named.reduce((sum, n) => sum + n.rows, 0),
    matchedRows: matches.reduce((sum, m) => sum + rowsUnder(m.client), 0),
    first: named.reduce((min, n) => Math.min(min, n.first), last),
    last,
    groups: [
      ...groupBy(
        ties.filter((t) => byLei.has(t.lei)),
        (t) => (t.maintained ? t.parent : t.lei),
      ),
    ]
      .filter(([, members]) => members.length > 1)
      .map(([lei, members]) => ({
        lei,
        clients: members
          .flatMap((t) => clientsOf(t.lei).slice(0, 1))
          .map((m) => m.client)
          .toSorted((a, b) => a.localeCompare(b, "en-GB")),
        firms: firmsOf(members.flatMap((t) => clientsOf(t.lei))),
      })),
  };
});

/** "2026 Q3" of 2026 × 4 + 2. */
export const formatQuarter = (q: number): string =>
  `${String(Math.floor(q / 4))} Q${String((q % 4) + 1)}`;
/** The month a quarter starts in: "Oct 2025". */
export const formatQuarterStart = (q: number): string =>
  `${["Jan", "Apr", "Jul", "Oct"][q % 4] ?? ""} ${String(Math.floor(q / 4))}`;
