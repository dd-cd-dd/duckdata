import type { Int32, Utf8 } from "apache-arrow";
import { scan } from "../scan";

/** What the chart shows: every release, one of the two that dominate the table, or the rest. */
export type Show = "all" | "H.8" | "Z.1" | "Other";

/** The years the map starts at. The few rows published or describing earlier would stretch each axis for almost nothing. */
export const FIRST_PUBLISHED = 2010;
export const FIRST_DESCRIBED = 1945;

/**
 * Reads the date columns of all of observations (about 7 MB) through `scan`, so the publication-lag
 * chart finds them in the file cache. A dd_as_at_date is midnight in Chicago, so its UTC date is the
 * same day. last_modified rows have no publication date.
 */
export const loadCells = () =>
  scan<{
    /** As year × 12 + month − 1. */
    month: Int32;
    /** The quarter the period starts in, as year × 4 + quarter − 1. */
    quarter: Int32;
    release: Utf8;
    /** Rows with a real publication date. */
    dated: Int32;
    /** First vintages: published by this month, when the archive began tracking the series. */
    walls: Int32;
    /** Of the dated rows, those published more than five years after their period's start. */
    late: Int32;
  }>(`
select
  (year(o.dd_as_at_date) * 12 + month(o.dd_as_at_date) - 1)::int as month,
  (year(date) * 4 + quarter(date) - 1)::int as quarter,
  case release_id when 22 then 'H.8' when 52 then 'Z.1' else 'Other' end as release,
  count(*) filter (as_at_basis = 'vintage')::int as dated,
  count(*) filter (as_at_basis = 'first_vintage')::int as walls,
  count(*) filter (as_at_basis = 'vintage' and date < o.dd_as_at_date::date - interval 5 year)::int as late
from lake.data.fred.series.observations o
join lake.data.fred.series._releases r using (series_id)
where r.current and as_at_basis <> 'last_modified'
  and o.dd_as_at_date >= '${String(FIRST_PUBLISHED)}-01-01' and date >= '${String(FIRST_DESCRIBED)}-01-01'
group by all`);
/** The rows of one release group published in one month about one quarter. */
export type Cell = Awaited<ReturnType<typeof loadCells>>[number];

/** The cells of `show` added up by a key of theirs, with the oldest quarter their dated rows describe. */
export function tally(cells: readonly Cell[], show: Show, key: (cell: Cell) => number) {
  const totals = new Map<number, { dated: number; walls: number; late: number; oldest: number }>();
  for (const c of cells) {
    if (show !== "all" && c.release !== show) continue;
    const t = totals.get(key(c)) ?? { dated: 0, walls: 0, late: 0, oldest: Infinity };
    t.dated += c.dated;
    t.walls += c.walls;
    t.late += c.late;
    if (c.dated > 0) t.oldest = Math.min(t.oldest, c.quarter);
    totals.set(key(c), t);
  }
  return totals;
}

/** "Q1 1990". */
export const formatQuarter = (quarter: number): string =>
  `Q${String((quarter % 4) + 1)} ${String(Math.floor(quarter / 4))}`;
