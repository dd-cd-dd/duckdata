import type { Float64, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { YEAR, median } from "../data";
/** Fewer jobs than this on either side makes a ratio of two noisy medians. */
export const MIN_JOBS = 1_000;

/**
 * The ratios the chart's frame shows, −55% to +125%; the dozen occupations beyond (none with more
 * than a few thousand public jobs) sit on its edge, so the slope through the middle has room.
 */
export const FRAME = [0.45, 2.25] as const;

/** The public side of the comparison: government is the sum of the other three, never added to them. */
export type Side = "government" | "federal" | "state" | "local";
export const SIDES: readonly { readonly value: Side; readonly label: string }[] = [
  { value: "government", label: "All government" },
  { value: "federal", label: "Federal" },
  { value: "state", label: "State" },
  { value: "local", label: "Local" },
];

/**
 * Occupations named on the chart when present on the side and clear of other labels, in priority
 * order: big public employers and the far ends of the gap, the same set on every side so a label
 * can be followed from one to the next.
 */
export const NAMED: ReadonlyMap<string, string> = new Map([
  ["33-2011", "Firefighters"],
  ["25-2011", "Preschool teachers"],
  ["33-3051", "Police officers"],
  ["25-2021", "Elementary teachers"],
  ["53-2021", "Air traffic controllers"],
  ["33-9093", "Airport screeners"],
  ["33-3012", "Correctional officers"],
  ["29-1141", "Registered nurses"],
  ["15-1252", "Software developers"],
  ["23-1011", "Lawyers"],
  ["11-1011", "Chief executives"],
  ["29-1216", "General internists"],
  ["29-1224", "Radiologists"],
]);

export interface Occupation {
  readonly code: string;
  readonly name: string;
  readonly publicJobs: number;
  readonly privateJobs: number;
  /** Annual median wages, nominal USD. */
  readonly publicMedian: number;
  readonly privateMedian: number;
  /** publicMedian / privateMedian: 1.25 is government paying 25% more. */
  readonly ratio: number;
}

/** The median occupation's ratio among those paid within a window of `pay` in the private sector. */
export interface TrendPoint {
  readonly pay: number;
  readonly ratio: number;
}

export interface Sector {
  readonly side: Side;
  /** Paired detailed occupations with MIN_JOBS or more on both sides, by private median. */
  readonly occupations: readonly Occupation[];
  /** Paired occupations left out for having fewer than MIN_JOBS on a side. */
  readonly dropped: number;
  readonly trend: readonly TrendPoint[];
  /** The private pay above which the trend stays below 1; undefined when it never gets there. */
  readonly crossover: number | undefined;
  /** The whole sector's all-occupations median pay, public and private. */
  readonly total: { readonly median: number; readonly privateMedian: number };
}

/**
 * The trend is a running median of ln(ratio) over occupations whose private median is within
 * ±WINDOW in ln (about ±22%), evaluated at STEPS points; a point with fewer than MIN_IN_WINDOW
 * occupations is not drawn, so the sparse ends do not swing on a handful of dots.
 */
const WINDOW = 0.2;
const STEPS = 80;
const MIN_IN_WINDOW = 12;

/**
 * Every detailed occupation's 2025 median annual pay in each public sector, paired with its private
 * median, from the all-industries rows. One read of one ~1 MB file, five columns; occupations with
 * no annual median on either side (hourly-only ones such as actors) are not paired.
 */
export async function loadSectors(): Promise<Readonly<Record<Side, Sector>>> {
  const rows = await query<{
    side: Utf8;
    code: Utf8;
    name: Utf8;
    publicJobs: Float64;
    publicMedian: Float64;
    privateJobs: Float64;
    privateMedian: Float64;
  }>(`with o as (
  select ownership, occupation_code, occupation_name, employment, annual_median_wage
  from lake.data.bls.oews.national_ownership
  where year = ${String(YEAR)} and naics_code = '000000' and occupation_group in ('total', 'detailed')
    and employment is not null and annual_median_wage is not null
)
select pub.ownership as side, occupation_code as code, pub.occupation_name as name,
  pub.employment::double as "publicJobs", pub.annual_median_wage as "publicMedian",
  pri.employment::double as "privateJobs", pri.annual_median_wage as "privateMedian"
from o as pub join o as pri using (occupation_code)
where pri.ownership = 'private' and pub.ownership <> 'private'`);

  const sector = (side: Side): Sector => {
    const mine = rows.filter((r) => r.side === side);
    const total = mine.find((r) => r.code === "00-0000");
    if (total === undefined) throw new Error(`No all-occupations row for ${side} government`);
    const paired = mine.filter((r) => r.code !== "00-0000");
    const occupations = paired
      .filter((r) => r.publicJobs >= MIN_JOBS && r.privateJobs >= MIN_JOBS)
      .map((r): Occupation => ({
        code: r.code,
        name: r.name,
        publicJobs: r.publicJobs,
        privateJobs: r.privateJobs,
        publicMedian: r.publicMedian,
        privateMedian: r.privateMedian,
        ratio: r.publicMedian / r.privateMedian,
      }))
      .toSorted((a, b) => a.privateMedian - b.privateMedian);

    const logs = occupations.map((o) => ({ x: Math.log(o.privateMedian), y: Math.log(o.ratio) }));
    const [lo, hi] = [logs[0]?.x ?? 0, logs.at(-1)?.x ?? 0];
    const trend: TrendPoint[] = [];
    for (let i = 0; i <= STEPS; i++) {
      const x = lo + ((hi - lo) * i) / STEPS;
      const near = logs.filter((p) => Math.abs(p.x - x) <= WINDOW).map((p) => p.y);
      if (near.length >= MIN_IN_WINDOW)
        trend.push({ pay: Math.exp(x), ratio: Math.exp(median(near)) });
    }
    // The last place the trend falls through 1, interpolated in log pay; none if it ends above 1.
    let crossover: number | undefined;
    const end = trend.at(-1);
    if (end !== undefined && end.ratio < 1)
      for (let i = trend.length - 1; i > 0; i--) {
        const [a, b] = [trend[i - 1], trend[i]];
        if (a === undefined || b === undefined || a.ratio < 1) continue;
        const t = Math.log(a.ratio) / (Math.log(a.ratio) - Math.log(b.ratio));
        crossover = Math.exp(Math.log(a.pay) + t * (Math.log(b.pay) - Math.log(a.pay)));
        break;
      }

    return {
      side,
      occupations,
      dropped: paired.length - occupations.length,
      trend,
      crossover,
      total: { median: total.publicMedian, privateMedian: total.privateMedian },
    };
  };
  return {
    government: sector("government"),
    federal: sector("federal"),
    state: sector("state"),
    local: sector("local"),
  };
}
