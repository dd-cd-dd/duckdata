import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";

/**
 * The Consumer Expenditure Survey's ways of splitting households (consumer units, by their
 * reference person). Age and income fifths are the two traced as paths; the rest are context.
 */
type Dimension =
  | "age"
  | "income"
  | "composition"
  | "earners"
  | "size"
  | "race"
  | "region"
  | "occupation"
  | "education"
  | "generation";

/** A year's split of one group's households: whole percents, as BLS publishes them. */
export interface Tenure {
  readonly mortgage: number;
  readonly outright: number;
  /** The remainder, 100 less the two owner shares. */
  readonly renting: number;
}

export interface Group {
  /** The CE characteristic code shared by the pair of series, as in CXU980230<code>M. */
  readonly code: string;
  readonly dimension: Dimension;
  readonly label: string;
  /** Every year both shares are published. */
  readonly years: ReadonlyMap<number, Tenure>;
}

export interface Households {
  /** All consumer units, every year. */
  readonly all: ReadonlyMap<number, Tenure>;
  /** Age bands, youngest first, then income fifths, lowest first, then the context groups. */
  readonly groups: readonly Group[];
  /** The first year every age band and income fifth is published. */
  readonly first: number;
  /** The last year every age band and income fifth is published. */
  readonly last: number;
}

export const DIMENSIONS: Readonly<Record<Dimension, string>> = {
  age: "Age of the reference person",
  income: "Income before taxes, fifths",
  composition: "Household composition",
  earners: "Number of earners",
  size: "Household size",
  race: "Race",
  region: "Region",
  occupation: "Occupation",
  education: "Highest education",
  generation: "Generation",
};

/**
 * The groups drawn, by CE characteristic code. Totals that overlap their parts (age 65 or over,
 * all married couples, all college graduates), income in dollar brackets (redefined over the
 * years), deciles (from 2014 only; the fifths go back to 1984), the degenerate housing-tenure
 * split and the ended urban/rural split are left out.
 */
const GROUPS: readonly (readonly [code: string, dimension: Dimension, label: string])[] = [
  ["LB0402", "age", "Under 25"],
  ["LB0403", "age", "25–34"],
  ["LB0404", "age", "35–44"],
  ["LB0405", "age", "45–54"],
  ["LB0406", "age", "55–64"],
  ["LB0408", "age", "65–74"],
  ["LB0409", "age", "75 and over"],
  ["LB0102", "income", "Lowest fifth"],
  ["LB0103", "income", "Second fifth"],
  ["LB0104", "income", "Middle fifth"],
  ["LB0105", "income", "Fourth fifth"],
  ["LB0106", "income", "Highest fifth"],
  ["LB0603", "composition", "Married couple, no children"],
  ["LB0605", "composition", "Married, oldest child under 6"],
  ["LB0606", "composition", "Married, oldest child 6–17"],
  ["LB0607", "composition", "Married, oldest child 18+"],
  ["LB0608", "composition", "Other married couple"],
  ["LB0609", "composition", "Single parent"],
  ["LB0610", "composition", "Single person and other"],
  ["LB0702", "earners", "Single, no earner"],
  ["LB0703", "earners", "Single, one earner"],
  ["LB0704", "earners", "Two or more people, no earner"],
  ["LB0705", "earners", "Two or more people, one earner"],
  ["LB0706", "earners", "Two or more people, two earners"],
  ["LB0707", "earners", "Two or more people, three+ earners"],
  ["LB0502", "size", "One person"],
  ["LB0504", "size", "Two people"],
  ["LB0505", "size", "Three people"],
  ["LB0506", "size", "Four people"],
  ["LB0507", "size", "Five or more people"],
  ["LB0903", "race", "White and other races"],
  ["LB0904", "race", "Asian"],
  ["LB0905", "race", "Black"],
  ["LB1002", "race", "Hispanic or Latino"],
  ["LB1102", "region", "Northeast"],
  ["LB1103", "region", "Midwest"],
  ["LB1104", "region", "South"],
  ["LB1105", "region", "West"],
  ["LB1202", "occupation", "Self-employed"],
  ["LB1204", "occupation", "Managers and professionals"],
  ["LB1205", "occupation", "Technical, sales and clerical"],
  ["LB1206", "occupation", "Service workers"],
  ["LB1207", "occupation", "Construction and mechanics"],
  ["LB1208", "occupation", "Operators and laborers"],
  ["LB1209", "occupation", "Retired"],
  ["LB1403", "education", "No high school diploma"],
  ["LB1404", "education", "High school graduate"],
  ["LB1405", "education", "Some college"],
  ["LB1406", "education", "Associate's degree"],
  ["LB1408", "education", "Bachelor's degree"],
  ["LB1409", "education", "Graduate degree"],
  ["LB1607", "generation", "Born 1997 or later"],
  ["LB1608", "generation", "Born 1981–1996"],
  ["LB1603", "generation", "Born 1965–1980"],
  ["LB1604", "generation", "Born 1946–1964"],
  ["LB1609", "generation", "Born 1945 or earlier"],
];
const ALL = "LB0101";

/**
 * Today's values of the two percent-of-households measures, every group and year: series ids
 * CXU980230<code>M (homeowner with mortgage) and CXU980240<code>M (without). The prefix filter
 * prunes `observations` to the row groups of the CE series, a few hundred kB.
 */
export async function loadHouseholds(): Promise<Households> {
  const rows = await query<{ code: Utf8; year: Int32; mortgage: Float64; outright: Float64 }>(
    `select substr(series_id, 10, 6) as code, year(date)::int as year,
  any_value(value) filter (where series_id like 'CXU980230%') as mortgage,
  any_value(value) filter (where series_id like 'CXU980240%') as outright
from lake.data.fred.series.observations
where series_id like 'CXU9802%' and latest and value is not null
group by all
having mortgage is not null and outright is not null`,
  );
  const byCode = new Map<string, Map<number, Tenure>>();
  for (const r of rows) {
    const years = byCode.get(r.code) ?? new Map<number, Tenure>();
    years.set(r.year, {
      mortgage: r.mortgage,
      outright: r.outright,
      renting: 100 - r.mortgage - r.outright,
    });
    byCode.set(r.code, years);
  }
  const allYears = byCode.get(ALL);
  if (allYears === undefined || allYears.size === 0)
    throw new Error("No Consumer Expenditure tenure shares for all consumer units");
  const groups = GROUPS.flatMap(([code, dimension, label]): Group[] => {
    const years = byCode.get(code);
    return years === undefined || years.size === 0 ? [] : [{ code, dimension, label, years }];
  });
  const traced = groups.filter((g) => g.dimension === "age" || g.dimension === "income");
  const common = [...allYears.keys()]
    .filter((y) => traced.every((g) => g.years.has(y)))
    .toSorted((a, b) => a - b);
  const first = common.at(0);
  const last = common.at(-1);
  if (first === undefined || last === undefined || traced.length < 12)
    throw new Error("Age and income groups have no year in common");
  return { all: allYears, groups, first, last };
}
