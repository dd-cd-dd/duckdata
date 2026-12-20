import { change } from "../../../palette";
import { NAICS_2022, SECTORS, loadQuarterly, quantile, type QuarterRow } from "../data";
import { MONTHS, formatChange } from "../format";

export const QUARTERS = ["Q1", "Q2", "Q3", "Q4"] as const;

/** One private four-digit industry's year: its jobs by month and its pay per job by quarter. */
export interface Industry {
  readonly code: string;
  readonly name: string;
  readonly sector: string;
  /** Average monthly jobs over the whole window. */
  readonly jobs: number;
  /** Each calendar month's jobs as % of the industry's trend (100 is the trend). */
  readonly months: readonly number[];
  /** Each quarter's pay per job as % of its trend. */
  readonly quarters: readonly number[];
  /** Months (0-11) of the highest and lowest index. */
  readonly high: number;
  readonly low: number;
  /** The largest departure from the trend in any month, in percentage points. */
  readonly reach: number;
}

/** A sector's (or all private industries') pay per job by quarter. */
export interface Sector {
  readonly code: string;
  readonly name: string;
  readonly quarters: readonly number[];
  /** Its industries with the widest pay calendars, widest first. */
  readonly widest: readonly Industry[];
}

export interface Group<T> {
  readonly label: string;
  readonly rows: readonly T[];
}

export interface Calendar {
  /** First and last month (months since January of year 0) whose ratio to trend is averaged. */
  readonly from: number;
  readonly to: number;
  /** Every industry measured, Unclassified excluded. */
  readonly industries: readonly Industry[];
  /** The industries reaching SEASONAL or more, grouped by their most extreme month. */
  readonly seasonal: readonly Group<Industry>[];
  /** All private industries first, then the sectors grouped by their highest-paid quarter. */
  readonly pay: readonly Group<Sector>[];
  /** Industries left out because a quarter was suppressed or missing, or a value was not positive. */
  readonly incomplete: number;
}

/** An industry is seasonal when some month sits at least this many points off its trend. */
export const SEASONAL = 5;

/**
 * Bin edges of the colour key, in points off the trend either way: each step doubles, from the
 * departure that makes an industry seasonal, so every coloured cell is one.
 */
export const EDGES = [SEASONAL, 10, 20] as const;

/** The diverging fill of an index: blue below the trend, green above, near white within ±EDGES[0]. */
export function fill(index: number): string {
  const off = index - 100;
  const step = EDGES.filter((edge) => Math.abs(off) >= edge).length;
  return change((1.5 * Math.sign(off) * step) / EDGES.length);
}

/** An index as its departure from the trend: "+84%", "−37%", "0%". */
export const formatOff = (index: number): string => formatChange(index / 100 - 1, 0);

/**
 * The seasonal index of a series that starts at the first slot of a year (January, Q1): each value
 * over the centred moving average of one year around it (2 × `period`), averaged by slot, × 100.
 * The trend, not the calendar-year mean, so an industry growing through the year does not read as
 * busiest in December. With `breaks`, a jump at the turn of the year that differs from the usual
 * one (the median) is taken as a reclassification, as QCEW's annual reassignments land in
 * January, and the later years are levelled to the earlier before averaging.
 */
function seasonal(values: readonly number[], period: number, breaks: boolean): number[] {
  const half = period / 2;
  const turns = values.flatMap((v, i) =>
    i > 0 && i % period === 0 ? [Math.log(v / (values[i - 1] ?? v))] : [],
  );
  const usual = turns.length === 0 ? 0 : quantile(turns, 0.5);
  let shift = 0;
  const level = values.map((v, i) => {
    if (breaks && i > 0 && i % period === 0) shift += (turns[i / period - 1] ?? usual) - usual;
    return v / Math.exp(shift);
  });
  const sums = Array.from({ length: period }, () => ({ sum: 0, n: 0 }));
  for (let i = half; i < level.length - half; i++) {
    let trend = ((level[i - half] ?? 0) + (level[i + half] ?? 0)) / 2;
    for (let k = i - half + 1; k < i + half; k++) trend += level[k] ?? 0;
    const slot = sums[i % period];
    if (slot) {
      slot.sum += (level[i] ?? 0) / (trend / period);
      slot.n += 1;
    }
  }
  return sums.map((s) => (s.sum / s.n) * 100);
}

const argBy = (values: readonly number[], better: (a: number, b: number) => boolean): number =>
  values.reduce((best, v, i) => (better(v, values[best] ?? v) ? i : best), 0);

/** The sector code a four-digit code sits in, given the sector codes ("31-33" spans 31 to 33). */
function sectorOf(code: string, sectors: readonly string[]): string {
  const two = Number(code.slice(0, 2));
  return (
    sectors.find((s) => {
      const [from = "", to = from] = s.split("-");
      return two >= Number(from) && two <= Number(to);
    }) ?? ""
  );
}

/**
 * The final quarters from NAICS_2022 on of the shared quarterly read's private total, sectors and
 * four-digit industries; an industry without every quarter is left out.
 */
export async function loadCalendar(): Promise<Calendar> {
  const rows = (await loadQuarterly()).filter(
    (r) => r.ownership === "private" && r.quarter >= NAICS_2022 * 4 && !r.preliminary,
  );
  const first = Math.min(...rows.map((r) => r.quarter));
  const last = Math.max(...rows.map((r) => r.quarter));
  const span = last - first + 1;
  if (first % 4 !== 0 || span < 8)
    throw new Error(
      `national_quarterly has ${String(span)} quarters from Q1; two years are needed`,
    );

  const series = new Map<string, QuarterRow[]>();
  for (const r of rows) {
    const key = `${r.level}/${r.code}`;
    series.set(key, [...(series.get(key) ?? []), r]);
  }
  // Every quarter present and every value positive, or the industry is left out.
  const whole = [...series.values()].filter(
    (qs) => qs.length === span && qs.every((q) => q.wages > 0 && q.jobs.every((jobs) => jobs > 0)),
  );
  const incomplete = [...series.values()].filter(
    (qs) => qs[0]?.level === "naics4" && !whole.includes(qs),
  ).length;

  const sectorRows = whole.filter((qs) => qs[0]?.level === "sector" && qs[0].code !== "99");
  const sectorCodes = sectorRows.map((qs) => qs[0]?.code ?? "");
  const pay = (qs: readonly QuarterRow[]) =>
    seasonal(
      qs.map((q) => q.wages / (q.jobs[0] + q.jobs[1] + q.jobs[2])),
      4,
      false,
    );

  const industries: Industry[] = whole
    .filter((qs) => qs[0]?.level === "naics4" && qs[0].code !== "9999")
    .map((qs) => {
      const head = qs[0];
      const monthly = qs.flatMap((q) => [...q.jobs]);
      const months = seasonal(monthly, 12, true);
      const high = argBy(months, (a, b) => a > b);
      const low = argBy(months, (a, b) => a < b);
      return {
        code: head?.code ?? "",
        // BLS writes the one initialism among the four-digit names as a word.
        name: (head?.name ?? "").replace(/^Rv /, "RV "),
        sector: sectorOf(head?.code ?? "", sectorCodes),
        jobs: monthly.reduce((a, b) => a + b, 0) / monthly.length,
        months,
        quarters: pay(qs),
        high,
        low,
        reach: Math.max((months[high] ?? 100) - 100, 100 - (months[low] ?? 100)),
      };
    });

  // A seasonal industry is grouped by its most extreme month, high or low, and the groups run
  // through the year by when the industry is busy: a July dip (the school year) sits with January.
  const groups = new Map<number, { label: string; rows: Industry[] }>();
  for (const i of industries.filter((i) => i.reach >= SEASONAL)) {
    const peaks = (i.months[i.high] ?? 100) - 100 >= 100 - (i.months[i.low] ?? 100);
    const key = peaks ? i.high * 2 : ((i.low + 6) % 12) * 2 + 1;
    const label = peaks ? `Peaks in ${MONTHS[i.high] ?? ""}` : `Dips in ${MONTHS[i.low] ?? ""}`;
    groups.set(key, { label, rows: [...(groups.get(key)?.rows ?? []), i] });
  }
  const seasonalGroups = [...groups.entries()]
    .toSorted(([a], [b]) => a - b)
    .map(([, g]) => ({ label: g.label, rows: g.rows.toSorted((a, b) => b.reach - a.reach) }));

  const swing = (values: readonly number[]) => Math.max(...values) - Math.min(...values);
  const sectors: Sector[] = sectorRows.map((qs) => {
    const code = qs[0]?.code ?? "";
    const within = industries.filter((i) => i.sector === code);
    return {
      code,
      name: SECTORS[code] ?? qs[0]?.name ?? "",
      quarters: pay(qs),
      // A sector that is one industry has nothing inside it to point to.
      widest:
        within.length < 2
          ? []
          : within.toSorted((a, b) => swing(b.quarters) - swing(a.quarters)).slice(0, 3),
    };
  });
  const byQuarter = QUARTERS.map((label, q) => ({
    label: `Peaks in ${label}`,
    rows: sectors
      .filter((s) => argBy(s.quarters, (a, b) => a > b) === q)
      .toSorted((a, b) => swing(b.quarters) - swing(a.quarters)),
  })).filter((g) => g.rows.length > 0);
  const total = whole.find((qs) => qs[0]?.level === "ownership_total");
  const all: Group<Sector>[] =
    total === undefined
      ? []
      : [
          {
            label: "",
            rows: [
              { code: "10", name: "All private industries", quarters: pay(total), widest: [] },
            ],
          },
        ];

  return {
    from: first * 3 + 6,
    to: (last + 1) * 3 - 7,
    industries,
    seasonal: seasonalGroups,
    pay: [...all, ...byQuarter],
    incomplete,
  };
}
