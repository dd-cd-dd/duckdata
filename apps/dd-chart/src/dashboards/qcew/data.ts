import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../access";

// The reads several sections share, each made once per page, and the names they key on. Every
// table is one parquet file per period in raw order, so a read costs the files of the periods it
// touches whatever rows it keeps; duckdb-wasm keeps what it fetched, so a later read of the same
// files and columns is free.

/** The first year of the 2022 NAICS vintage: four-digit codes before it mean other things. */
export const NAICS_2022 = 2022;

/** Short names for the 19 private NAICS sectors; BLS's own name is the row's `name`. */
export const SECTORS: Readonly<Record<string, string>> = {
  "11": "Agriculture",
  "21": "Mining, oil and gas",
  "22": "Utilities",
  "23": "Construction",
  "31-33": "Manufacturing",
  "42": "Wholesale trade",
  "44-45": "Retail trade",
  "48-49": "Transportation",
  "51": "Information",
  "52": "Finance and insurance",
  "53": "Real estate",
  "54": "Professional services",
  "55": "Head offices",
  "56": "Admin and support",
  "61": "Education",
  "62": "Health care",
  "71": "Arts and recreation",
  "72": "Hotels and restaurants",
  "81": "Other services",
};

export type Region = "Northeast" | "Midwest" | "South" | "West";
export interface State {
  readonly fips: string;
  readonly abbr: string;
  readonly name: string;
  readonly region: Region;
}

/** The 50 states and DC by FIPS code: the areas of `in_us_total`, with their Census region. */
export const STATES: ReadonlyMap<string, State> = new Map(
  (
    [
      ["01", "AL", "Alabama", "South"],
      ["02", "AK", "Alaska", "West"],
      ["04", "AZ", "Arizona", "West"],
      ["05", "AR", "Arkansas", "South"],
      ["06", "CA", "California", "West"],
      ["08", "CO", "Colorado", "West"],
      ["09", "CT", "Connecticut", "Northeast"],
      ["10", "DE", "Delaware", "South"],
      ["11", "DC", "District of Columbia", "South"],
      ["12", "FL", "Florida", "South"],
      ["13", "GA", "Georgia", "South"],
      ["15", "HI", "Hawaii", "West"],
      ["16", "ID", "Idaho", "West"],
      ["17", "IL", "Illinois", "Midwest"],
      ["18", "IN", "Indiana", "Midwest"],
      ["19", "IA", "Iowa", "Midwest"],
      ["20", "KS", "Kansas", "Midwest"],
      ["21", "KY", "Kentucky", "South"],
      ["22", "LA", "Louisiana", "South"],
      ["23", "ME", "Maine", "Northeast"],
      ["24", "MD", "Maryland", "South"],
      ["25", "MA", "Massachusetts", "Northeast"],
      ["26", "MI", "Michigan", "Midwest"],
      ["27", "MN", "Minnesota", "Midwest"],
      ["28", "MS", "Mississippi", "South"],
      ["29", "MO", "Missouri", "Midwest"],
      ["30", "MT", "Montana", "West"],
      ["31", "NE", "Nebraska", "Midwest"],
      ["32", "NV", "Nevada", "West"],
      ["33", "NH", "New Hampshire", "Northeast"],
      ["34", "NJ", "New Jersey", "Northeast"],
      ["35", "NM", "New Mexico", "West"],
      ["36", "NY", "New York", "Northeast"],
      ["37", "NC", "North Carolina", "South"],
      ["38", "ND", "North Dakota", "Midwest"],
      ["39", "OH", "Ohio", "Midwest"],
      ["40", "OK", "Oklahoma", "South"],
      ["41", "OR", "Oregon", "West"],
      ["42", "PA", "Pennsylvania", "Northeast"],
      ["44", "RI", "Rhode Island", "Northeast"],
      ["45", "SC", "South Carolina", "South"],
      ["46", "SD", "South Dakota", "Midwest"],
      ["47", "TN", "Tennessee", "South"],
      ["48", "TX", "Texas", "South"],
      ["49", "UT", "Utah", "West"],
      ["50", "VT", "Vermont", "Northeast"],
      ["51", "VA", "Virginia", "South"],
      ["53", "WA", "Washington", "West"],
      ["54", "WV", "West Virginia", "South"],
      ["55", "WI", "Wisconsin", "Midwest"],
      ["56", "WY", "Wyoming", "West"],
    ] as const
  ).map(([fips, abbr, name, region]) => [fips, { fips, abbr, name, region }]),
);

/** The `q` quantile of `values`, interpolated: 0.5 is the median. NaN when there are none. */
export function quantile(values: readonly number[], q: number): number {
  const sorted = values.toSorted((a, b) => a - b);
  const at = (sorted.length - 1) * q;
  const [lo, hi] = [sorted[Math.floor(at)], sorted[Math.ceil(at)]];
  return lo === undefined || hi === undefined ? Number.NaN : lo + (hi - lo) * (at - Math.floor(at));
}

/** The state a five-digit county or two-digit state code is in. */
export function stateOf(code: string): State {
  const state = STATES.get(code.slice(0, 2));
  if (state === undefined) throw new Error(`${code} is not in the 50 states or DC`);
  return state;
}

const OWNERSHIPS = ["all", "federal", "state", "local", "private"] as const;
export type Ownership = (typeof OWNERSHIPS)[number];
const LEVELS = ["total", "ownership_total", "sector", "naics4"] as const;
export type Level = (typeof LEVELS)[number];

function known<T extends string>(values: readonly T[], value: string, what: string): T {
  const found = values.find((v) => v === value);
  if (found === undefined) throw new Error(`unexpected ${what} ${value}`);
  return found;
}

/** One national quarter of a row: every employer, one ownership's total, or a private industry. */
export interface QuarterRow {
  readonly ownership: Ownership;
  readonly level: Level;
  readonly code: string;
  readonly name: string;
  /** Quarters since Q1 of year 0 (year × 4 + quarter − 1), so quarters subtract to a span. */
  readonly quarter: number;
  readonly preliminary: boolean;
  /** Filled jobs in the pay period including the 12th of each of the quarter's three months. */
  readonly jobs: readonly [number, number, number];
  /** Nominal dollars paid in the quarter. */
  readonly wages: number;
}

let quarterly: Promise<QuarterRow[]> | undefined;

/**
 * national_quarterly: the total and the four ownership totals, the private sectors (Unclassified
 * left out) every quarter, and the private four-digit industries from NAICS_2022: about 9,000
 * rows. Every one of the 146 quarterly files is read whole, about 25 MB.
 */
export function loadQuarterly(): Promise<QuarterRow[]> {
  quarterly ??= query<{
    ownership: Utf8;
    level: Utf8;
    code: Utf8;
    name: Utf8;
    quarter: Int32;
    preliminary: Bool;
    m1: Float64;
    m2: Float64;
    m3: Float64;
    wages: Float64;
  }>(`select ownership, aggregation_level as level, industry_code as code, industry_name as name,
  (year * 4 + quarter - 1)::int as quarter, preliminary, employment_month1::double as m1,
  employment_month2::double as m2, employment_month3::double as m3, total_wages::double as wages
from lake.data.bls.qcew.national_quarterly
where (aggregation_level in ('total', 'ownership_total')
  or (ownership = 'private' and aggregation_level = 'sector' and industry_code <> '99')
  or (ownership = 'private' and aggregation_level = 'naics4' and year >= ${String(NAICS_2022)}))
  and employment_month1 is not null and employment_month2 is not null
  and employment_month3 is not null and total_wages is not null
order by level, ownership, code, quarter`).then((rows) => {
    if (rows.length === 0) throw new Error("national_quarterly returned no rows");
    return rows.map((r) => ({
      ownership: known(OWNERSHIPS, r.ownership, "ownership"),
      level: known(LEVELS, r.level, "aggregation level"),
      code: r.code,
      name: r.name,
      quarter: r.quarter,
      preliminary: r.preliminary,
      jobs: [r.m1, r.m2, r.m3],
      wages: r.wages,
    }));
  });
  return quarterly;
}

/** One national year of a row: every employer, or private: their total, a sector or an industry. */
export interface YearRow {
  readonly year: number;
  readonly preliminary: boolean;
  readonly level: Level;
  readonly code: string;
  readonly name: string;
  readonly establishments: number;
  /** Annual average of the monthly job counts. */
  readonly jobs: number;
  /** Total wages over average jobs: pay per job, full- and part-time alike. */
  readonly pay: number;
  readonly wages: number;
  /** Wages under the states' unemployment-insurance wage bases, and the tax paid on them; 0 before 2001. */
  readonly taxable: number;
  readonly contributions: number;
}

export interface National {
  readonly latest: number;
  readonly rows: readonly YearRow[];
}

let national: Promise<National> | undefined;

/**
 * national_annual: the total and the private total and sectors (Unclassified left out) every year,
 * and the private four-digit industries in the latest year: about 1,060 rows from all 36 yearly
 * files, about 10 MB. Nothing in these rows is withheld.
 */
export function loadNational(): Promise<National> {
  national ??= query<{
    year: Int32;
    preliminary: Bool;
    level: Utf8;
    code: Utf8;
    name: Utf8;
    establishments: Float64;
    jobs: Float64;
    pay: Float64;
    wages: Float64;
    taxable: Float64;
    contributions: Float64;
  }>(`select year::int as year, preliminary, aggregation_level as level, industry_code as code,
  industry_name as name, avg_establishments::double as establishments,
  avg_employment::double as jobs, avg_annual_pay::double as pay, total_wages::double as wages,
  ui_taxable_wages::double as taxable, ui_contributions::double as contributions
from lake.data.bls.qcew.national_annual
where (aggregation_level = 'total' or (ownership = 'private' and (aggregation_level = 'ownership_total'
  or (aggregation_level = 'sector' and industry_code <> '99')
  or (aggregation_level = 'naics4' and year = (select max(year) from lake.data.bls.qcew.national_annual)))))
  and avg_employment is not null and avg_annual_pay is not null and avg_establishments is not null
order by year, level, code`).then((rows) => {
    const latest = rows.at(-1)?.year;
    if (latest === undefined) throw new Error("national_annual returned no rows");
    return {
      latest,
      rows: rows.map((r) => ({ ...r, level: known(LEVELS, r.level, "aggregation level") })),
    };
  });
  return national;
}

/** A county's total over every employer in one year; `published` is null where it is withheld. */
interface CountyRow {
  readonly code: string;
  /** "San Mateo County, California". */
  readonly name: string;
  readonly published: { readonly jobs: number; readonly pay: number } | null;
}

const counties = new Map<number, Promise<CountyRow[]>>();

/**
 * county_annual's county totals in one year, the 50 states and DC without each state's unknown-
 * county row: about 3,140 rows from that year's 2-3 files, 4-8 MB, nearly all of it the two
 * measure columns.
 */
export function loadCounties(year: number): Promise<CountyRow[]> {
  let loaded = counties.get(year);
  if (loaded === undefined) {
    loaded = query<{ code: Utf8; name: Utf8; withheld: Bool; jobs: Float64; pay: Float64 }>(
      `select area_code as code, area_name as name, avg_employment is null as withheld,
  coalesce(avg_employment, 0)::double as jobs, coalesce(avg_annual_pay, 0)::double as pay
from lake.data.bls.qcew.county_annual
where year = ${String(year)} and aggregation_level = 'total' and in_us_total
  and area_code not like '__999'`,
    ).then((rows) => {
      if (rows.length === 0)
        throw new Error(`county_annual has no county totals for ${String(year)}`);
      return rows.map((r) => ({
        code: r.code,
        name: r.name,
        published: r.withheld ? null : { jobs: r.jobs, pay: r.pay },
      }));
    });
    loaded.catch(() => counties.delete(year));
    counties.set(year, loaded);
  }
  return loaded;
}
