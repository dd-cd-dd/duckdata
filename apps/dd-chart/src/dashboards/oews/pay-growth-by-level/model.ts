import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { loadYear, median } from "../data";

/** What a panel shows the change in. */
export type Measure = "pay" | "jobs";
/** Last year over first year: 1.9 is +90%. */
type Change = Readonly<Record<Measure, number>>;

/** One detailed occupation published in both years of a period. */
export interface Occupation {
  readonly code: string;
  /** Its name in the last year. */
  readonly name: string;
  /** Annual median wage, nominal USD, in the first and last year. */
  readonly pay0: number;
  readonly pay1: number;
  /** Wage-and-salary jobs in the first and last year. */
  readonly jobs0: number;
  readonly jobs1: number;
  readonly change: Change;
  /** Index into the period's tenths. */
  readonly tenth: number;
}

/** One tenth of a period's occupations by first-year median pay. */
export interface Tenth {
  readonly name: string;
  /** The lowest and highest first-year median in it. */
  readonly lo: number;
  readonly hi: number;
  /** The median occupation's change in pay, and the change in all its jobs together. */
  readonly change: Change;
}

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
  /** The median job's pay, and every job. */
  readonly all: Change;
}

/** The whole span, then its two halves. */
export type Periods = readonly [Period, Period, Period];

const TENTHS = "lowest-paid 2nd 3rd 4th 5th 6th 7th 8th 9th highest-paid".split(" ");

export async function loadPeriods(): Promise<Periods> {
  // From 2012, as May 2011 mixes two classifications; split at the last May before the pandemic.
  const [base, split, last] = [2012, 2019, await loadYear()];
  // Paired on code alone, as many titles were only reworded. 25-3099 is left out: it lost tutors,
  // most of its jobs, to a code of their own. An employment of 99999 (2011-13) is a placeholder.
  const rows = await fetched<{
    from: Int32;
    to: Int32;
    code: Utf8;
    name: Utf8;
    pay0: Float64;
    pay1: Float64;
    jobs0: Float64;
    jobs1: Float64;
    tenth: Int32;
  }>(
    `with o as (
  select year::int as year, occupation_code as code, occupation_name as name,
    annual_median_wage as pay, employment::double as jobs
  from lake.data.bls.oews.national_occupation
  where year in (${[base, split, last].join(", ")}) and occupation_group in ('detailed', 'total')
    and annual_median_wage is not null and employment <> 99999 and occupation_code <> '25-3099'
)
select a.year as "from", b.year as "to", code, b.name,
  a.pay as pay0, b.pay as pay1, a.jobs as jobs0, b.jobs as jobs1,
  (ntile(10) over (partition by a.year, b.year, code = '00-0000' order by a.pay, code) - 1)::int as tenth
from o a join o b using (code)
where a.year < b.year
order by pay0, code`,
    { by: "year", values: [base, split, last] },
  );

  const period = (from: number, to: number): Period => {
    const pairs = rows
      .filter((r) => r.from === from && r.to === to)
      .map((r) => ({ ...r, change: { pay: r.pay1 / r.pay0, jobs: r.jobs1 / r.jobs0 } }));
    const all = pairs.find((r) => r.code === "00-0000");
    if (all === undefined)
      throw new Error(`no all-occupations pay for ${String(from)} and ${String(to)}`);
    const occupations = pairs.filter((r) => r !== all);
    const tenths = TENTHS.map((name, t): Tenth => {
      const members = occupations.filter((o) => o.tenth === t);
      return {
        name,
        lo: members[0]?.pay0 ?? 0,
        hi: members.at(-1)?.pay0 ?? 0,
        change: {
          pay: median(members.map((o) => o.change.pay)),
          jobs: members.reduce((s, o) => s + o.jobs1, 0) / members.reduce((s, o) => s + o.jobs0, 0),
        },
      };
    });
    return { from, to, occupations, tenths, all: all.change };
  };
  return [period(base, last), period(base, split), period(split, last)];
}
