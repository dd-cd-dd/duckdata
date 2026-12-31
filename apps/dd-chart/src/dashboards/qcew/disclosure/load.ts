import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched, type Only } from "../../../access";
import { ink, palette } from "../../../palette";
import { loadNational } from "../data";

/** The share of cells published, in every mark of it, and the share of jobs in them. */
export const CELLS = ink.secondary;
export const JOBS = palette.categorical[0];

export const AREAS = ["Nation", "States", "Counties"] as const;
type Area = (typeof AREAS)[number];

interface Level {
  readonly code: string;
  readonly name: string;
  /** One cell at the level in one area. */
  readonly example: string;
}
/** QCEW's aggregation levels, each a partition of the one above it. */
export const LEVELS: readonly Level[] = [
  { code: "total", name: "All jobs", example: "every job in the area" },
  { code: "ownership_total", name: "Ownership", example: "local government" },
  { code: "domain", name: "Domain", example: "private goods-producing" },
  {
    code: "supersector",
    name: "Supersector",
    example: "private trade, transportation and utilities",
  },
  { code: "sector", name: "Sector", example: "private 31-33 Manufacturing" },
  { code: "naics3", name: "NAICS 3-digit", example: "private 311 Food manufacturing" },
  {
    code: "naics4",
    name: "NAICS 4-digit",
    example: "private 3118 Bakeries and tortilla manufacturing",
  },
  {
    code: "naics5",
    name: "NAICS 5-digit",
    example: "private 31181 Bread and bakery product manufacturing",
  },
  { code: "naics6", name: "NAICS 6-digit", example: "private 311811 Retail bakeries" },
];

/** One level's cells (area × ownership × industry) in one kind of area and year. */
export interface Cells {
  readonly area: Area;
  readonly level: Level;
  readonly year: number;
  readonly cells: number;
  readonly published: number;
  /** Jobs in the published cells. */
  readonly jobs: number;
  /** Every job in the areas: their total-level rows, which are never withheld. */
  readonly total: number;
}

async function read(area: Area, table: string, where: string, only?: Only): Promise<Cells[]> {
  const rows = await fetched<{
    year: Int32;
    code: Utf8;
    cells: Int32;
    published: Int32;
    jobs: Float64;
    total: Float64;
  }>(
    `select year::int as year, aggregation_level as code, count(*)::int as cells,
  count(avg_employment)::int as published, sum(avg_employment)::double as jobs,
  sum(sum(avg_employment) filter (aggregation_level = 'total')) over (partition by year)::double as total
from lake.data.bls.qcew.${table} where ${where} group by year, aggregation_level order by year`,
    only,
  );
  return LEVELS.flatMap((level) =>
    rows.filter((r) => r.code === level.code).map((r) => ({ ...r, area, level })),
  );
}

export interface Disclosure {
  readonly year: number;
  /** The latest year, every area and level. */
  readonly latest: readonly Cells[];
  /** The states in every year. */
  readonly states: readonly Cells[];
}

/** `in_us_total` leaves out Puerto Rico and the Virgin Islands, so each kind of area adds up to the nation. */
export async function loadDisclosure(): Promise<Disclosure> {
  const { latest: year } = await loadNational();
  const only = `year = ${String(year)}`;
  const [nation, states, counties] = await Promise.all([
    read("Nation", "national_annual", only),
    read("States", "state_annual", "in_us_total"),
    read("Counties", "county_annual", `in_us_total and ${only}`, { by: "year", values: [year] }),
  ]);
  return {
    year,
    latest: [...nation, ...states.filter((c) => c.year === year), ...counties],
    states,
  };
}
