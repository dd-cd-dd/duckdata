import type { Float64, Int32, Bool, Utf8 } from "apache-arrow";
import { query } from "../../access";

export type Measure = "wage" | "employment" | "lq";
export const MEASURE_LABELS: Record<Measure, string> = {
  wage: "Median annual wage",
  employment: "Employment",
  lq: "Location quotient",
};

export interface Occupation {
  code: string;
  name: string;
  detailed: boolean;
}

export async function loadOccupations(): Promise<{ year: number; occupations: Occupation[] }> {
  const rows = await query<{ code: Utf8; name: Utf8; detailed: Bool; year: Int32 }>(`
    select occupation_code as code, occupation_name as name, occupation_group = 'detailed' as detailed, year::integer as year
    from lake.data.bls.oews.state
    where year = (select max(year) from lake.data.bls.oews.state)
    group by all order by code`);
  return {
    year: rows[0]?.year ?? 0,
    occupations: rows.map(({ code, name, detailed }) => ({ code, name, detailed })),
  };
}

export type StateValues = Record<Measure, Map<string, number>>;

export async function loadStateValues(code: string): Promise<StateValues> {
  const rows = await query<{ fips: Utf8; measure: Utf8; value: Float64 }>(`
    select fips, measure, value from (unpivot (
      select state_fips as fips, annual_median_wage as wage,
             employment::double as employment, location_quotient as lq
      from lake.data.bls.oews.state
      where year = (select max(year) from lake.data.bls.oews.state)
        and occupation_code = '${code}' and state_fips < '60'
    ) on wage, employment, lq into name measure value value)`);
  const values: StateValues = { wage: new Map(), employment: new Map(), lq: new Map() };
  for (const { fips, measure, value } of rows) {
    if (measure === "wage") values.wage.set(fips, value);
    else if (measure === "employment") values.employment.set(fips, value);
    else if (measure === "lq") values.lq.set(fips, value);
  }
  return values;
}
