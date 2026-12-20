import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { shortName } from "../areas";
import { TOTAL } from "../data";
import { MONTHS } from "../format";
import { TAILS, diverging } from "../ui";
import { groupBy, median, ward } from "../stats";

/** The run of ordinary years averaged: after the 2008-09 recession's tail, before 2020. */
export const FIRST_YEAR = 2015;
export const LAST_YEAR = 2019;

/** One metro's typical year. */
export interface Metro {
  readonly code: string;
  readonly name: string;
  /** "Barnstable Town, MA": the first city and first state of the MSA's name. */
  readonly short: string;
  /** Twelve seasonal factors less one, January first: 0.031 is 3.1% above the adjusted level. */
  readonly months: readonly number[];
  /** Highest month less lowest month, as a share of adjusted jobs. */
  readonly swing: number;
  /** Indexes into `months` of the highest and lowest. */
  readonly peak: number;
  readonly trough: number;
  /** Index into Seasons.shapes. */
  readonly shape: number;
}

/** A block of metros whose years look alike. */
export interface Shape {
  /** Top to bottom: index into Seasons.metros of its first row, and how many rows it has. */
  readonly start: number;
  readonly count: number;
  /** The members' average year, and its highest and lowest month. */
  readonly months: readonly number[];
  readonly peak: number;
  readonly trough: number;
  /** "Jun–Aug" and "Jan–Mar": the months of the average year past half its highest, or its lowest. */
  readonly high: string;
  readonly low: string;
  readonly median: number;
}

export interface Seasons {
  /** Rows top to bottom: shape by shape, each shape's biggest swing first. */
  readonly metros: readonly Metro[];
  readonly shapes: readonly Shape[];
  /** The median metro's swing. */
  readonly median: number;
}

/** Months are clipped here to group the metros, and colour is clearest here. */
const CLAMP = 0.03;
/**
 * Colour goes on darkening to ±END, so the resorts' and college towns' months differ too, and stops
 * there: the ordinary metro moves about 1.5% either side of its adjusted level, so its months keep
 * distinct shades while Cape Cod's ±13% takes the end colours.
 */
export const END = CLAMP * TAILS[1];
export const fill = diverging(CLAMP, TAILS);
/** The dendrogram is cut into this many shapes. */
const SHAPES = 6;

const extremes = (months: readonly number[]) => {
  let [peak, trough] = [0, 0];
  months.forEach((v, i) => {
    if (v > (months[peak] ?? v)) peak = i;
    if (v < (months[trough] ?? v)) trough = i;
  });
  return { peak, trough, swing: (months[peak] ?? 0) - (months[trough] ?? 0) };
};

/** Month indexes as circular runs: [11, 0, 1, 5] is "Dec–Feb, Jun". */
function runs(months: readonly number[]): string {
  const set = new Set(months);
  const name = (i: number) => (MONTHS[i] ?? "").slice(0, 3);
  // Start each run at a month whose previous month is not in the set.
  return [...set]
    .filter((i) => !set.has((i + 11) % 12))
    .toSorted((a, b) => a - b)
    .map((start) => {
      let end = start;
      while (set.has((end + 1) % 12) && (end + 1) % 12 !== start) end = (end + 1) % 12;
      return end === start ? name(start) : `${name(start)}–${name(end)}`;
    })
    .join(", ");
}

/**
 * Every metro's average seasonal factor for each calendar month: unadjusted total nonfarm jobs
 * over BLS's seasonally adjusted figure. metro_monthly is sorted by date, then area, then industry,
 * so the date range and the one industry keep this to five years of 393 rows a month (about 2 MB).
 * A metro-month needs all five years and an adjusted figure in each; BLS publishes one for every
 * metro's total nonfarm, so nothing is dropped today.
 */
async function readMonths() {
  const years = LAST_YEAR - FIRST_YEAR + 1;
  const rows = await query<{ code: Utf8; name: Utf8; month: Int32; seasonal: Float64 }>(
    `select metro_code as code, any_value(metro_name) as name, month(date)::int as month,
  avg(employment_not_seasonally_adjusted / employment_seasonally_adjusted) - 1 as seasonal
from lake.data.bls.sae.metro_monthly
where date >= '${String(FIRST_YEAR)}-01-01' and date < '${String(LAST_YEAR + 1)}-01-01'
  and industry_code = '${TOTAL}' and employment_seasonally_adjusted > 0
group by metro_code, month(date)
having count(*) = ${String(years)}
order by code, month`,
  );
  if (rows.length === 0)
    throw new Error(
      `lake.data.bls.sae.metro_monthly has no adjusted total nonfarm rows for ${String(FIRST_YEAR)} to ${String(LAST_YEAR)}`,
    );
  return rows;
}

/**
 * Metros grouped by Ward clustering of their twelve months, clipped to ±CLAMP so the few resort
 * towns do not form shapes of their own and the clustering sees the shape of the year rather than
 * its size. Shapes run from summer-heavy at the top to summer-light at the bottom (by July less
 * January in the shape's average year); within a shape the biggest swing comes first. A metro
 * without all twelve months is left out.
 */
export async function loadSeasons(): Promise<Seasons> {
  const rows = await readMonths();
  const byCode = new Map<string, { name: string; months: (number | undefined)[] }>();
  for (const row of rows) {
    const own = byCode.get(row.code) ?? { name: row.name, months: MONTHS.map(() => undefined) };
    own.months[row.month - 1] = row.seasonal;
    byCode.set(row.code, own);
  }
  const whole = [...byCode].flatMap(([code, { name, months }]) => {
    const full = months.filter((v) => v !== undefined);
    return full.length === MONTHS.length ? [{ code, name, months: full }] : [];
  });
  if (whole.length < SHAPES) throw new Error("Too few metros have all twelve months");

  const clipped = whole.map((m) => m.months.map((v) => Math.max(-CLAMP, Math.min(CLAMP, v))));
  const { group } = ward(
    whole.length,
    (i, j) => (clipped[i] ?? []).reduce((s, v, k) => s + (v - (clipped[j]?.[k] ?? 0)) ** 2, 0),
    SHAPES,
  );
  const metrosOf = groupBy(
    whole.map((m, i) => ({ ...m, ...extremes(m.months), group: group[i] })),
    (m) => m.group,
  );
  const groups = [...metrosOf.values()]
    .map((list) => {
      const months = MONTHS.map(
        (_, k) => list.reduce((s, m) => s + (m.months[k] ?? 0), 0) / list.length,
      );
      const rows = list.toSorted((a, b) => b.swing - a.swing);
      return { months, rows, lean: (months[6] ?? 0) - (months[0] ?? 0) };
    })
    .toSorted((a, b) => b.lean - a.lean);

  const metros: Metro[] = [];
  const shapes: Shape[] = groups.map((g, shape) => {
    const start = metros.length;
    for (const m of g.rows) metros.push({ ...m, short: shortName(m.name), shape });
    const { peak, trough } = extremes(g.months);
    const [high, low] = [g.months[peak] ?? 0, g.months[trough] ?? 0];
    const past = (test: (v: number) => boolean) => g.months.flatMap((v, i) => (test(v) ? [i] : []));
    return {
      start,
      count: g.rows.length,
      months: g.months,
      peak,
      trough,
      high: runs(past((v) => v >= high / 2)),
      low: runs(past((v) => v <= low / 2)),
      median: median(g.rows.map((m) => m.swing)),
    };
  });
  return { metros, shapes, median: median(metros.map((m) => m.swing)) };
}
