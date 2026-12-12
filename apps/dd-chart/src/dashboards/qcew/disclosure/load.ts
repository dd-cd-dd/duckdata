import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { loadNational } from "../data";

/** The three geographies with industry detail, coarsest first. */
export type Geography = "national" | "state" | "county";
export const GEOGRAPHIES: readonly Geography[] = ["national", "state", "county"];
export const GEOGRAPHY_NAMES: Readonly<Record<Geography, string>> = {
  national: "The nation",
  state: "States",
  county: "Counties",
};

/** QCEW's aggregation levels, each a partition of the one above it: total to six-digit NAICS. */
export type Level =
  | "total"
  | "ownership_total"
  | "domain"
  | "supersector"
  | "sector"
  | "naics3"
  | "naics4"
  | "naics5"
  | "naics6";
export const LEVELS: readonly Level[] = [
  "total",
  "ownership_total",
  "domain",
  "supersector",
  "sector",
  "naics3",
  "naics4",
  "naics5",
  "naics6",
];
/** A short name, and an example of one cell at the level in one area. */
export const LEVEL_NAMES: Readonly<
  Record<Level, { readonly name: string; readonly example: string }>
> = {
  total: { name: "All jobs", example: "every job in the area" },
  ownership_total: { name: "Ownership", example: "local government" },
  domain: { name: "Domain", example: "private goods-producing" },
  supersector: { name: "Supersector", example: "private trade, transportation and utilities" },
  sector: { name: "Sector", example: "private 31-33 Manufacturing" },
  naics3: { name: "NAICS 3-digit", example: "private 311 Food manufacturing" },
  naics4: { name: "NAICS 4-digit", example: "private 3118 Bakeries and tortilla manufacturing" },
  naics5: {
    name: "NAICS 5-digit",
    example: "private 31181 Bread and bakery product manufacturing",
  },
  naics6: { name: "NAICS 6-digit", example: "private 311811 Retail bakeries" },
};

/** One level's cells in one area type and year. */
export interface Cells {
  /** Rows: every area × ownership × industry the level holds, published or withheld. */
  readonly cells: number;
  /** Rows whose employment is published. */
  readonly published: number;
  /** Jobs in the published rows: the sum of their average employment. */
  readonly jobs: number;
  /** Every job in the area type that year: its total-level rows, all of which are published. */
  readonly total: number;
}
export type Levels = Readonly<Record<Level, Cells>>;

export interface Latest {
  readonly year: number;
  readonly geographies: Readonly<Record<Geography, Levels>>;
}

export interface History {
  /** Every year from the first, in order. */
  readonly years: readonly { readonly year: number; readonly levels: Levels }[];
}

interface CountRow {
  readonly level: string;
  readonly cells: number;
  readonly published: number;
  readonly jobs: number;
}

/** A year's rows, one per level, as Levels; throws if a level is missing or a total withheld. */
function toLevels(rows: readonly CountRow[], what: string): Levels {
  const total = rows.find((r) => r.level === "total");
  if (total === undefined || total.published !== total.cells)
    throw new Error(`${what}: the total-level rows are missing or withheld`);
  const pick = (level: Level): Cells => {
    const row = rows.find((r) => r.level === level);
    if (row === undefined) throw new Error(`${what}: no ${level} rows`);
    return { cells: row.cells, published: row.published, jobs: row.jobs, total: total.jobs };
  };
  return {
    total: pick("total"),
    ownership_total: pick("ownership_total"),
    domain: pick("domain"),
    supersector: pick("supersector"),
    sector: pick("sector"),
    naics3: pick("naics3"),
    naics4: pick("naics4"),
    naics5: pick("naics5"),
    naics6: pick("naics6"),
  };
}

const COUNTS = `aggregation_level as level, count(*)::int as cells, count(avg_employment)::int as published,
  coalesce(sum(avg_employment), 0)::double as jobs`;

/**
 * The latest annual year's cells by level for the nation, the 50 states and DC, and their counties
 * (Puerto Rico and the Virgin Islands left out, so each area type adds up to the nation). The
 * national and county files hold columns other sections have read already; the state file's
 * employment column is the new cost.
 */
export async function loadLatest(): Promise<Latest> {
  const latest = (await loadNational()).latest;
  const year = String(latest);
  const rows = await query<{
    geography: Utf8;
    level: Utf8;
    cells: Int32;
    published: Int32;
    jobs: Float64;
  }>(
    `select 'national' as geography, ${COUNTS} from lake.data.bls.qcew.national_annual where year = ${year} group by all
union all
select 'state', ${COUNTS} from lake.data.bls.qcew.state_annual where year = ${year} and in_us_total group by all
union all
select 'county', ${COUNTS} from lake.data.bls.qcew.county_annual where year = ${year} and in_us_total group by all`,
  );
  const of = (geography: Geography) =>
    toLevels(
      rows.filter((r) => r.geography === geography),
      `${geography}_annual ${year}`,
    );
  return {
    year: latest,
    geographies: { national: of("national"), state: of("state"), county: of("county") },
  };
}

/**
 * Every year's cells by level for the 50 states and DC: 36 files read for one measure column
 * (about 26 MB, 10 s cold), since no file is sorted by level.
 */
export async function loadHistory(): Promise<History> {
  const rows = await query<{
    year: Int32;
    level: Utf8;
    cells: Int32;
    published: Int32;
    jobs: Float64;
  }>(
    `select year::int as year, ${COUNTS} from lake.data.bls.qcew.state_annual
where in_us_total group by all order by year`,
  );
  const years = [...new Set(rows.map((r) => r.year))];
  return {
    years: years.map((year) => ({
      year,
      levels: toLevels(
        rows.filter((r) => r.year === year),
        `state_annual ${String(year)}`,
      ),
    })),
  };
}
