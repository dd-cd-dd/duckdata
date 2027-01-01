import { loadAnnual } from "../data";
import { formatChange } from "../format";

export type Growth = Awaited<ReturnType<typeof loadGrowth>>;
export type Order = "growth" | "supersector";

/** "+3.4%", "−12%": one decimal under 10%, none above. */
export const formatGrowth = (change: number): string =>
  formatChange(change, Math.abs(change) < 0.0995 ? 1 : 0);

/** By long-run growth, or grouped by supersector (BLS order) and by growth within. */
export const ordered = ({ industries }: Growth, order: Order) =>
  order === "growth"
    ? industries
    : industries.toSorted((a, b) => a.supersectorCode.localeCompare(b.supersectorCode));

/** Every industry of the partition of nonfarm jobs, the fastest growing first. */
export async function loadGrowth() {
  const rows = (await loadAnnual()).filter((r) => r.partition);
  const first = Math.min(...rows.map((r) => r.year));
  const last = Math.max(...rows.map((r) => r.year));
  /** The columns: the first year has no change. */
  const years = Array.from({ length: last - first }, (_, i) => first + 1 + i);
  const industries = rows
    .filter((r) => r.year === last)
    .map(({ code, name, supersector, supersectorCode }) => {
      const jobs = new Map(rows.filter((r) => r.code === code).map((r) => [r.year, r.jobs]));
      // BLS publishes a series up to the newest year or not at all, but one can begin late.
      const growth = (from: number, to: number): number | undefined => {
        const [before, now] = [jobs.get(from), jobs.get(to)];
        return before === undefined || now === undefined ? undefined : now / before - 1;
      };
      /** One for each of `years`. */
      const changes = years.map((year) => growth(year - 1, year));
      const known = changes.filter((c) => c !== undefined);
      return {
        code,
        name,
        supersector,
        supersectorCode,
        jobs,
        changes,
        longRun: growth(first, last),
        shrinking: `${String(known.filter((c) => c < 0).length)} of ${String(known.length)}`,
      };
    })
    .toSorted((a, b) => (b.longRun ?? -1) - (a.longRun ?? -1));
  /** For each of `years`, how many industries have a change and how many of those shrank. */
  const breadth = years.map((_, i) => {
    const known = industries.flatMap((industry) => industry.changes[i] ?? []);
    return { shrank: known.filter((c) => c < 0).length, of: known.length };
  });
  return { industries, years, first, last, breadth };
}
