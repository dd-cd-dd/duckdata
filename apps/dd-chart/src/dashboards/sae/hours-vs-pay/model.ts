import { CONSTRUCTION, SECTORS, isSector, loadStates, type Pay } from "../data";
import { groupBy, median } from "../stats";

/** One state's industry in the latest year with pay. */
export interface Point extends Pay {
  readonly fips: string;
  readonly state: string;
  readonly code: string;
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
  /** Every industry's points, one industry after another. */
  readonly points: readonly Point[];
  /** Worst-paid per hour (median state) first. */
  readonly industries: readonly Industry[];
  /** The name of every state with at least one point, by fips, which is also the order of names. */
  readonly states: ReadonlyMap<string, string>;
}

/**
 * Every state industry with published pay in the latest year that has any: the ten supersectors,
 * except mining, logging and construction (published as one row for only seven states), with
 * construction alone (43 states) in its place.
 */
export async function loadScatter(): Promise<Scatter> {
  const paid = (await loadStates()).flatMap(({ year, area: fips, name: state, code, pay }) =>
    pay !== undefined && ((isSector(code) && code !== "15000000") || code === CONSTRUCTION)
      ? [{ year, fips, state, code, ...pay }]
      : [],
  );
  const year = paid.at(-1)?.year;
  if (year === undefined) throw new Error("state_annual has no state industry with published pay");
  const latest = paid.filter((p) => p.year === year);
  const industries = [...groupBy(latest, (p) => p.code)]
    .map(([code, members]): Industry => ({
      code,
      label: isSector(code) ? SECTORS[code] : "Construction",
      points: members.toSorted((a, b) => b.hourly - a.hourly),
      hours: median(members.map((p) => p.hours)),
      hourly: median(members.map((p) => p.hourly)),
    }))
    .toSorted((a, b) => a.hourly - b.hourly);
  return {
    year,
    points: industries.flatMap((i) => i.points),
    industries,
    states: new Map(latest.map((p) => [p.fips, p.state])),
  };
}
