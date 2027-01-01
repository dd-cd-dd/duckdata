import type { Float64 } from "apache-arrow";
import { query } from "../../../access";
import { formatMonth, formatSigned } from "../format";

/**
 * The series the picker offers, all seasonally adjusted and dated by publication: the three H.8
 * closed-end home-loan series that split the banks by size, then three widely watched series revised
 * in more ordinary ways. Most other FRED series are hardly revised, and would draw one line.
 */
export const EXEMPLARS = [
  { value: "CRLLCBW027SBOG", label: "Large banks' home loans", axis: "Home loans, $ billions" },
  { value: "CRLSCBW027SBOG", label: "Small banks' home loans", axis: "Home loans, $ billions" },
  { value: "CRLACBW027SBOG", label: "All banks' home loans", axis: "Home loans, $ billions" },
  { value: "JTSJOL", label: "Job openings", axis: "Job openings, thousands" },
  { value: "MDSP", label: "Mortgage debt service", axis: "% of disposable income" },
  { value: "ICSA", label: "Jobless claims", axis: "Initial claims per week" },
] as const;
export type SeriesId = (typeof EXEMPLARS)[number]["value"];

/** A value of one observation date, `t` in ms since 1970. */
export interface Point {
  readonly t: number;
  readonly value: number;
}

/** The whole series as it stood on one publication day. */
export interface Rung {
  /** That day, in ms since 1970: the last publication of its calendar year. */
  readonly t: number;
  /** In date order, without the dates that had no value then. */
  readonly points: readonly Point[];
  /** Per date the latest rung holds too, how far this one's value is from it: −0.19 is 19% below. */
  readonly changes: readonly Point[];
}

export interface History {
  readonly label: string;
  readonly axis: string;
  readonly oldest: Rung;
  /** In date order. */
  readonly between: readonly Rung[];
  readonly latest: Rung;
}

/** One series as each year's last vintage saw it: a version holds until its date's next version. */
export async function loadHistory(id: SeriesId): Promise<History> {
  const rows = await query<{ rung: Float64; t: Float64; value: Float64 }>(
    `with versions as (
  select date, value, dd_as_at_date::date as vintage,
    lead(vintage, 1, date '9999-12-31') over (partition by date order by vintage) as until
  from lake.data.fred.series.observations
  where series_id = '${id}'
)
select epoch_ms(rung)::double as rung, epoch_ms(date)::double as t, value
from (select max(vintage) as rung from versions group by year(vintage))
join versions on vintage <= rung and rung < until
where value is not null
order by all`,
  );
  const byRung = new Map<number, Point[]>();
  for (const { rung, t, value } of rows) {
    const points = byRung.get(rung);
    if (points === undefined) byRung.set(rung, [{ t, value }]);
    else points.push({ t, value });
  }
  const now = new Map([...byRung.values()].at(-1)?.map((p) => [p.t, p.value]));
  const [oldest, ...between] = [...byRung].map(([t, points]) => ({
    t,
    points,
    changes: points.flatMap((p) => {
      const latest = now.get(p.t);
      return latest === undefined ? [] : [{ t: p.t, value: p.value / latest - 1 }];
    }),
  }));
  const latest = between.pop();
  if (oldest === undefined || latest === undefined) throw new Error(`${id} has under two vintages`);
  const { label, axis } = EXEMPLARS.find((e) => e.value === id) ?? EXEMPLARS[0];
  return { label, axis, oldest, between, latest };
}

export const year = (t: number): number => new Date(t).getUTCFullYear();
/** "28 Dec 2012". */
export const formatDay = (t: number): string =>
  `${String(new Date(t).getUTCDate())} ${formatMonth(year(t) * 12 + new Date(t).getUTCMonth())}`;
/** "+24%", "−1.9%", "−0.41%", "0%": two significant figures. */
export function formatChange(change: number): string {
  const pct = Math.abs(change * 100);
  return `${formatSigned(change * 100, pct >= 9.95 ? 0 : pct >= 0.995 ? 1 : 2)}%`;
}
