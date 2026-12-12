import { loadAnnual } from "../data";
import { formatChange } from "../format";

export interface Industry {
  readonly code: string;
  readonly name: string;
  readonly supersector: string;
  readonly supersectorCode: string;
  /** Annual average jobs by year; a year BLS publishes nothing for is absent. */
  readonly jobs: ReadonlyMap<number, number>;
  /** Change from the year before, by year, as a fraction; only where both years have jobs. */
  readonly change: ReadonlyMap<number, number>;
  /** Change from the first to the last year, or undefined if either is missing. */
  readonly longRun: number | undefined;
  readonly shrinking: number;
}

export interface Growth {
  readonly industries: readonly Industry[];
  /** The columns: every year with a change, ascending (the first year has none). */
  readonly years: readonly number[];
  readonly first: number;
  readonly last: number;
  /**
   * Per column, how many industries have a change, how many of those shrank, and the change in
   * their summed jobs (all nonfarm jobs, as the rows partition it).
   */
  readonly breadth: ReadonlyMap<
    number,
    { readonly shrank: number; readonly of: number; readonly total: number }
  >;
}

export type Order = "growth" | "supersector";

/** "+3.4%", "−12%": one decimal under 10%, none above. */
export const formatGrowth = (change: number): string =>
  formatChange(change, Math.abs(change) < 0.0995 ? 1 : 0);

/** By long-run growth, or grouped by supersector (BLS order) and by growth within. */
export function ordered(industries: readonly Industry[], order: Order): Industry[] {
  const growth = (a: Industry, b: Industry) =>
    (b.longRun ?? -Infinity) - (a.longRun ?? -Infinity) || a.name.localeCompare(b.name);
  return order === "growth"
    ? industries.toSorted(growth)
    : industries.toSorted(
        (a, b) => a.supersectorCode.localeCompare(b.supersectorCode) || growth(a, b),
      );
}

/** Every industry of the partition of nonfarm jobs, every year it is read. */
export async function loadGrowth(): Promise<Growth> {
  const rows = (await loadAnnual()).filter((r) => r.partition);
  const byCode = new Map<string, (typeof rows)[number][]>();
  for (const row of rows) byCode.set(row.code, [...(byCode.get(row.code) ?? []), row]);
  const first = Math.min(...rows.map((r) => r.year));
  const last = Math.max(...rows.map((r) => r.year));
  const industries = [...byCode.values()].flatMap((own): Industry[] => {
    const head = own[0];
    if (head === undefined) return [];
    const jobs = new Map(own.map((r) => [r.year, r.jobs]));
    const change = new Map<number, number>();
    for (const [year, now] of jobs) {
      const before = jobs.get(year - 1);
      if (before !== undefined && before > 0) change.set(year, now / before - 1);
    }
    const [from, to] = [jobs.get(first), jobs.get(last)];
    return [
      {
        code: head.code,
        name: head.name,
        supersector: head.supersector,
        supersectorCode: head.supersectorCode,
        jobs,
        change,
        longRun: from !== undefined && to !== undefined && from > 0 ? to / from - 1 : undefined,
        shrinking: [...change.values()].filter((c) => c < 0).length,
      },
    ];
  });
  const years = Array.from({ length: last - first }, (_, i) => first + 1 + i);
  const breadth = new Map(
    years.map((year) => {
      const both = industries.flatMap((i) => {
        const [now, before] = [i.jobs.get(year), i.jobs.get(year - 1)];
        return now === undefined || before === undefined || before <= 0 ? [] : [{ now, before }];
      });
      const sum = (pick: (b: { now: number; before: number }) => number) =>
        both.reduce((acc, b) => acc + pick(b), 0);
      const total = sum((b) => b.before) > 0 ? sum((b) => b.now) / sum((b) => b.before) - 1 : 0;
      return [
        year,
        { shrank: both.filter((b) => b.now < b.before).length, of: both.length, total },
      ];
    }),
  );
  return { industries, years, first, last, breadth };
}
