import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";

/**
 * The series the picker offers: the three H.8 closed-end home-loan series that split the banking
 * system by size (large, small, and all banks, which they sum to), then three widely watched
 * series revised in more ordinary ways. A free picker over all 4,904 series would mostly draw one
 * line: 78% of values have a single version.
 */
export const EXEMPLARS = [
  {
    id: "CRLLCBW027SBOG",
    label: "Large banks' home loans",
    note: "The Fed's H.8 release sorts banks into large and small by size and restates the whole history on today's sorting, so as banks grew into the large group, the large group's past grew with them. Compare small banks' and all banks'.",
  },
  {
    id: "CRLSCBW027SBOG",
    label: "Small banks' home loans",
    note: "The mirror image of large banks': each bank that grew out of the small group took its whole history with it, so the small group's past shrank.",
  },
  {
    id: "CRLACBW027SBOG",
    label: "All banks' home loans",
    note: "Large and small banks together: the reshuffling between them cancels out, and what is left is ordinary correction.",
  },
  {
    id: "JTSJOL",
    label: "Job openings",
    note: "Ordinary revision: each year's benchmark and new seasonal factors nudge recent months either way, and no publication moved the whole history.",
  },
  {
    id: "MDSP",
    label: "Mortgage debt service",
    note: "A redefinition: one publication replaced the series with a new measure, higher in every quarter, starting in 2005 and dropping the years before. A change of method, not of data.",
  },
  {
    id: "ICSA",
    label: "Jobless claims",
    note: "Ordinary revision: each week's first count is corrected the next week, and new seasonal factors each spring move the last few years; older history stays put.",
  },
] as const;
export type SeriesId = (typeof EXEMPLARS)[number]["id"];

/** One observation date's value as a vintage published it; `day` is days since 1970-01-01. */
export interface Point {
  readonly day: number;
  readonly value: number;
}

/** The whole series as it stood on one publication day: every date it then held a value for. */
export interface Rung {
  /** The vintage, days since 1970-01-01: the last publication of its calendar year. */
  readonly day: number;
  /** In date order; a date withdrawn (null) at that vintage is absent, not zero. */
  readonly points: readonly Point[];
}

export interface History {
  readonly id: SeriesId;
  readonly title: string;
  /** Today's units: every rung is expressed in them. */
  readonly units: string;
  /** Distinct publication days in ALFRED's record of the series. */
  readonly vintages: number;
  /** Stored versions: one per value per publication that changed it. */
  readonly versions: number;
  /**
   * ALFRED's first record of the series, days since 1970-01-01. Values it already held then are
   * dated to this day (`first_vintage`): published no later than it, perhaps long before.
   */
  readonly firstArchived: number;
  /** Values an older vintage stated in another unit label (billions, say), rescaled to `units`. */
  readonly relabelled: number;
  /** Oldest first; the last is today's series. Never empty. */
  readonly rungs: readonly [Rung, ...Rung[]];
}

/** SQL for the power of ten a units label states (Billions of ... is 1e9), else 1. */
const magnitude = (column: string): string =>
  `case when ${column} like 'Thousands%' then 1e3 when ${column} like 'Millions%' then 1e6
    when ${column} like 'Billions%' then 1e9 when ${column} like 'Trillions%' then 1e12 else 1 end`;

const cache = new Map<SeriesId, Promise<History>>();

/**
 * One series as each year's last vintage saw it. Every stored version holds from its publication
 * day until the next version of the same date (lead over the date's versions), so the as-of value
 * at a rung is the one version whose span contains it: an interval join that returns one row per
 * rung and date instead of shipping every version. `last_modified` rows carry no vintage and are
 * left out; `first_vintage` rows are bounds (published no later than ALFRED's first record), which
 * still makes them correct as-of any later rung. The series_id filter prunes to its row groups: the
 * large-bank series, the most revised, reads about 3 MB, the others well under 1 MB.
 */
export function loadHistory(id: SeriesId): Promise<History> {
  const cached = cache.get(id);
  if (cached !== undefined) return cached;
  const load = (async (): Promise<History> => {
    const [rows, meta] = await Promise.all([
      query<{ rung: Int32; day: Int32; value: Float64; relabelled: Int32 }>(
        `with o as (
  select date, dd_as_at_date::date as vintage, value, units
  from lake.data.fred.series.observations
  where series_id = '${id}' and as_at_basis <> 'last_modified'
),
spans as (
  select date, vintage, value, units,
    lead(vintage, 1, DATE '9999-12-31') over (partition by date order by vintage) as until
  from o
),
ladder as (select max(vintage) as rung from o group by year(vintage)),
today as (select units from lake.data.fred.series.series where series_id = '${id}')
select datediff('day', DATE '1970-01-01', l.rung)::int as rung,
  datediff('day', DATE '1970-01-01', s.date)::int as day,
  s.value * (${magnitude("s.units")}) / (${magnitude("t.units")}) as value,
  (s.units <> t.units)::int as relabelled
from ladder l
join spans s on s.vintage <= l.rung and l.rung < s.until
cross join today t
where s.value is not null
order by l.rung, s.date`,
      ),
      query<{ title: Utf8; units: Utf8; vintages: Int32; versions: Int32; first: Int32 }>(
        `select s.title, s.units, count(distinct o.dd_as_at_date)::int as vintages, count(*)::int as versions,
  datediff('day', DATE '1970-01-01', min(o.dd_as_at_date)::date)::int as first
from lake.data.fred.series.series s
join lake.data.fred.series.observations o using (series_id)
where s.series_id = '${id}' and o.as_at_basis <> 'last_modified'
group by all`,
      ),
    ]);
    const head = meta[0];
    if (head === undefined) throw new Error(`${id} is not in lake.data.fred.series.series`);
    // Rows arrive ordered by rung, then date: each new rung starts a new run.
    const rungs = rows.reduce<{ day: number; points: Point[] }[]>((all, r) => {
      const open = all.at(-1);
      const point = { day: r.day, value: r.value };
      if (open?.day === r.rung) open.points.push(point);
      else all.push({ day: r.rung, points: [point] });
      return all;
    }, []);
    const [first, ...rest] = rungs;
    if (first === undefined) throw new Error(`${id} has no published values`);
    return {
      id,
      title: head.title,
      units: head.units,
      vintages: head.vintages,
      versions: head.versions,
      firstArchived: head.first,
      relabelled: rows.reduce((n, r) => n + r.relabelled, 0),
      rungs: [first, ...rest],
    };
  })();
  cache.set(id, load);
  load.catch(() => cache.delete(id));
  return load;
}
