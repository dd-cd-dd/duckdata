import { CONSTRUCTION, SECTORS, isSector, loadStates, type Pay } from "../data";
import { groupBy, median } from "../stats";

/** A state's industry in the latest year with pay, its industry's name, and its pay rank there. */
export interface Point extends Pay {
  readonly fips: string;
  readonly state: string;
  readonly code: string;
  readonly label: string;
  /** 1 is the best-paid state per hour in this industry. */
  readonly rank: number;
  /** How many states publish pay for this industry. */
  readonly of: number;
}

export interface Industry {
  readonly code: string;
  readonly label: string;
  /** Its states, best paid per hour first. */
  readonly points: readonly Point[];
  /** Medians across its states (not weighted: BLS publishes no weights for these averages). */
  readonly hours: number;
  readonly hourly: number;
}

export interface Scatter {
  readonly year: number;
  readonly points: readonly Point[];
  /** Worst-paid per hour (median state) first. */
  readonly industries: readonly Industry[];
  /** Every state with at least one point, by name. */
  readonly states: readonly { readonly fips: string; readonly name: string }[];
}

/**
 * Every state industry with published pay in the latest year that has any: the ten supersectors,
 * except mining, logging and construction (published as one row for only seven states), with
 * construction alone (43 states) in its place.
 */
export async function loadScatter(): Promise<Scatter> {
  const rows = await loadStates();
  const year = Math.max(...rows.flatMap((r) => (r.pay === undefined ? [] : [r.year])));
  const cells = rows.flatMap(({ year: y, area: fips, name: state, code, pay }) =>
    y === year &&
    pay !== undefined &&
    ((isSector(code) && code !== "15000000") || code === CONSTRUCTION)
      ? [{ fips, state, code, ...pay }]
      : [],
  );
  if (cells.length === 0) throw new Error("state_annual has no state industry with published pay");
  const industries = [...groupBy(cells, (c) => c.code)]
    .map(([code, members]): Industry => {
      const label = isSector(code) ? SECTORS[code] : "Construction";
      const ranked = members.toSorted((a, b) => b.hourly - a.hourly);
      return {
        code,
        label,
        points: ranked.map((c, i) => ({
          ...c,
          label,
          rank: i + 1,
          of: ranked.length,
        })),
        hours: median(members.map((c) => c.hours)),
        hourly: median(members.map((c) => c.hourly)),
      };
    })
    .toSorted((a, b) => a.hourly - b.hourly);
  const points = industries.flatMap((i) => i.points);
  return {
    year,
    points,
    industries,
    states: [...new Map(points.map((p) => [p.fips, p.state]))]
      .map(([fips, name]) => ({ fips, name }))
      .toSorted((a, b) => a.name.localeCompare(b.name)),
  };
}
