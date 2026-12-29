import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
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
export const sectorColour = (code: string): CssColor => sectorGroup(code).colour;

/**
 * The 82 industries that partition nonfarm jobs: the 79 detailed private industries that sum to
 * total private (within 0.1%), and federal, state and local government. Raw display_level 4 is
 * not a partition: it also holds Health care beside its own three parts, and the two halves of
 * specialty trades beside their whole; four sectors have no level-4 children and stand in.
 */
const PARTITION = `industry_code in ('90910000', '90920000', '90930000', '44220000', '60540000', '60550000', '65610000')
  or (display_level = 4 and industry_code like '%000' and supersector_industry_code <> '${GOVERNMENT}')`;
/** The partition is read from the year most detailed industries begin. */
const PARTITION_FROM = 1990;

/** One industry's annual averages, all employees, not seasonally adjusted. */
export interface AnnualRow {
  readonly year: number;
  readonly code: string;
  readonly name: string;
  /** 0 total nonfarm, 1 total private, 2 the 11 supersectors, 3-4 the partition's industries. */
  readonly level: number;
  /** The row's supersector; total nonfarm and total private, above every supersector, name themselves. */
  readonly supersectorCode: string;
  readonly supersector: string;
  readonly partition: boolean;
  readonly jobs: number;
  // Null wherever BLS publishes no number: women and production counts by industry and era, pay
  // for all employees from 2007 and private industries only, production pay from 1964.
  readonly women: number | null;
  readonly production: number | null;
  readonly hours: number | null;
  readonly hourly: number | null;
  readonly weekly: number | null;
  /** In 1982-84 dollars, deflated by the CPI-U. */
  readonly realHourly: number | null;
  readonly productionHours: number | null;
  readonly productionHourly: number | null;
  /** In 1982-84 dollars, deflated by the CPI-W. */
  readonly productionRealHourly: number | null;
  readonly productionRealWeekly: number | null;
  /** The year's real figures average eleven months: October 2025 was never collected. */
  readonly omitOctober: boolean;
}

const NULLABLE = {
  women: "women_employment",
  production: "production_employment",
  hours: "avg_weekly_hours",
  hourly: "avg_hourly_earnings",
  weekly: "avg_weekly_earnings",
  realHourly: "real_avg_hourly_earnings",
  productionHours: "production_avg_weekly_hours",
  productionHourly: "production_avg_hourly_earnings",
  productionRealHourly: "production_real_avg_hourly_earnings",
  productionRealWeekly: "production_real_avg_weekly_earnings",
} as const;
type Nullable = keyof typeof NULLABLE;

let annual: Promise<AnnualRow[]> | undefined;

/**
 * Every year of total nonfarm, total private and the 11 supersectors, and the partition's
 * industries from PARTITION_FROM: about 4,100 rows of annual, one 1.3 MB file. Arrow rows come
 * typed without nulls, so a nullable measure travels as NaN and turns back into null here.
 */
export function loadAnnual(): Promise<AnnualRow[]> {
  annual ??= query<
    {
      year: Int32;
      code: Utf8;
      name: Utf8;
      level: Int32;
      supersector_code: Utf8;
      supersector: Utf8;
      partition: Bool;
      jobs: Float64;
      omit_october: Bool;
    } & Record<Nullable, Float64>
  >(`select year::int as year, industry_code as code, industry_name as name,
  display_level::int as level,
  coalesce(supersector_industry_code, industry_code) as supersector_code,
  coalesce(supersector_industry_name, industry_name) as supersector,
  (${PARTITION}) as partition, employment::double as jobs,
  ${Object.entries(NULLABLE)
    .map(([as, column]) => `coalesce(${column}::double, 'nan') as ${as}`)
    .join(", ")},
  real_earnings_omit_october as omit_october
from lake.data.bls.ces.annual
where display_level in (0, 2) or industry_code = '${PRIVATE}'
  or (year >= ${String(PARTITION_FROM)} and (${PARTITION}))
order by industry_code, year`).then((rows) => {
    if (rows.length === 0) throw new Error("lake.data.bls.ces.annual returned no rows");
    const known = (v: number): number | null => (Number.isNaN(v) ? null : v);
    return rows.map((r) => ({
      year: r.year,
      code: r.code,
      name: r.name,
      level: r.level,
      supersectorCode: r.supersector_code,
      supersector: r.supersector,
      partition: r.partition,
      jobs: r.jobs,
      women: known(r.women),
      production: known(r.production),
      hours: known(r.hours),
      hourly: known(r.hourly),
      weekly: known(r.weekly),
      realHourly: known(r.realHourly),
      productionHours: known(r.productionHours),
      productionHourly: known(r.productionHourly),
      productionRealHourly: known(r.productionRealHourly),
      productionRealWeekly: known(r.productionRealWeekly),
      omitOctober: r.omit_october,
    }));
  });
  return annual;
}

/** One month of one series' jobs; `month` counts from January of year 0, so months subtract. */
interface MonthlyRow {
  readonly code: string;
  readonly month: number;
  readonly adjusted: boolean;
  readonly jobs: number;
}

let monthly: Promise<MonthlyRow[]> | undefined;

/**
 * Total nonfarm seasonally adjusted from 1939, and total private and manufacturing both ways from
 * 1990, in date order. monthly is sorted by date, not industry, so any all-history series reads
 * the whole employment column (about 2.8 MB); reading the three together reads it once.
 */
export function loadMonthly(): Promise<MonthlyRow[]> {
  monthly ??= query<{ code: Utf8; month: Int32; adjusted: Bool; jobs: Float64 }>(
    `select industry_code as code, (year(date) * 12 + month(date) - 1)::int as month,
  seasonally_adjusted as adjusted, employment::double as jobs
from lake.data.bls.ces.monthly
where (industry_code = '${NONFARM}' and seasonally_adjusted)
  or (industry_code in ('${PRIVATE}', '${MANUFACTURING}') and date >= DATE '1990-01-01')
order by date`,
  ).then((rows) => {
    if (rows.length === 0) throw new Error("lake.data.bls.ces.monthly returned no rows");
    return rows;
  });
  return monthly;
}

/** Pearson's r of [x, y, weight] triples; 0 when either side has no spread. */
export function pearson(points: readonly (readonly [number, number, number])[]): number {
  const w = points.reduce((s, [, , wi]) => s + wi, 0);
  const mx = points.reduce((s, [x, , wi]) => s + wi * x, 0) / w;
  const my = points.reduce((s, [, y, wi]) => s + wi * y, 0) / w;
  let [sxy, sxx, syy] = [0, 0, 0];
  for (const [x, y, wi] of points) {
    sxy += wi * (x - mx) * (y - my);
    sxx += wi * (x - mx) ** 2;
    syy += wi * (y - my) ** 2;
  }
  return sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : 0;
}
