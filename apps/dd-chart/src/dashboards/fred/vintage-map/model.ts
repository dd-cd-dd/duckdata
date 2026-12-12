import { FIRST_MONTH, FIRST_QUARTER, type Cell, type Release } from "./load";

/** What the chart shows: every release, or one group of them. */
export type Show = "all" | Release;
export const RELEASES: readonly Release[] = ["H.8", "Z.1", "Other"];

type ByRelease = Record<Release, number>;
/** Row counts of one place on the map, split by release group: dated rows and first-vintage walls. */
export interface Counts {
  readonly dated: Readonly<ByRelease>;
  readonly walls: Readonly<ByRelease>;
}
/** One (publication month, period quarter) square, with what each release group put there. */
interface Spot extends Counts {
  readonly month: number;
  readonly quarter: number;
}
/** One publication year, for the table view. */
export interface Year extends Counts {
  readonly year: number;
  /** Dated rows published more than five years after their period began. */
  readonly late: Readonly<ByRelease>;
  /** The oldest quarter each release group's dated rows that year describe; absent if none. */
  readonly oldest: Readonly<Partial<ByRelease>>;
}

export interface Grid {
  readonly spots: readonly Spot[];
  /** Rows by publication month and by period quarter, the two margins. */
  readonly months: ReadonlyMap<number, Counts>;
  readonly quarters: ReadonlyMap<number, Counts>;
  readonly years: readonly Year[];
  /** The last month and quarter with any row (quarters can run ahead of publication). */
  readonly lastMonth: number;
  readonly lastQuarter: number;
  readonly totals: Totals;
}

export interface Totals {
  readonly dated: number;
  /** Rows of series ALFRED does not hold: no publication date at all, so not on the map. */
  readonly undated: number;
  /** Rows published before FIRST_MONTH; then rows published since but about a period before FIRST_QUARTER. */
  readonly early: number;
  readonly ancient: number;
  /** Dated rows published more than five years after their period began, and H.8's share of them. */
  readonly late: number;
  readonly lateH8: number;
  /** Months with dated H.8 rows, and how many of them republished a period before 1990. */
  readonly h8Months: number;
  readonly h8Deep: number;
  /** The month with the most first-vintage rows, and how many. */
  readonly wallMonth: number;
  readonly wallMonthRows: number;
}

const zero = (): ByRelease => ({ "H.8": 0, "Z.1": 0, Other: 0 });

/** Folds the query's cells into map squares, margins and years; last_modified rows are only counted. */
export function buildGrid(cells: readonly Cell[]): Grid {
  const spots = new Map<number, Spot & { dated: ByRelease; walls: ByRelease }>();
  const months = new Map<number, { dated: ByRelease; walls: ByRelease }>();
  const quarters = new Map<number, { dated: ByRelease; walls: ByRelease }>();
  const years = new Map<
    number,
    Year & { dated: ByRelease; walls: ByRelease; late: ByRelease; oldest: Partial<ByRelease> }
  >();
  let [dated, undated, late, lateH8, early, ancient] = [0, 0, 0, 0, 0, 0];
  /** The oldest quarter each month's dated H.8 rows describe. */
  const h8 = new Map<number, number>();
  let [lastMonth, lastQuarter] = [FIRST_MONTH, FIRST_QUARTER];
  for (const c of cells) {
    if (c.basis === "last_modified") {
      undated += c.rows;
      continue;
    }
    if (c.month < FIRST_MONTH) {
      early += c.rows;
      continue;
    }
    if (c.quarter < FIRST_QUARTER) {
      ancient += c.rows;
      continue;
    }
    const kind = c.basis === "vintage" ? "dated" : "walls";
    const key = c.month * 100_000 + c.quarter;
    const spot = spots.get(key) ?? {
      dated: zero(),
      walls: zero(),
      month: c.month,
      quarter: c.quarter,
    };
    spot[kind][c.release] += c.rows;
    spots.set(key, spot);
    const m = months.get(c.month) ?? { dated: zero(), walls: zero() };
    m[kind][c.release] += c.rows;
    months.set(c.month, m);
    const q = quarters.get(c.quarter) ?? { dated: zero(), walls: zero() };
    q[kind][c.release] += c.rows;
    quarters.set(c.quarter, q);
    const year = Math.floor(c.month / 12);
    const y = years.get(year) ?? { year, dated: zero(), walls: zero(), late: zero(), oldest: {} };
    y[kind][c.release] += c.rows;
    years.set(year, y);
    lastMonth = Math.max(lastMonth, c.month);
    lastQuarter = Math.max(lastQuarter, c.quarter);
    if (kind === "walls") continue;
    dated += c.rows;
    late += c.late;
    y.late[c.release] += c.late;
    y.oldest[c.release] = Math.min(y.oldest[c.release] ?? c.quarter, c.quarter);
    if (c.release === "H.8") {
      lateH8 += c.late;
      h8.set(c.month, Math.min(h8.get(c.month) ?? c.quarter, c.quarter));
    }
  }
  const [wallMonth, wallMonthRows] = [...months].reduce<[number, number]>(
    (best, [month, m]) => {
      const n = sum(m.walls, "all");
      return n > best[1] ? [month, n] : best;
    },
    [FIRST_MONTH, 0],
  );
  return {
    spots: [...spots.values()],
    months,
    quarters,
    years: [...years.values()].toSorted((a, b) => a.year - b.year),
    lastMonth,
    lastQuarter,
    totals: {
      dated,
      undated,
      early,
      ancient,
      late,
      lateH8,
      h8Months: h8.size,
      h8Deep: [...h8.values()].filter((q) => q < 1990 * 4).length,
      wallMonth,
      wallMonthRows,
    },
  };
}

/** The rows of `by` the chart shows under `show`. */
export function sum(by: Readonly<ByRelease>, show: Show): number {
  return show === "all" ? by["H.8"] + by["Z.1"] + by.Other : by[show];
}

/** The oldest quarter a year's dated rows describe under `show`, if it has any. */
export function oldest(year: Year, show: Show): number | undefined {
  const quarters = (show === "all" ? RELEASES : [show]).flatMap((r) => year.oldest[r] ?? []);
  return quarters.length === 0 ? undefined : Math.min(...quarters);
}

/** "Q1 1990". */
export function formatQuarter(quarter: number): string {
  return `Q${String((quarter % 4) + 1)} ${String(Math.floor(quarter / 4))}`;
}
