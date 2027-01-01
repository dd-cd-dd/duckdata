import type { Bool, Int32, Utf8 } from "apache-arrow";
import { TABLE, countryName, groupBy, loadAsOf, once, read } from "../data";
import { plural } from "../format";
import matchesCsv from "./matches.csv?raw";
import parentsCsv from "./parents.csv?raw";

// The clients that consultant lobbyists name have no identifier, only a typed name. matches.csv gives
// the entity in GLEIF that each name was matched to: matches.sql made it from the lake, with the pairs
// it leaves out read by hand, on ORCL of 2026-12-21 and GLEIF of 2026-12-30. The page joins it to
// what both hold today: who named each client and when, and the ultimate parent of each entity.

/** The rows of a CSV file as their fields, a quoted one without its quotes. */
const fieldsOf = (csv: string): string[][] =>
  csv
    .trim()
    .split(/\r?\n/)
    .slice(1)
    .map((line) =>
      [...line.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)].map(
        (m) => m[1]?.replaceAll('""', '"') ?? m[2] ?? "",
      ),
    );
/** Each client's name as it is on the returns, its entity, and how the two were matched. */
const MATCHES = fieldsOf(matchesCsv).map(
  ([client = "", lei = "", legalName = "", method = "", confidence = ""]) => ({
    client,
    lei,
    legalName,
    method,
    confidence,
  }),
);
/** Short names of the ultimate parents by LEI, made by hand from GLEIF's: `legal_name` is 44 MB. */
const PARENTS: ReadonlyMap<string, string> = new Map(
  fieldsOf(parentsCsv).map(([lei = "", name = ""]) => [lei, name]),
);

/** The country whose law makes an entity one of the United Kingdom's. */
export const UK = "GB";
/** The quarters up to the last one held in which a client is taken as recent. */
export const RECENT = 4;
/** A country with fewer dots than this goes into the last row with the others, as does none. */
const LEAST = 3;

/**
 * The dots named in words, by LEI, the first to be named first: entities whose name as a client does
 * not give the parent away. Each was checked on 2026-12-30: the match, and a maintained record of
 * the parent. The names are the clients', shortened. TSB and Royal Mail are left out on purpose,
 * as GLEIF is behind on their owners: Santander bought TSB in April 2026, and EP Group the parent of
 * Royal Mail in June 2025.
 */
const LABELS: ReadonlyMap<string, string> = new Map([
  ["2138003TS48MQKF4BZ29", "Sky"],
  ["213800U2NC79HDGLZN36", "Costa"],
  ["213800CXN8LM8K6KSO69", "Turner & Townsend"],
  ["213800LXYGUXTTAINM18", "Worldpay"],
  ["213800NQJL1VZTN9LT76", "AvantiGas"],
  ["529900L2VE933OFI2F20", "Npower"],
  ["391200AOSWDN6RZYHH77", "Bauer Radio"],
  ["213800E8KX2VV9YDY362", "Gatwick Airport"],
  ["213800GDOZ69M2MH5M92", "Belfast International Airport"],
  ["213800DEH9V24XYGFR32", "Berendsen"],
  ["529900UXC0JKHW4Q8Z02", "Chivas Brothers"],
  ["529900201VGYOC11PH23", "BOC"],
  ["213800NL959TIJV5FK66", "Certas Energy"],
  ["635400WQNGBXSMPLKR56", "CPI Mortars"],
  ["2138009XPGT1SFZP6I32", "Northern Gas Networks"],
  ["2138001E66EELTE7Y904", "ARM Holdings"],
  ["213800XAVGIENUXICI65", "Lucozade Ribena Suntory"],
  ["21380085VKJ5NICZBA52", "Scottish Power"],
  ["21380063X6HBZ4L2WX83", "Bio Products Laboratory"],
  ["213800R9N5F2WRMGTR50", "Greene King"],
  ["213800U9PYCRT9ZUJ626", "Skyscanner"],
  ["529900AS3HNWEOOCB445", "Eddie Stobart"],
  ["213800VJJHJBS7YXS735", "Interconnector"],
  ["213800ANK59AYB612F23", "Intact Insurance"],
  ["5493009S3QNCIJJ2FU37", "Tetra Pak"],
  ["213800WSGIIZCXF1P572", "Jaguar Land Rover"],
  ["213800S19K36OUQLB824", "Accord Healthcare"],
  ["213800US9383EPR22Q63", "Metroline"],
  ["213800NB8G5VRT1DXC91", "London Metal Exchange"],
  ["2138009CAEGO41Q6HB61", "Aldermore Bank"],
  ["21380057TNFLXPXBIP34", "Ithaca Energy"],
  ["549300OQHYGBN8W1QP06", "World First"],
  ["2138004K8CA82CHUFA25", "British Sugar"],
  ["213800NISCV8CQI6LW27", "Virgin Money"],
  ["JPO68XMABX4DR21BNE65", "EE"],
  ["549300OLXJ4Y010LOT34", "Coutts"],
  ["213800PCGWGORUQKMI06", "ViiV Healthcare"],
]);

/** An entity under UK law that names an ultimate parent: a dot. */
export interface Tied {
  readonly lei: string;
  readonly legalName: string;
  /** The names it has as a client, the one on most returns first. */
  readonly clients: readonly string[];
  /** The first of them, and how it was matched. */
  readonly client: string;
  readonly method: string;
  readonly confidence: string;
  readonly parent: { readonly lei: string; readonly name: string; readonly country: string };
  /** The lobbyists that named it, under any of its names. */
  readonly firms: number;
  /** The first and last quarters it was named in, as year × 4 + quarter − 1. */
  readonly first: number;
  readonly last: number;
  /** Named in one of the RECENT last quarters. */
  readonly recent: boolean;
}

/** The entities whose parents are under one country's law. */
interface CountryRow {
  /** The country's code, or "" for the small ones together. */
  readonly code: string;
  readonly name: string;
  /** Those named as clients lately first, and those of one parent side by side. */
  readonly dots: readonly Tied[];
  /** Those named in words, the first to be named first. */
  readonly labels: readonly { readonly dot: Tied; readonly client: string }[];
}

export interface Clients {
  /** The United Kingdom, then the countries abroad with most dots, then the rest as one. */
  readonly rows: readonly CountryRow[];
  /** UK entities whose ultimate parent is under UK law, and under another country's. */
  readonly home: number;
  readonly abroad: number;
  /** UK entities that name no ultimate parent, by LEI, and how many name one in a lapsed record alone. */
  readonly unnamed: readonly string[];
  readonly lapsed: number;
  /** The client names on the returns, and those matched. */
  readonly names: number;
  readonly matched: number;
  /** The first and last quarters held. */
  readonly first: number;
  readonly last: number;
  /** The day of GLEIF's files. */
  readonly asOf: string;
}

function rowOf(code: string, name: string, entities: readonly Tied[]): CountryRow {
  return {
    code,
    name,
    dots: entities.toSorted(
      (a, b) =>
        Number(b.recent) - Number(a.recent) ||
        a.parent.name.localeCompare(b.parent.name, "en-GB") ||
        a.client.localeCompare(b.client, "en-GB"),
    ),
    labels: [...LABELS].flatMap(([lei, client]) =>
      entities.filter((t) => t.lei === lei).map((dot) => ({ dot, client })),
    ),
  };
}

/** Some 37.5 MB, 31 of them `lei` of the entities, which other charts share. */
export const loadClients = once(async (): Promise<Clients> => {
  const [named, ties, asOf] = await Promise.all([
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
    read<{ lei: Utf8; parent: Utf8; country: Utf8; maintained: Bool }>(
      `select e.lei, coalesce(r.parent_lei, '') as parent,
  coalesce(p.legal_jurisdiction_country, '') as country,
  coalesce(r.registration_status = 'PUBLISHED', false) as maintained
from ${TABLE.entities} as e
left join ${TABLE.relationships} as r on r.child_lei = e.lei
  and r.relationship_type = 'IS_ULTIMATELY_CONSOLIDATED_BY' and r.parent_lei <> e.lei
left join ${TABLE.entities} as p on p.lei = r.parent_lei
where e.legal_jurisdiction_country = '${UK}'
  and e.lei in (${MATCHES.map((m) => `'${m.lei}'`).join(", ")})`,
      "matched entities",
    ),
    loadAsOf(),
  ]);

  const byName = groupBy(named, (n) => n.client);
  const matches = MATCHES.map((m) => {
    const on = byName.get(m.client) ?? [];
    return { ...m, on, rows: on.reduce((sum, n) => sum + n.rows, 0) };
  })
    .filter((m) => m.rows > 0)
    .toSorted((a, b) => b.rows - a.rows);
  const byLei = groupBy(matches, (m) => m.lei);
  const uk = ties.filter((t) => byLei.has(t.lei));
  const last = named.reduce((max, n) => Math.max(max, n.last), 0);

  const tied = uk
    .filter((t) => t.maintained)
    .flatMap((t): Tied[] => {
      const names = byLei.get(t.lei) ?? [];
      const [main] = names;
      if (main === undefined) return [];
      const on = names.flatMap((m) => m.on);
      const until = Math.max(...on.map((n) => n.last));
      return [
        {
          ...main,
          clients: names.map((m) => m.client),
          parent: { lei: t.parent, name: PARENTS.get(t.parent) ?? t.parent, country: t.country },
          firms: new Set(on.map((n) => n.firm)).size,
          first: Math.min(...on.map((n) => n.first)),
          last: until,
          recent: until > last - RECENT,
        },
      ];
    });
  const home = tied.filter((t) => t.parent.country === UK);
  const abroad = tied.filter((t) => t.parent.country !== UK);
  const countries = [...groupBy(abroad, (t) => t.parent.country)]
    .map(([code, entities]) => rowOf(code, countryName(code), entities))
    .toSorted((a, b) => b.dots.length - a.dots.length || a.name.localeCompare(b.name, "en-GB"));
  const small = countries.filter((r) => r.code === "" || r.dots.length < LEAST);
  return {
    rows: [
      rowOf(UK, countryName(UK), home),
      ...countries.filter((r) => !small.includes(r)),
      rowOf(
        "",
        plural(small.length, "other country", "other countries"),
        small.flatMap((r) => r.dots),
      ),
    ].filter((r) => r.dots.length > 0),
    home: home.length,
    abroad: abroad.length,
    unnamed: uk.filter((t) => t.parent === "").map((t) => t.lei),
    lapsed: uk.filter((t) => t.parent !== "" && !t.maintained).length,
    names: byName.size,
    matched: matches.length,
    first: named.reduce((min, n) => Math.min(min, n.first), last),
    last,
    asOf,
  };
});

/** "2026 Q3" of 2026 × 4 + 2. */
export const formatQuarter = (q: number): string =>
  `${String(Math.floor(q / 4))} Q${String((q % 4) + 1)}`;
