import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched, query } from "../../access";
import { change, palette } from "../../palette";

let year: Promise<number> | undefined;

/**
 * The latest May published. From the catalog's file statistics, as max(year) over the table reads
 * every file; a query takes it as a literal, so that only that year's file is read.
 */
export function loadYear(): Promise<number> {
  year ??= query<{ year: Int32 }>(`select max(s.max_value::int) as year
from __ducklake_metadata_lake.ducklake_file_column_stats s
  join __ducklake_metadata_lake.ducklake_data_file f using (table_id, data_file_id)
  join __ducklake_metadata_lake.ducklake_table t using (table_id)
  join __ducklake_metadata_lake.ducklake_column c using (table_id, column_id)
where t.table_name = 'national_occupation' and c.column_name = 'year'
  and f.end_snapshot is null`).then((rows) => rows[0]?.year ?? 0);
  return year;
}

/** One of Census's four summary groups of the 22 SOC major groups. */
export interface Family {
  readonly label: string;
  /** SOC major groups 11 to 53 by their first two digits. */
  readonly from: number;
  readonly to: number;
  /** The family's colour in every chart whose marks are occupations or major groups. */
  readonly color: string;
}

/**
 * Census's four summary groups (natural resources, construction and maintenance merged with
 * production and transport), in the order the pay ladder stacks them. They take the palette's first
 * four colours.
 */
export const FAMILIES: readonly [Family, Family, Family, Family] = [
  { label: "Service", from: 31, to: 39, color: palette.categorical[1] },
  { label: "Sales and office", from: 41, to: 43, color: palette.categorical[0] },
  {
    label: "Construction, production and transport",
    from: 45,
    to: 53,
    color: palette.categorical[2],
  },
  { label: "Management and professional", from: 11, to: 29, color: palette.categorical[3] },
];

/**
 * Above and below a benchmark, in every chart that has one: national pay, private pay, the states.
 * The clear ends of the diverging scale, so they mean the same as in the states' heatmap.
 */
export const MORE = change(1);
export const LESS = change(-1);

/** The family of an occupation or major group by its SOC code; every published code is in one. */
export function familyOf(code: string): Family {
  const major = Number(code.slice(0, 2));
  return FAMILIES.find((f) => major >= f.from && major <= f.to) ?? FAMILIES[3];
}

/** Short names of the 22 SOC major groups, by their first two digits. */
export const GROUPS: ReadonlyMap<string, string> = new Map([
  ["11", "Management"],
  ["13", "Business and finance"],
  ["15", "Computer and maths"],
  ["17", "Engineering"],
  ["19", "Science"],
  ["21", "Social service"],
  ["23", "Legal"],
  ["25", "Education"],
  ["27", "Arts and media"],
  ["29", "Health practitioners"],
  ["31", "Health support"],
  ["33", "Protective service"],
  ["35", "Food preparation"],
  ["37", "Cleaning and grounds"],
  ["39", "Personal care"],
  ["41", "Sales"],
  ["43", "Office support"],
  ["45", "Farming and fishing"],
  ["47", "Construction, mining"],
  ["49", "Repair"],
  ["51", "Production"],
  ["53", "Transport and moving"],
]);

/** Short names of the 20 NAICS sectors; the published ones run to a sentence. */
export const SECTORS: ReadonlyMap<string, string> = new Map([
  ["11", "Agriculture, forestry"],
  ["21", "Mining, oil and gas"],
  ["22", "Utilities"],
  ["23", "Construction"],
  ["31-33", "Manufacturing"],
  ["42", "Wholesale trade"],
  ["44-45", "Retail trade"],
  ["48-49", "Transport, warehousing"],
  ["51", "Information"],
  ["52", "Finance and insurance"],
  ["53", "Real estate, rental"],
  ["54", "Professional services"],
  ["55", "Company head offices"],
  ["56", "Admin and support"],
  ["61", "Education"],
  ["62", "Health and social care"],
  ["71", "Arts and recreation"],
  ["72", "Hotels and food service"],
  ["81", "Other services"],
  ["99", "Public administration"],
]);

/** One occupation's jobs and the annual pay of its jobs in the latest May, nominal USD. */
export interface Occupation {
  /** SOC code: "29-1141"; "00-0000" for all occupations. */
  readonly code: string;
  readonly name: string;
  readonly jobs: number;
  readonly p10: number;
  readonly p25: number;
  readonly median: number;
  readonly p75: number;
  readonly p90: number;
  readonly mean: number;
}

export interface Occupations {
  /** Every job in the country. */
  readonly all: Occupation;
  /** The detailed occupations with published annual wages. */
  readonly detailed: readonly Occupation[];
}

/** The median of `values`. */
export function median(values: readonly number[]): number {
  const s = values.toSorted((a, b) => a - b);
  return ((s[Math.floor((s.length - 1) / 2)] ?? 0) + (s[Math.floor(s.length / 2)] ?? 0)) / 2;
}

let occupations: Promise<Occupations> | undefined;

/**
 * Every occupation's jobs and annual wage percentiles in the latest May, read once for the charts
 * that share them. Since May 2025, the first without a top code, an occupation has all its annual
 * wages or none (it is paid by the hour only).
 */
export function loadOccupations(): Promise<Occupations> {
  occupations ??= (async () => {
    const latest = await loadYear();
    const rows = await fetched<{
      code: Utf8;
      name: Utf8;
      jobs: Float64;
      p10: Float64;
      p25: Float64;
      median: Float64;
      p75: Float64;
      p90: Float64;
      mean: Float64;
    }>(
      `select occupation_code as code, occupation_name as name, employment::double as jobs,
  annual_p10_wage as p10, annual_p25_wage as p25, annual_median_wage as median,
  annual_p75_wage as p75, annual_p90_wage as p90, annual_mean_wage as mean
from lake.data.bls.oews.national_occupation
where year = ${String(latest)} and occupation_group in ('total', 'detailed')
  and employment is not null and annual_p90_wage is not null`,
      { by: "year", values: [latest] },
    );
    const all = rows.find((r) => r.code === "00-0000");
    if (all === undefined)
      throw new Error(`national_occupation has no May ${String(latest)} wages`);
    return { all, detailed: rows.filter((r) => r !== all) };
  })();
  return occupations;
}
