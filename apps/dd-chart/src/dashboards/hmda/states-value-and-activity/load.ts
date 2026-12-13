import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { loadYears } from "../data";

/** An area needs this many records in each year to be drawn: it leaves out only the territories. */
export const MIN_RECORDS = 5000;

/** Postal codes to names, for the 50 states, DC and Puerto Rico; the schema holds no names. */
const NAMES: Readonly<Record<string, string>> = {
  AL: "Alabama",
  AK: "Alaska",
  AZ: "Arizona",
  AR: "Arkansas",
  CA: "California",
  CO: "Colorado",
  CT: "Connecticut",
  DE: "Delaware",
  DC: "District of Columbia",
  FL: "Florida",
  GA: "Georgia",
  HI: "Hawaii",
  ID: "Idaho",
  IL: "Illinois",
  IN: "Indiana",
  IA: "Iowa",
  KS: "Kansas",
  KY: "Kentucky",
  LA: "Louisiana",
  ME: "Maine",
  MD: "Maryland",
  MA: "Massachusetts",
  MI: "Michigan",
  MN: "Minnesota",
  MS: "Mississippi",
  MO: "Missouri",
  MT: "Montana",
  NE: "Nebraska",
  NV: "Nevada",
  NH: "New Hampshire",
  NJ: "New Jersey",
  NM: "New Mexico",
  NY: "New York",
  NC: "North Carolina",
  ND: "North Dakota",
  OH: "Ohio",
  OK: "Oklahoma",
  OR: "Oregon",
  PA: "Pennsylvania",
  PR: "Puerto Rico",
  RI: "Rhode Island",
  SC: "South Carolina",
  SD: "South Dakota",
  TN: "Tennessee",
  TX: "Texas",
  UT: "Utah",
  VT: "Vermont",
  VA: "Virginia",
  WA: "Washington",
  WV: "West Virginia",
  WI: "Wisconsin",
  WY: "Wyoming",
};

/** One area in one year: its records and the median property value they relied on. */
interface Tally {
  readonly records: number;
  /** Median property_value_midpoint, dollars; a $10k band centre, so it moves in $10k steps. */
  readonly value: number;
}

/** One of the two years compared: every record of it, and those with no state_code. */
export interface Total {
  readonly year: number;
  readonly records: number;
  readonly unlocated: number;
}

/** A drawn area: both years side by side. */
export interface State {
  readonly code: string;
  readonly name: string;
  readonly from: Tally;
  readonly to: Tally;
  /** Records in the latest year over records in the first, minus one: -0.32 is a 32% fall. */
  readonly change: number;
  /** The median value's own change, likewise. */
  readonly valueChange: number;
}

export interface Comparison {
  /** The first HMDA year in this form, and the latest. */
  readonly from: Total;
  readonly to: Total;
  /** Ascending by the first year's median value, then by code. */
  readonly states: readonly State[];
  /** Codes with a state_code but too few records to draw (the territories). */
  readonly left: readonly string[];
  /** Least-squares line of change on log10(first year's value), each area weighted equally. */
  readonly fit: { readonly slope: number; readonly intercept: number; readonly r: number };
}

/**
 * The first and the latest year of subject_properties, grouped by state: two columns, about 20 MiB
 * a year, of those two years' files alone. A null state_code comes back as '' and is kept apart; a
 * state where no record gave a value (none does today) comes back with value 0 and is not drawn.
 */
export async function loadComparison(): Promise<Comparison> {
  const years = (await loadYears()).map((y) => y.year);
  const [first, last] = [years[0], years.at(-1)];
  if (first === undefined || last === undefined || first === last)
    throw new Error("subject_properties needs two years to compare");
  const rows = await fetched<{ year: Int32; state: Utf8; records: Float64; value: Float64 }>(
    [last, first]
      .map(
        (
          y,
        ) => `select ${String(y)} as year, coalesce(state_code, '') as state, count(*)::double as records,
  coalesce(median(property_value_midpoint), 0)::double as value
from lake.data.ffiec.hmda.subject_properties
where activity_year = ${String(y)}
group by all`,
      )
      .join("\nunion all\n"),
    { by: "activity_year", values: [first, last] },
  );
  const total = (year: number): Total => {
    const of = rows.filter((r) => r.year === year);
    const sum = (list: typeof rows) => list.reduce((t, r) => t + r.records, 0);
    return { year, records: sum(of), unlocated: sum(of.filter((r) => r.state === "")) };
  };
  const tally = (year: number, code: string): Tally | undefined => {
    const row = rows.find((r) => r.year === year && r.state === code && r.value > 0);
    return row && { records: row.records, value: row.value };
  };

  const states: State[] = [];
  const left: string[] = [];
  for (const code of new Set(rows.flatMap((r) => (r.state === "" ? [] : [r.state])))) {
    const [a, b] = [tally(first, code), tally(last, code)];
    const name = NAMES[code];
    if (a && b && name !== undefined && a.records >= MIN_RECORDS && b.records >= MIN_RECORDS)
      states.push({
        code,
        name,
        from: a,
        to: b,
        change: b.records / a.records - 1,
        valueChange: b.value / a.value - 1,
      });
    else left.push(code);
  }
  states.sort((p, q) => p.from.value - q.from.value || p.code.localeCompare(q.code));

  const xs = states.map((s) => Math.log10(s.from.value));
  const ys = states.map((s) => s.change);
  const mean = (v: readonly number[]) => v.reduce((t, x) => t + x, 0) / Math.max(1, v.length);
  const [mx, my] = [mean(xs), mean(ys)];
  let [sxx, syy, sxy] = [0, 0, 0];
  for (let i = 0; i < states.length; i++) {
    const [dx, dy] = [(xs[i] ?? mx) - mx, (ys[i] ?? my) - my];
    sxx += dx * dx;
    syy += dy * dy;
    sxy += dx * dy;
  }
  const slope = sxx > 0 ? sxy / sxx : 0;
  return {
    from: total(first),
    to: total(last),
    states,
    left: left.toSorted(),
    fit: {
      slope,
      intercept: my - slope * mx,
      r: sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : 0,
    },
  };
}
