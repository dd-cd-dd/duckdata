import type { Float64, Utf8 } from "apache-arrow";
import { query } from "../../access";
import { change, palette } from "../../palette";

/**
 * May 2025, the dashboard's cross-section: the first May in which BLS publishes the top of every
 * wage distribution. Through May 2024 a wage above a ceiling (CEILING in 2022-24) is a null
 * flagged as top-coded, which hides the best-paid occupations' medians and percentiles.
 */
export const YEAR = 2025;
/** The annual wage BLS published nothing above in May 2022 to 2024: $115 an hour for 2,080 hours. */
export const CEILING = 239_200;

/** One of Census's four summary groups of the 22 SOC major groups. */
export interface Family {
  readonly label: string;
  /** SOC major groups 11 to 53 by their first two digits. */
  readonly from: number;
  readonly to: number;
  /** The family's colour in every chart whose marks are occupations or major groups. */
  readonly color: string;
  /** Label ink on that colour. */
  readonly text: string;
}

/**
 * Census's four summary groups (natural resources, construction and maintenance merged with
 * production and transport), in the order the pay ladder stacks them. They take the palette's first
 * four colours. Yellow is too pale for the page on its own, so every family's marks are outlined in ink.
 */
export const FAMILIES: readonly [Family, Family, Family, Family] = [
  { label: "Service", from: 31, to: 39, color: palette.categorical[1], text: palette.marker_color },
  {
    label: "Sales and office",
    from: 41,
    to: 43,
    color: palette.categorical[0],
    text: palette.marker_color,
  },
  {
    label: "Construction, production and transport",
    from: 45,
    to: 53,
    color: palette.categorical[2],
    text: palette.marker_color,
  },
  {
    label: "Management and professional",
    from: 11,
    to: 29,
    color: palette.categorical[3],
    text: palette.marker_color,
  },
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
  ["99", "Government"],
]);

/** One occupation's jobs and the annual pay of its jobs in May YEAR, nominal USD. */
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
  /** Major group names by their two digits, without the trailing "Occupations". */
  readonly majors: ReadonlyMap<string, string>;
  /** The 825 detailed occupations with published annual wages. */
  readonly detailed: readonly Occupation[];
  /** The detailed occupations paid by the hour with no annual figure (actors, dancers), most jobs first. */
  readonly hourly: readonly { readonly name: string; readonly jobs: number }[];
}

/** The median of `values`. */
export function median(values: readonly number[]): number {
  const s = values.toSorted((a, b) => a - b);
  const mid = s.length / 2;
  return s.length % 2 === 1 ? (s[Math.floor(mid)] ?? 0) : ((s[mid - 1] ?? 0) + (s[mid] ?? 0)) / 2;
}

let occupations: Promise<Occupations> | undefined;

/**
 * Every occupation's May YEAR jobs and annual wage percentiles, read once for the charts that
 * share them: one ~0.1 MB file of national_occupation, two reads of it. A detailed occupation
 * either has all its annual wages or none (it is paid by the hour only).
 */
export function loadOccupations(): Promise<Occupations> {
  occupations ??= (async () => {
    const from = `from lake.data.bls.oews.national_occupation where year = ${String(YEAR)}`;
    const [rows, hourly] = await Promise.all([
      query<{
        code: Utf8;
        name: Utf8;
        level: Utf8;
        jobs: Float64;
        p10: Float64;
        p25: Float64;
        median: Float64;
        p75: Float64;
        p90: Float64;
        mean: Float64;
      }>(`select occupation_code as code, occupation_name as name, occupation_group as level,
  employment::double as jobs, annual_p10_wage as p10, annual_p25_wage as p25,
  annual_median_wage as median, annual_p75_wage as p75, annual_p90_wage as p90,
  annual_mean_wage as mean
${from} and occupation_group in ('total', 'major', 'detailed') and employment is not null
  and annual_p10_wage is not null and annual_p25_wage is not null
  and annual_median_wage is not null and annual_p75_wage is not null
  and annual_p90_wage is not null and annual_mean_wage is not null`),
      query<{
        name: Utf8;
        jobs: Float64;
      }>(`select occupation_name as name, employment::double as jobs
${from} and occupation_group = 'detailed' and annual_median_wage is null
  and employment is not null
order by employment desc`),
    ]);
    const all = rows.find((r) => r.level === "total");
    const detailed = rows.filter((r) => r.level === "detailed");
    if (all === undefined || detailed.length === 0)
      throw new Error(`national_occupation has no May ${String(YEAR)} wages`);
    const majors = new Map(
      rows
        .filter((r) => r.level === "major")
        .map((r) => [r.code.slice(0, 2), r.name.replace(/ Occupations$/, "")]),
    );
    return { all, majors, detailed, hourly };
  })();
  return occupations;
}
