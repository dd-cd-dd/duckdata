import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { isLenderKind, kindSql, loadYears } from "../data";
import {
  ACTION_GROUPS,
  SIZE_GROUPS,
  type ActionGroup,
  type ActionYear,
  type FilerCell,
  type Filing,
  type SizeBand,
} from "./model";

const isSizeBand = (value: string): value is SizeBand => SIZE_GROUPS.some((g) => g.key === value);

/**
 * Every year of the filers table cut by lender type and size band: the one file of the filers
 * table, about 0.3 MB for the columns named here. Lender size is lar_count, the records a lender
 * filed, in the five bands the chart draws.
 */
export async function loadFilings(): Promise<readonly Filing[]> {
  const rows = await fetched<{
    year: Int32;
    kind: Utf8;
    size: Utf8;
    lenders: Int32;
    records: Float64;
  }>(`select activity_year::int as year, ${kindSql("agency", "respondent_name")} as kind,
  case when lar_count < 100 then 'under_100' when lar_count < 500 then '100_499'
    when lar_count < 5000 then '500_4999' when lar_count < 50000 then '5000_49999' else '50000_up' end as size,
  count(*)::int as lenders, sum(lar_count)::double as records
from lake.data.ffiec.hmda.filers
group by all order by all`);
  if (rows.length === 0) throw new Error("lake.data.ffiec.hmda.filers holds no years");
  const years = new Map<number, FilerCell[]>();
  for (const { year, kind, size, lenders, records } of rows) {
    if (!isLenderKind(kind))
      throw new Error(`${String(year)} has filers of unknown kind '${kind}'`);
    if (!isSizeBand(size)) throw new Error(`${String(year)} has filers of unknown size '${size}'`);
    years.set(year, [...(years.get(year) ?? []), { kind, size, lenders, records }]);
  }
  return [...years].map(([year, cells]): Filing => ({ year, cells }));
}

/**
 * Every year's records by what they are: loans.activity_year and action_taken only, about 8 MB in
 * about 1,200 requests cold. It costs almost nothing once the volume chart, the next section, has
 * read the same column chunks, which is why it is read only when this split is chosen.
 */
export async function loadActions(): Promise<readonly ActionYear[]> {
  const years = (await loadYears()).map((y) => y.year);
  const rows = await fetched<{ year: Int32; action: Utf8; records: Float64 }>(
    `select activity_year::int as year, action_taken as action, count(*)::double as records
from lake.data.ffiec.hmda.loans
where activity_year in (${years.join(", ")})
group by all`,
    { by: "activity_year", values: years },
  );
  const counts = new Map<number, Record<ActionGroup, number>>(
    years.map((year) => [
      year,
      { originated: 0, approved: 0, denied: 0, withdrawn: 0, purchased: 0 },
    ]),
  );
  for (const { year, action, records } of rows) {
    const group = ACTION_GROUPS.find((g) => g.codes.includes(action));
    const yearCounts = counts.get(year);
    if (group === undefined)
      throw new Error(`${String(year)} has records with action_taken '${action}'`);
    if (yearCounts === undefined) throw new Error(`loans returned unexpected year ${String(year)}`);
    yearCounts[group.key] += records;
  }
  return [...counts].map(([year, yearCounts]): ActionYear => ({ year, counts: yearCounts }));
}
