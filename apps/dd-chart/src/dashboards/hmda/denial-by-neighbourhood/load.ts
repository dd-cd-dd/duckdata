import type { Float64, Int32 } from "apache-arrow";
import { fetched } from "../../../access";
import { palette } from "../../../palette";
import { DECIDED, loadLatestYear, type Decisions } from "../data";

/**
 * The tract income levels, lowest first, and the share of the area's median family income each covers.
 * Four steps of the sequential ramp, darkest for the richest tracts: the first is dark enough for a
 * line on the background, and the last stops short of black.
 */
export const LEVELS = [
  { label: "Low income", band: "under 50%", stroke: palette.sequential.continuous(0.65) },
  { label: "Moderate", band: "50–80%", stroke: palette.sequential.continuous(0.9) },
  { label: "Middle", band: "80–120%", stroke: palette.sequential.continuous(1.15) },
  { label: "Upper income", band: "120% or more", stroke: palette.sequential.continuous(1.4) },
] as const;

/** Whose applications are counted: everyone's, or those of non-Hispanic White applicants. */
export type Who = "all" | "white";

/** The tracts of one tenth of the minority share. */
export interface Bin {
  /** "20–30%": from 20% to under 30%. The last bin takes 100% too. */
  readonly label: string;
  /** The decided applications in the bin's tracts of each income level, in LEVELS order. */
  readonly cells: readonly ((typeof LEVELS)[number] & Readonly<Record<Who, Decisions>>)[];
}

export interface Neighbourhoods {
  readonly year: number;
  readonly bins: readonly Bin[];
}

/**
 * The latest year's decided applications by the income level and minority share of the property's
 * census tract. Records with no tract, or whose tract lacks either figure, are left out.
 * Counted per tract first: a second faster in the browser than joining the tracts to every record.
 */
export async function loadNeighbourhoods(): Promise<Neighbourhoods> {
  const year = await loadLatestYear();
  const y = String(year);
  const rows = await fetched<{
    level: Int32;
    bin: Int32;
    decided: Float64;
    denied: Float64;
    white_decided: Float64;
    white_denied: Float64;
  }>(
    `with by_tract as (
  select p.census_tract,
         count(*) as decided,
         count(*) filter (where l.action_taken = 'denied') as denied,
         count(*) filter (where l.derived_race = 'White'
           and l.derived_ethnicity = 'Not Hispanic or Latino') as white_decided,
         count(*) filter (where l.derived_race = 'White'
           and l.derived_ethnicity = 'Not Hispanic or Latino'
           and l.action_taken = 'denied') as white_denied
  from lake.data.ffiec.hmda.loans l
  join lake.data.ffiec.hmda.subject_properties p on p.activity_year = ${y} and p.loan_id = l.loan_id
  where l.activity_year = ${y} and ${DECIDED}
  group by all
)
select case when t.tract_to_msa_income_percent < 50 then 0
            when t.tract_to_msa_income_percent < 80 then 1
            when t.tract_to_msa_income_percent < 120 then 2
            else 3 end as level,
       least(floor(t.minority_population_percent / 10), 9)::int as bin,
       sum(b.decided)::double as decided, sum(b.denied)::double as denied,
       sum(b.white_decided)::double as white_decided, sum(b.white_denied)::double as white_denied
from by_tract b
join lake.data.ffiec.hmda.census_tracts t
  on t.activity_year = ${y} and t.census_tract = b.census_tract
where t.tract_to_msa_income_percent is not null and t.minority_population_percent is not null
group by all`,
    { by: "activity_year", values: [year] },
  );
  if (rows.length === 0) throw new Error(`no decided applications in ${y}`);
  const bins = Array.from({ length: 10 }, (_, bin) => ({
    label: `${String(bin * 10)}–${String(bin * 10 + 10)}%`,
    cells: LEVELS.map((level, i) => {
      const row = rows.find((r) => r.bin === bin && r.level === i);
      return {
        ...level,
        all: { decided: row?.decided ?? 0, denied: row?.denied ?? 0 },
        white: { decided: row?.white_decided ?? 0, denied: row?.white_denied ?? 0 },
      };
    }),
  }));
  return { year, bins };
}
