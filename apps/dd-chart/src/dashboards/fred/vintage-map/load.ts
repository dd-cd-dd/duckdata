import type { Int32, Utf8 } from "apache-arrow";
import { scan } from "../scan";

/** The three release groups the chart can show: the two that dominate the table, and the rest. */
export type Release = "H.8" | "Z.1" | "Other";
/**
 * How the row's publication date was known: `vintage` is a real publication date, `first_vintage`
 * only the day ALFRED began tracking the series (an upper bound), and `last_modified` is a series
 * ALFRED does not hold, stamped with the lake's own pull.
 */
export type Basis = "vintage" | "first_vintage" | "last_modified";

/**
 * The map starts at publication month January 2010 and period Q1 1945. Under half a percent of rows
 * were published earlier (mostly H.15 and FOMC series the archive began tracking between 1996 and
 * 2009) and about 1,400 describe earlier periods (some 40 series back to 1853); those 14 and 92
 * years would take half of each axis for almost nothing, so they are counted, not drawn.
 */
export const FIRST_MONTH = 2010 * 12;
export const FIRST_QUARTER = 1945 * 4;

/** One cell of the map: the rows of one release group and basis published in one month about one quarter. */
export interface Cell {
  /** Publication month, as year × 12 + month − 1; FIRST_MONTH − 1 stands for every month before it. */
  readonly month: number;
  /** Period quarter (FRED's `date` is the period start), as year × 4 + quarter − 1; FIRST_QUARTER − 1 stands for every one before it. */
  readonly quarter: number;
  readonly release: Release;
  readonly basis: Basis;
  readonly rows: number;
  /** Of those rows, how many were published more than five years after the period's start. */
  readonly late: number;
}

const RELEASES: Readonly<Record<string, Release>> = { "H.8": "H.8", "Z.1": "Z.1", Other: "Other" };
const BASES: Readonly<Record<string, Basis>> = {
  vintage: "vintage",
  first_vintage: "first_vintage",
  last_modified: "last_modified",
};

/**
 * Every row of observations counted into (publication month, period quarter, release group, basis)
 * cells: about 50,000 of them. It reads series_id, date, dd_as_at_date and as_at_basis of the whole
 * table (about 7 MB, never `value`), through `scan`, so the publication-lag chart's read of the same
 * columns comes from the file cache. dd_as_at_date is the vintage at 00:00 Chicago stored as UTC
 * (05:00 or 06:00), so its UTC calendar date, a plain cast on this UTC session, is the vintage on
 * every vintage and first_vintage row; converting to America/Chicago gives the same days and costs
 * three seconds more in the browser. release_id 22 is H.8 and 52 is Z.1; `current` gives each
 * series exactly one release.
 */
export async function loadCells(): Promise<Cell[]> {
  const rows = await scan<{
    month: Int32;
    quarter: Int32;
    release: Utf8;
    basis: Utf8;
    rows: Int32;
    late: Int32;
  }>(
    `with o as (
  select series_id, date, dd_as_at_date::date as vintage, as_at_basis
  from lake.data.fred.series.observations
), r as (
  select series_id, release_id from lake.data.fred.series._releases where current
)
select
  greatest(year(vintage) * 12 + month(vintage) - 1, ${String(FIRST_MONTH - 1)})::int as month,
  greatest(year(date) * 4 + quarter(date) - 1, ${String(FIRST_QUARTER - 1)})::int as quarter,
  case r.release_id when 22 then 'H.8' when 52 then 'Z.1' else 'Other' end as release,
  as_at_basis as basis,
  count(*)::int as rows,
  count(*) filter (date < vintage - interval 5 year)::int as late
from o left join r using (series_id)
group by all`,
  );
  if (rows.length === 0) throw new Error("lake.data.fred.series.observations returned no rows");
  return rows.map((row) => {
    const release = RELEASES[row.release];
    const basis = BASES[row.basis];
    if (release === undefined || basis === undefined)
      throw new Error(`unexpected release group or as_at_basis: ${row.release}, ${row.basis}`);
    return { ...row, release, basis };
  });
}
