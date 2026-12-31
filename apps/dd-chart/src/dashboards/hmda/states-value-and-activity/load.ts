import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { loadYears } from "../data";

/** An area needs this many records in each year to be drawn: it leaves out only the territories. */
const MIN_RECORDS = 5000;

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

/**
 * The first and the latest year's records and median property values by state, lowest first value
 * first. `fitted` is the state's change on the least-squares line of change on the log of its first
 * value, each state weighted equally.
 */
export async function loadComparison() {
  const years = (await loadYears()).map((y) => y.year);
  const [from, to] = [Math.min(...years), Math.max(...years)];
  const rows = await fetched<{
    code: Utf8;
    from_records: Float64;
    to_records: Float64;
    from_value: Float64;
    to_value: Float64;
    change: Float64;
    fitted: Float64;
  }>(
    `select state_code as code,
  count(*) filter (where activity_year = ${String(from)})::double as from_records,
  count(*) filter (where activity_year = ${String(to)})::double as to_records,
  median(property_value_midpoint) filter (where activity_year = ${String(from)})::double as from_value,
  median(property_value_midpoint) filter (where activity_year = ${String(to)})::double as to_value,
  to_records / from_records - 1 as change,
  regr_intercept(change, log10(from_value)) over ()
    + regr_slope(change, log10(from_value)) over () * log10(from_value) as fitted
from lake.data.ffiec.hmda.subject_properties
where activity_year in (${String(from)}, ${String(to)}) and state_code is not null
group by all
having least(from_records, to_records) >= ${String(MIN_RECORDS)}
order by from_value, code`,
    { by: "activity_year", values: [from, to] },
  );
  return { from, to, states: rows.map((r) => ({ ...r, name: NAMES[r.code] ?? r.code })) };
}
export type Comparison = Awaited<ReturnType<typeof loadComparison>>;
export type State = Comparison["states"][number];
