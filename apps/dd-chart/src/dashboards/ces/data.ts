import type { Bool, Float64, Int32, Null, Utf8 } from "apache-arrow";
import { query } from "../../access";
import { palette, type CssColor } from "../../palette";

// The reads several sections share, each made once per page, and the codes and names they key on.

export const NONFARM = "00000000";
export const PRIVATE = "05000000";
export const MANUFACTURING = "30000000";
export const EDUCATION_HEALTH = "65000000";
export const GOVERNMENT = "90000000";

/** Supersector names short enough to label a mark; any other code keeps BLS's name. */
const SHORT: Readonly<Record<string, string>> = {
  "40000000": "Trade, transport, utilities",
  "60000000": "Professional and business",
  "65000000": "Education and health",
};
export const shortName = (code: string, name: string): string => SHORT[code] ?? name;

/** Private supersectors that share a colour. */
export interface SectorGroup {
  readonly name: string;
  readonly colour: CssColor;
  /** The supersectors' industry codes. */
  readonly codes: readonly string[];
}

/**
 * The ten private supersectors in seven groups, one for each categorical colour, the same wherever
 * a chart tells sectors apart by colour. Three pairs share: mining with construction (long weeks,
 * few women), information with finance (high pay), leisure with other services (short weeks, low
 * pay). Hues hard to tell apart when colour blind go to groups that sit apart in pay and hours: green
 * far from manufacturing's orange, pink far from health's blue. The exception is v1.2's hardest pair,
 * construction's pink and finance's cyan, which sit close. Government publishes no pay, so no chart
 * that colours sectors holds it.
 */
export const SECTOR_GROUPS: readonly SectorGroup[] = [
  {
    name: "Mining, logging, construction",
    colour: palette.categorical[2],
    codes: ["10000000", "20000000"],
  },
  { name: "Manufacturing", colour: palette.categorical[1], codes: [MANUFACTURING] },
  { name: "Trade, transport, utilities", colour: palette.categorical[5], codes: ["40000000"] },
  {
    name: "Information and finance",
    colour: palette.categorical[6],
    codes: ["50000000", "55000000"],
  },
  { name: "Professional and business", colour: palette.categorical[3], codes: ["60000000"] },
  { name: "Education and health", colour: palette.categorical[0], codes: [EDUCATION_HEALTH] },
  {
    name: "Leisure and other services",
    colour: palette.categorical[4],
    codes: ["70000000", "80000000"],
  },
];
export function sectorGroup(code: string): SectorGroup {
  const group = SECTOR_GROUPS.find((g) => g.codes.includes(code));
  if (group === undefined) throw new Error(`${code} is not a private supersector`);
  return group;
}

type Nullable = Float64 | Null;
/**
 * Every year of total nonfarm, total private and the 11 supersectors, and from 1990, when most
 * detailed industries begin, the 82 industries that partition nonfarm jobs: the 79 private ones that
 * sum to total private (within 0.1%), and federal, state and local government. Raw display_level 4
 * is not a partition: it also holds Health care beside its own three parts, and the two halves of
 * specialty trades beside their whole; four sectors have no level-4 children and stand in.
 */
const readAnnual = () =>
  query<{
    year: Int32;
    code: Utf8;
    name: Utf8;
    /** 0 total nonfarm, 1 total private, 2 the 11 supersectors, 3-4 the partition's industries. */
    level: Int32;
    /** The row's supersector; total nonfarm and total private, above every supersector, name themselves. */
    supersectorCode: Utf8;
    supersector: Utf8;
    partition: Bool;
    jobs: Float64;
    // Null wherever BLS publishes no number: women and production counts by industry and era, pay
    // for all employees from 2007 and private industries only, production pay from 1964.
    women: Nullable;
    production: Nullable;
    hours: Nullable;
    hourly: Nullable;
    weekly: Nullable;
    /** In 1982-84 dollars, deflated by the CPI-U. */
    realHourly: Nullable;
    productionHours: Nullable;
    productionHourly: Nullable;
    /** In 1982-84 dollars, deflated by the CPI-W. */
    productionRealHourly: Nullable;
    productionRealWeekly: Nullable;
    /** The year's real figures average eleven months: October 2025 has no CPI. */
    omitOctober: Bool;
  }>(`select year::int as year, industry_code as code,
  industry_name as name, display_level::int as level,
  coalesce(supersector_industry_code, industry_code) as supersectorCode,
  coalesce(supersector_industry_name, industry_name) as supersector,
  industry_code in ('90910000', '90920000', '90930000', '44220000', '60540000', '60550000', '65610000')
    or (display_level = 4 and industry_code like '%000' and supersector_industry_code <> '${GOVERNMENT}') as partition,
  employment::double as jobs, women_employment::double as women,
  production_employment::double as production, avg_weekly_hours as hours,
  avg_hourly_earnings as hourly, avg_weekly_earnings as weekly,
  real_avg_hourly_earnings as realHourly, production_avg_weekly_hours as productionHours,
  production_avg_hourly_earnings as productionHourly,
  production_real_avg_hourly_earnings as productionRealHourly,
  production_real_avg_weekly_earnings as productionRealWeekly,
  real_earnings_omit_october as omitOctober
from lake.data.bls.ces.annual
where display_level in (0, 2) or industry_code = '${PRIVATE}' or (year >= 1990 and "partition")
order by industry_code, year`);
let annual: ReturnType<typeof readAnnual> | undefined;
export const loadAnnual = () => (annual ??= readAnnual());
/** One industry's annual averages, not seasonally adjusted. */
export type AnnualRow = Awaited<ReturnType<typeof readAnnual>>[number];

/**
 * Total nonfarm seasonally adjusted from 1939, and total private and manufacturing both ways from
 * 1990, in date order. monthly is sorted by date, not industry, so any all-history series reads
 * the whole employment column (about 2.8 MB); reading the three together reads it once.
 * `month` counts from January of year 0, so months subtract.
 */
const readMonthly = () =>
  query<{
    code: Utf8;
    month: Int32;
    adjusted: Bool;
    jobs: Float64;
  }>(`select industry_code as code,
  (year(date) * 12 + month(date) - 1)::int as month,
  seasonally_adjusted as adjusted, employment::double as jobs
from lake.data.bls.ces.monthly
where (industry_code = '${NONFARM}' and seasonally_adjusted)
  or (industry_code in ('${PRIVATE}', '${MANUFACTURING}') and date >= DATE '1990-01-01')
order by date`);
let monthly: ReturnType<typeof readMonthly> | undefined;
export const loadMonthly = () => (monthly ??= readMonthly());
