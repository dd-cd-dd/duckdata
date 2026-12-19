import type { Float64, Int8, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { palette } from "../../../palette";
import { DECIDED, loadLatestYear, type Decisions } from "../data";

/** A tract income level: the tract's median family income as a share of its area's median. */
export interface Level {
  readonly key: "low" | "moderate" | "middle" | "upper";
  readonly label: string;
  /** The band of tract_to_msa_income_percent it covers, for the tooltip and the table. */
  readonly band: string;
  readonly stroke: string;
}

/**
 * Lowest income first. Four steps of Plotly's Plasma, darkest for the poorest tracts; validated on
 * white as an ordered ramp (monotone lightness, every step visibly apart, the lightest at 2.8:1) and
 * as categories (adjacent ΔE 19 for normal vision, 8.1 under protanopia). Plasma turns from violet
 * to orange, so it is not one hue: every line is also named at its start.
 */
export const LEVELS: readonly Level[] = [
  {
    key: "low",
    label: "Low income",
    band: "under 50% of the area median",
    stroke: palette.sequential.continuous(4),
  },
  {
    key: "moderate",
    label: "Moderate",
    band: "50% to under 80%",
    stroke: palette.sequential.continuous(6),
  },
  {
    key: "middle",
    label: "Middle",
    band: "80% to under 120%",
    stroke: palette.sequential.continuous(8),
  },
  {
    key: "upper",
    label: "Upper income",
    band: "120% or more",
    stroke: palette.sequential.continuous(10),
  },
];
export type LevelKey = Level["key"];

/** Ten bins of the tract's minority share: bin b is b×10% to under (b+1)×10%, the last takes 100%. */
export const BINS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9] as const;
export const binLabel = (bin: number): string => `${String(bin * 10)}–${String(bin * 10 + 10)}%`;

/** One cell of the 4 × 10 grid: every decided application, and those of White applicants alone. */
export interface Cell {
  readonly level: LevelKey;
  readonly bin: number;
  readonly all: Decisions;
  readonly white: Decisions;
}

/** Whose applications a line counts. */
export type Who = "all" | "white";

/** One year of decided applications, placed by the census tract of the property. */
export interface Neighbourhoods {
  readonly year: number;
  /** Every level × bin, in LEVELS then BINS order; a cell no application fell in is zero. */
  readonly cells: readonly Cell[];
  /** Every decided application of the year, placed or not. */
  readonly decided: number;
  /** Decided applications with no census tract given. */
  readonly noTract: Decisions;
  /** Decided applications whose tract has no income figure or no minority share (or is not listed). */
  readonly noFigure: Decisions;
}

/**
 * The latest year's decided applications (originated, approved but not accepted, denied: the CFPB's
 * denominator for a denial rate) by the income level and minority-share bin of the property's
 * census tract. Reads loans (loan_id, action_taken, derived_race), subject_properties (loan_id,
 * census_tract) and census_tracts for that year: about 190 MB, the two loan_id columns most of it.
 * Counted per tract before the tracts' figures are joined on, so that join is of one row a tract,
 * not one an application. Records with no tract, or whose tract lacks either figure, come back as
 * their own rows.
 */
export async function loadNeighbourhoods(): Promise<Neighbourhoods> {
  const year = await loadLatestYear();
  const y = String(year);
  const rows = await fetched<{
    level: Utf8;
    bin: Int8;
    decided: Float64;
    denied: Float64;
    white_decided: Float64;
    white_denied: Float64;
  }>(
    `with by_tract as (
  select p.census_tract,
         count(*)::double as decided,
         count(*) filter (where l.action_taken = 'denied')::double as denied,
         count(*) filter (where l.derived_race = 'White')::double as white_decided,
         count(*) filter (where l.derived_race = 'White' and l.action_taken = 'denied')::double as white_denied
  from lake.data.ffiec.hmda.loans l
  join lake.data.ffiec.hmda.subject_properties p on p.activity_year = ${y} and p.loan_id = l.loan_id
  where l.activity_year = ${y} and ${DECIDED}
  group by all
)
select case when b.census_tract is null then 'no_tract'
            when t.tract_to_msa_income_percent is null or t.minority_population_percent is null then 'no_figure'
            when t.tract_to_msa_income_percent < 50 then 'low'
            when t.tract_to_msa_income_percent < 80 then 'moderate'
            when t.tract_to_msa_income_percent < 120 then 'middle'
            else 'upper' end as level,
       coalesce(least(floor(t.minority_population_percent / 10), 9), 0)::tinyint as bin,
       sum(b.decided) as decided, sum(b.denied) as denied,
       sum(b.white_decided) as white_decided, sum(b.white_denied) as white_denied
from by_tract b
left join lake.data.ffiec.hmda.census_tracts t on t.activity_year = ${y} and t.census_tract = b.census_tract
group by all`,
    { by: "activity_year", values: [year] },
  );
  const empty: Decisions = { decided: 0, denied: 0 };
  const add = (a: Decisions, b: Decisions): Decisions => ({
    decided: a.decided + b.decided,
    denied: a.denied + b.denied,
  });
  const grid = new Map<string, Cell>();
  let noTract = empty;
  let noFigure = empty;
  let decided = 0;
  for (const row of rows) {
    const all = { decided: row.decided, denied: row.denied };
    decided += all.decided;
    if (row.level === "no_tract") noTract = add(noTract, all);
    else if (row.level === "no_figure") noFigure = add(noFigure, all);
    else {
      const level = LEVELS.find((l) => l.key === row.level);
      if (level === undefined) throw new Error(`unexpected tract income level ${row.level}`);
      grid.set(`${level.key}/${String(row.bin)}`, {
        level: level.key,
        bin: row.bin,
        all,
        white: { decided: row.white_decided, denied: row.white_denied },
      });
    }
  }
  if (decided === 0) throw new Error(`no decided applications in ${y}`);
  const cells = LEVELS.flatMap((level) =>
    BINS.map(
      (bin): Cell =>
        grid.get(`${level.key}/${String(bin)}`) ?? {
          level: level.key,
          bin,
          all: empty,
          white: empty,
        },
    ),
  );
  return { year, cells, decided, noTract, noFigure };
}
