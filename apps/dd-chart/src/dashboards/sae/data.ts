import type { Bool, Float64, Int32, Null, Utf8 } from "apache-arrow";
import { query } from "../../access";

// The reads more than one chart shares. Each runs once per page; DuckDB caches the files they read.

export const TOTAL = "00000000";
export const TOTAL_PRIVATE = "05000000";
export const CONSTRUCTION = "20000000";

/** The ten supersectors by industry_code; their jobs sum to total nonfarm. */
export const SECTORS = {
  "15000000": "Mining, logging and construction",
  "30000000": "Manufacturing",
  "40000000": "Trade, transportation and utilities",
  "50000000": "Information",
  "55000000": "Financial activities",
  "60000000": "Professional and business services",
  "65000000": "Education and health",
  "70000000": "Leisure and hospitality",
  "80000000": "Other services",
  "90000000": "Government",
} as const;
export type Sector = keyof typeof SECTORS;
/** Names that fit a narrow panel's title, where the full one would be cut. */
export const SHORT_SECTORS: Readonly<Partial<Record<Sector, string>>> = {
  "15000000": "Mining, logging, construction",
  "40000000": "Trade, transport, utilities",
  "60000000": "Professional and business",
};
export const isSector = (code: string): code is Sector => code in SECTORS;

/** BLS's annual averages for all employees on private payrolls, where all three are published. */
export interface Pay {
  /** Average weekly hours paid (not worked). */
  readonly hours: number;
  /** Average hourly earnings, nominal USD. */
  readonly hourly: number;
  /** Average weekly earnings, nominal USD. */
  readonly weekly: number;
}

/** One area's industry in one year: annual average jobs, and pay where it is published. */
export interface AreaRow {
  readonly year: number;
  /** state_fips or metro_code. */
  readonly area: string;
  readonly name: string;
  /** TOTAL, a Sector, or for states CONSTRUCTION and for metros TOTAL_PRIVATE. */
  readonly code: string;
  readonly jobs: number;
  readonly pay: Pay | undefined;
}

type Nullable = Float64 | Null;

/** Reads the measures and then `rest`: the area's columns, and which rows. */
async function read(rest: string): Promise<AreaRow[]> {
  const rows = await query<{
    year: Int32;
    area: Utf8;
    name: Utf8;
    code: Utf8;
    jobs: Float64;
    hours: Nullable;
    hourly: Nullable;
    weekly: Nullable;
  }>(`select year::int as year, industry_code as code,
  employment_not_seasonally_adjusted::double as jobs, avg_weekly_hours as hours,
  avg_hourly_earnings as hourly, avg_weekly_earnings as weekly, ${rest}`);
  if (rows.length === 0) throw new Error(`No rows for ${rest}`);
  return rows.map(({ hours, hourly, weekly, ...row }) => ({
    ...row,
    pay:
      hours === null || hourly === null || weekly === null ? undefined : { hours, hourly, weekly },
  }));
}

let states: Promise<AreaRow[]> | undefined;
/**
 * Every statewide unit (50 states, DC, Puerto Rico '72', the Virgin Islands '78') in every year:
 * total nonfarm, the ten supersectors, and construction alone, which carries pay for far more
 * states than its supersector.
 */
export const loadStates = (): Promise<AreaRow[]> =>
  (states ??= read(`state_fips as area, state_name as name
from lake.data.bls.sae.state_annual
where industry_level in ('total', 'supersector') or industry_code = '${CONSTRUCTION}'
order by year, area, code`));

let metros: Promise<AreaRow[]> | undefined;
/**
 * Every metro, Puerto Rico's too, in the latest annual year: total nonfarm, the supersectors it
 * publishes, and total private with its pay.
 */
export const loadMetros = (): Promise<AreaRow[]> =>
  (metros ??= read(`metro_code as area, metro_name as name
from lake.data.bls.sae.metro_annual
where year = (select max(year) from lake.data.bls.sae.metro_annual)
  and (industry_level in ('total', 'supersector') or industry_code = '${TOTAL_PRIVATE}')
order by area, code`));

export type Universe = "states" | "msas";
export type Span = 1 | 3 | 6 | 12;

/** One month of the diffusion index: the share of places with more jobs, 0-100, 50 is even. */
export interface Month {
  /** Months since the first month. */
  readonly t: number;
  readonly year: number;
  /** 1-12. */
  readonly month: number;
  readonly preliminary: boolean;
  readonly index: Readonly<Record<Universe, Readonly<Record<Span, number>>>>;
}

let diffusion: Promise<Month[]> | undefined;
/** All of diffusion_index, one record per month, without gaps. */
export const loadDiffusion = (): Promise<Month[]> =>
  (diffusion ??= (async () => {
    const value = (universe: Universe, span: Span) =>
      `max(diffusion_index) filter (universe = '${universe}' and span_months = ${String(span)})`;
    const rows = await query<{
      year: Int32;
      month: Int32;
      preliminary: Bool;
      s1: Float64;
      s3: Float64;
      s6: Float64;
      s12: Float64;
      m1: Float64;
      m3: Float64;
      m6: Float64;
      m12: Float64;
    }>(`select year(date)::int as year, month(date)::int as month, bool_or(preliminary) as preliminary,
  ${value("states", 1)} as s1, ${value("states", 3)} as s3,
  ${value("states", 6)} as s6, ${value("states", 12)} as s12,
  ${value("msas", 1)} as m1, ${value("msas", 3)} as m3,
  ${value("msas", 6)} as m6, ${value("msas", 12)} as m12
from lake.data.bls.sae.diffusion_index
group by date
having count(*) = 8
order by date`);
    return rows.map(({ year, month, preliminary, ...v }, t): Month => {
      const first = rows[0] ?? { year, month };
      if ((year - first.year) * 12 + month - first.month !== t)
        throw new Error(`diffusion_index skips a month before ${String(year)}-${String(month)}`);
      const states = { 1: v.s1, 3: v.s3, 6: v.s6, 12: v.s12 };
      const msas = { 1: v.m1, 3: v.m3, 6: v.m6, 12: v.m12 };
      return { t, year, month, preliminary, index: { states, msas } };
    });
  })());
