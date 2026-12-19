import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../access";
import { ink, palette, plotly } from "../../palette";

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
/**
 * One colour per supersector wherever colour means the industry. The ones whose states overlap in
 * hours and pay (trade, education and health, other services; manufacturing and construction;
 * finance, professional services and information) hold hues that stay apart under colour-vision
 * deficiency. The palette's pale green nearly vanishes on white, so government, the one sector that
 * is not private industry and has no pay, takes a dark neutral instead.
 */
export const SECTOR_COLOUR: Readonly<Record<Sector, string>> = {
  "15000000": palette.categorical[5],
  "30000000": palette.categorical[2],
  "40000000": palette.categorical[0],
  "50000000": plotly.categorical[9],
  "55000000": palette.categorical[6],
  "60000000": palette.categorical[4],
  "65000000": palette.categorical[1],
  "70000000": plotly.categorical[8],
  "80000000": palette.categorical[3],
  "90000000": ink.tinted,
};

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

async function read(sql: string, what: string): Promise<AreaRow[]> {
  const rows = await query<{
    year: Int32;
    area: Utf8;
    name: Utf8;
    code: Utf8;
    jobs: Float64;
    paid: Bool;
    hours: Float64;
    hourly: Float64;
    weekly: Float64;
  }>(sql);
  if (rows.length === 0) throw new Error(`${what} has no rows`);
  return rows.map(({ year, area, name, code, jobs, paid, hours, hourly, weekly }) => ({
    year,
    area,
    name,
    code,
    jobs,
    pay: paid ? { hours, hourly, weekly } : undefined,
  }));
}

const PAY = `avg_weekly_hours is not null and avg_hourly_earnings is not null
    and avg_weekly_earnings is not null as paid,
  coalesce(avg_weekly_hours, 0) as hours, coalesce(avg_hourly_earnings, 0) as hourly,
  coalesce(avg_weekly_earnings, 0) as weekly`;

let states: Promise<AreaRow[]> | undefined;
/**
 * Every statewide unit (50 states, DC, Puerto Rico '72', the Virgin Islands '78'): total nonfarm
 * every year from 1939, the ten supersectors from 1990, and construction alone, which carries pay
 * for far more states than its supersector. state_annual is one 0.83 MB file.
 */
export const loadStates = (): Promise<AreaRow[]> =>
  (states ??= read(
    `select year::int as year, state_fips as area, state_name as name, industry_code as code,
  employment_not_seasonally_adjusted::double as jobs, ${PAY}
from lake.data.bls.sae.state_annual
where industry_level in ('total', 'supersector') or industry_code = '${CONSTRUCTION}'
order by year, area, code`,
    "lake.data.bls.sae.state_annual",
  ));

let metros: Promise<AreaRow[]> | undefined;
/**
 * Every metro (393, six of them in Puerto Rico) in the latest annual year: total nonfarm, the
 * supersectors it publishes, and total private with its pay. metro_annual is one 1.17 MB file.
 */
export const loadMetros = (): Promise<AreaRow[]> =>
  (metros ??= read(
    `select year::int as year, metro_code as area, metro_name as name, industry_code as code,
  employment_not_seasonally_adjusted::double as jobs, ${PAY}
from lake.data.bls.sae.metro_annual
where year = (select max(year) from lake.data.bls.sae.metro_annual)
  and (industry_level in ('total', 'supersector') or industry_code = '${TOTAL_PRIVATE}')
order by area, code`,
    "lake.data.bls.sae.metro_annual",
  ));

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
/** All of diffusion_index (3,440 rows, one 20 KB file), one record per month, without gaps. */
export const loadDiffusion = (): Promise<Month[]> =>
  (diffusion ??= (async () => {
    const rows = await query<{
      t: Int32;
      year: Int32;
      month: Int32;
      universe: Utf8;
      span: Int32;
      value: Float64;
      preliminary: Bool;
    }>(`select (year(date) * 12 + month(date) - min(year(date) * 12 + month(date)) over ())::int as t,
  year(date)::int as year, month(date)::int as month, universe, span_months::int as span,
  diffusion_index as value, preliminary
from lake.data.bls.sae.diffusion_index
order by date`);
    const cells = new Map<number, Map<string, number>>();
    for (const { t, universe, span, value } of rows)
      cells.set(
        t,
        (cells.get(t) ?? new Map<string, number>()).set(`${universe}/${String(span)}`, value),
      );
    return rows
      .filter((r, i) => rows[i - 1]?.t !== r.t)
      .map(({ t, year, month, preliminary }, i): Month => {
        if (t !== i)
          throw new Error(`diffusion_index skips a month before ${String(year)}-${String(month)}`);
        const of = (universe: Universe) => {
          const at = (span: Span): number => {
            const v = cells.get(t)?.get(`${universe}/${String(span)}`);
            if (v === undefined)
              throw new Error(
                `diffusion_index has no ${universe} ${String(span)}-month value in ${String(year)}-${String(month)}`,
              );
            return v;
          };
          return { 1: at(1), 3: at(3), 6: at(6), 12: at(12) };
        };
        return { t, year, month, preliminary, index: { states: of("states"), msas: of("msas") } };
      });
  })());
