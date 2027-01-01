import type { TypeMap, Utf8 } from "apache-arrow";
import { fetched, type Row } from "../../access";
import { ink, palette, type CssColor } from "../../palette";

// What every section shares: where the tables are, how to read them and what each colour means.
// docs/knowledge-base/gleif/ says where each table comes from.

const GLEIF = "lake.data.gleif.golden_copy";
const CODES = "lake.data.gleif.code_lists";

/** The tables this dashboard reads: `from ${TABLE.entities} as e`. */
export const TABLE = {
  /** Who is who: one row per LEI. */
  entities: `${GLEIF}.lei_entities`,
  /** Who owns, manages or feeds whom: one row per child, parent and type. */
  relationships: `${GLEIF}.lei_relationships`,
  /** Why an entity names no parent: one row per LEI and level. */
  exceptions: `${GLEIF}.lei_reporting_exceptions`,
  /** Since when a relationship has held, and the accounts that show it. */
  relationship_periods: `${GLEIF}.lei_relationship_periods`,
  /** Registered and headquarters addresses, and others. */
  addresses: `${GLEIF}.lei_addresses`,
  /** What happened to an entity. */
  events: `${GLEIF}.lei_events`,
  /** From an entity that has gone to the one in its place. */
  successors: `${GLEIF}.lei_successors`,
  /** Former, trading and translated names. */
  names: `${GLEIF}.lei_names`,
  /** What the codes stand for: countries and regions, legal forms, and the registers of entities. */
  jurisdictions: `${CODES}.jurisdictions`,
  legal_forms: `${CODES}.legal_forms`,
  registration_authorities: `${CODES}.registration_authorities`,
  /** The mortgage lenders of HMDA by year, each with its LEI. */
  hmda_filers: "lake.data.ffiec.hmda.filers",
  /** The clients that the UK's consultant lobbyists named, by quarter. */
  orcl_return_clients: "lake.data.orcl.rcl.return_clients",
} as const;

/**
 * Runs `sql` on the lake and gives its rows, typed by the Arrow types the caller states; `what` says
 * what was read, for the error when there is none. Only the columns `sql` names are fetched, whole,
 * and once for the page: `legal_name` of the entities is 44 MB, `lei` 31, each `*_at` and register
 * number about 20, `entity_creation_date` 7, every other under 3.
 *
 * The row types leave null out, though a SQL NULL does arrive as null: select none, by a coalesce in
 * SQL. An integer wider than 32 bits (count(*), sum, BIGINT) arrives as a bigint: cast it `::int` or
 * `::double`.
 */
export async function read<T extends TypeMap>(sql: string, what: string): Promise<Row<T>[]> {
  const rows = await fetched<T>(sql);
  if (rows.length === 0) throw new Error(`No ${what} in the lake`);
  return rows;
}

/**
 * `load` run at most once for the page, however many sections ask and however often one is shown
 * again: `export const loadThing = once(async () => ...)`. A failure is not kept, so the next call
 * reads again.
 */
export const once = <T>(load: () => Promise<T>): (() => Promise<T>) => {
  let held: Promise<T> | undefined;
  return () =>
    (held ??= load().catch((error: unknown) => {
      held = undefined;
      throw error;
    }));
};

/** The day of GLEIF's files, one for every row: "2026-12-30". */
export const loadAsOf = once(async (): Promise<string> => {
  const sql = `select max(dd_effective_date)::varchar as day from ${TABLE.entities}`;
  const [row] = await read<{ day: Utf8 }>(sql, "day of the files");
  return row?.day ?? "";
});

/** The items of each key, in the order they come: Map.groupBy, which the ES2023 target lacks. */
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

/**
 * The page's colours, each with one meaning on every chart. No chart picks its own: magnitude
 * takes `palette.sequential`, text on a fill `labelInk(fill)`, and axes, gridlines and leaders
 * `ink.axis`, `ink.hairline` and `ink.secondary`.
 */
export const COLOUR = {
  /** Blue. The subject: entities with an LEI, or a match found through one. */
  entity: palette.categorical[0],
  /** Orange. A parent, or a tie to one: what Level 2 adds. */
  parent: palette.categorical[1],
  /** Coral. A tie across a border, or a foreign parent. */
  foreign: palette.categorical[3],
  /** Green. Funds, and the ties of funds to their managers and umbrellas. */
  fund: palette.categorical[4],
  /**
   * Grey. Everything that is not the subject: lapsed, unmatched, not reported, other. Unlike `ink`,
   * it keeps its value in a white tooltip, so the swatch there matches the mark.
   */
  context: "color-mix(in srgb, var(--palette-ink) 36%, var(--figure-background))",
  /** The figure's ink: totals, medians and reference rules, never a series beside the colours. */
  reference: ink.primary,
} as const satisfies Readonly<Record<string, CssColor>>;

const regions = new Intl.DisplayNames("en-GB", { type: "region" });
/** Names of a country the browser gives at length, or not as people say them. */
const SHORT_COUNTRIES: ReadonlyMap<string, string> = new Map([
  ["US", "United States"],
  ["HK", "Hong Kong"],
  ["MO", "Macao"],
  ["CN", "China"],
  ["EU", "European Union"],
  ["XK", "Kosovo"],
  ["VG", "British Virgin Islands"],
  ["VI", "US Virgin Islands"],
  ["UM", "US Outlying Islands"],
]);
/** An ISO 3166-1 code in words: "GB" is "United Kingdom"; a few records have none. */
export const countryName = (code: string): string =>
  code === "" ? "Unknown country" : (SHORT_COUNTRIES.get(code) ?? regions.of(code) ?? code);
