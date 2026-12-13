import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { YEAR, median } from "../data";

/**
 * The base year. May 2011 is a hybrid of two classifications (819 codes, no minor or broad rows),
 * so 2012 is the first year whose detailed occupations line up with the latest ones.
 */
export const BASE_YEAR = 2012;
/** The split: the last May before the pandemic, which cuts 2012 to the latest year about in half. */
export const SPLIT_YEAR = 2019;

/** One detailed occupation present under the same code and name in both years of a period. */
export interface Occupation {
  readonly code: string;
  readonly name: string;
  /** Annual median wage, nominal USD, in the first and last year. */
  readonly pay0: number;
  readonly pay1: number;
  /** Wage-and-salary jobs in the first and last year. */
  readonly jobs0: number;
  readonly jobs1: number;
  /** pay1 / pay0 and jobs1 / jobs0: 1.9 is +90%. */
  readonly payRatio: number;
  readonly jobsRatio: number;
  /** 0 for the lowest-paid tenth of occupations in the first year, 9 for the highest. */
  readonly tenth: number;
}

/** One tenth of a period's occupations by first-year median pay. */
export interface Tenth {
  /** The lowest and highest first-year median in it. */
  readonly lo: number;
  readonly hi: number;
  /** The median occupation's pay ratio. */
  readonly payRatio: number;
  /** All of its jobs together: last-year jobs over first-year jobs. */
  readonly jobsRatio: number;
}

/** A matched occupation with no annual median in one of the two years. */
export interface Dropped {
  readonly name: string;
  readonly why: "top-coded" | "hourly only";
}

/** Which panel a pointed-at occupation was found in. */
export type Measure = "pay" | "jobs";
/** The occupation under the pointer (or the keyboard), and the panel it was found in. */
export interface Pointed {
  readonly code: string;
  readonly measure: Measure;
}

export interface Period {
  readonly from: number;
  readonly to: number;
  /** Lowest first-year pay first. */
  readonly occupations: readonly Occupation[];
  readonly tenths: readonly Tenth[];
  /** The all-occupations ratios: the median job's pay, and every job. */
  readonly all: { readonly payRatio: number; readonly jobsRatio: number };
  readonly dropped: readonly Dropped[];
}

/**
 * Three periods, base to YEAR first, then base to split and split to YEAR: the three years' files
 * of national_occupation (0.1 MB each), named as constants so that only they are read. Detailed
 * occupations and the all-occupations row, each pair joined on code and name in SQL. The
 * employment placeholder 99999 (2011-13) is no count and is left out with its rows.
 */
export async function loadPeriods(): Promise<readonly Period[]> {
  const [base, split, last] = [String(BASE_YEAR), String(SPLIT_YEAR), String(YEAR)];
  // A pair missing an annual median in either year says why in `why` (a flagged null is above the
  // top code; an unflagged one is an occupation paid by the hour, such as actors), and its pay is
  // coalesced to 0, which is never read: only 'kept' rows become occupations.
  const rows = await query<{
    from: Int32;
    to: Int32;
    code: Utf8;
    name: Utf8;
    why: Utf8;
    pay0: Float64;
    pay1: Float64;
    jobs0: Float64;
    jobs1: Float64;
  }>(`with o as (
  select year, occupation_code, occupation_name, employment, annual_median_wage,
    annual_wages_top_coded
  from lake.data.bls.oews.national_occupation
  where year in (${base}, ${split}, ${last})
    and occupation_group in ('detailed', 'total')
    and employment is not null and employment <> 99999
)
select a.year::int as "from", b.year::int as "to", b.occupation_code as code,
  b.occupation_name as name,
  case when a.annual_median_wage is not null and b.annual_median_wage is not null then 'kept'
    when a.annual_wages_top_coded or b.annual_wages_top_coded then 'top-coded'
    else 'hourly only' end as why,
  coalesce(a.annual_median_wage, 0) as pay0, coalesce(b.annual_median_wage, 0) as pay1,
  a.employment::double as jobs0, b.employment::double as jobs1
from (values (${base}, ${last}), (${base}, ${split}), (${split}, ${last})) p(y0, y1)
join o a on a.year = p.y0
join o b on b.year = p.y1
  and b.occupation_code = a.occupation_code and b.occupation_name = a.occupation_name`);

  const keys = [...new Set(rows.map((r) => `${String(r.from)}-${String(r.to)}`))];
  const periods = keys.map((key): Period => {
    const mine = rows.filter((r) => `${String(r.from)}-${String(r.to)}` === key);
    const total = mine.find((r) => r.code === "00-0000");
    if (total?.why !== "kept")
      throw new Error(`national_occupation has no all-occupations median for ${key}`);
    const dropped: Dropped[] = [];
    const paired: Omit<Occupation, "tenth">[] = [];
    for (const r of mine) {
      if (r.code === "00-0000" || r.jobs0 <= 0 || r.jobs1 <= 0) continue;
      if (r.why === "top-coded" || r.why === "hourly only") {
        dropped.push({ name: r.name, why: r.why });
        continue;
      }
      paired.push({
        code: r.code,
        name: r.name,
        pay0: r.pay0,
        pay1: r.pay1,
        jobs0: r.jobs0,
        jobs1: r.jobs1,
        payRatio: r.pay1 / r.pay0,
        jobsRatio: r.jobs1 / r.jobs0,
      });
    }
    // Tenths as SQL's ntile(10): the first (n mod 10) of them take one more occupation.
    const n = paired.length;
    const [size, big] = [Math.floor(n / 10), n % 10];
    const occupations = paired
      .toSorted((p, q) => p.pay0 - q.pay0 || p.code.localeCompare(q.code))
      .map((o, i): Occupation => ({
        ...o,
        tenth:
          i < big * (size + 1)
            ? Math.floor(i / (size + 1))
            : big + Math.floor((i - big * (size + 1)) / size),
      }));
    const tenths = Array.from({ length: 10 }, (_, t): Tenth => {
      const members = occupations.filter((o) => o.tenth === t);
      return {
        lo: members[0]?.pay0 ?? 0,
        hi: members.at(-1)?.pay0 ?? 0,
        payRatio: median(members.map((o) => o.payRatio)),
        jobsRatio:
          members.reduce((s, o) => s + o.jobs1, 0) / members.reduce((s, o) => s + o.jobs0, 0),
      };
    });
    return {
      from: total.from,
      to: total.to,
      occupations,
      tenths,
      all: { payRatio: total.pay1 / total.pay0, jobsRatio: total.jobs1 / total.jobs0 },
      dropped,
    };
  });
  // The whole span first, then the two halves in order.
  return periods.toSorted((p, q) => q.to - q.from - (p.to - p.from) || p.from - q.from);
}

/** "lowest-paid", "2nd", … "9th", "highest-paid": a tenth by base-year pay. */
export const tenthName = (tenth: number): string =>
  tenth === 0
    ? "lowest-paid"
    : tenth === 9
      ? "highest-paid"
      : `${String(tenth + 1)}${tenth === 1 ? "nd" : tenth === 2 ? "rd" : "th"}`;
