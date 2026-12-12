import { POSTAL } from "../areas";
import {
  SECTORS,
  SHORT_SECTORS,
  TOTAL,
  isSector,
  loadStates,
  type AreaRow,
  type Sector,
} from "../data";
import { groupBy } from "../stats";

/** A statewide unit: a state, DC, Puerto Rico or the Virgin Islands. */
export interface Unit {
  readonly fips: string;
  readonly name: string;
  /** USPS code, the line's end label. */
  readonly postal: string;
}

/** A year's share of the unit's (or the nation's) total nonfarm jobs, as a fraction. */
export interface Point {
  readonly year: number;
  readonly share: number;
}

/** One unit's line in one panel; it starts in the first year, so `points[0]` is its baseline. */
export interface Line {
  readonly unit: Unit;
  readonly points: readonly Point[];
  readonly first: number;
  readonly last: number;
  /** Any point is the total less the other nine supersectors (see loadShift). */
  readonly filled: boolean;
}

export interface Panel {
  readonly code: string;
  readonly name: string;
  readonly lines: readonly Line[];
  /** All 50 states and DC: their summed sector jobs over their summed totals. */
  readonly nation: Line;
  /** Lines whose last share is above their first. */
  readonly rose: number;
}

/** Where the pointer is: its panel, its year, and the nearest line's unit ("" for the nation). */
export interface Pointer {
  readonly code: string;
  readonly year: number;
  readonly fips: string;
}

export interface Shift {
  readonly firstYear: number;
  readonly lastYear: number;
  /** By the nation's change in share, largest gain first. */
  readonly panels: readonly Panel[];
  /** Every unit, by name. */
  readonly units: readonly Unit[];
  /** The y domain shared by every panel: change in share since the first year, as a fraction. */
  readonly domain: readonly [number, number];
}

/**
 * Every statewide unit's ten supersectors as shares of its total nonfarm jobs, every year they are
 * published (1990 on), one line per unit and sector that starts in the first year. The ten sum to
 * the total to within BLS's rounding of annual averages, so where exactly one is missing (Florida's
 * and Puerto Rico's mining, logging and construction before 2002 and 2001) it is the total less the
 * other nine; a unit-year missing more is left out.
 */
export async function loadShift(): Promise<Shift> {
  const rows = await loadStates();
  const firstYear = Math.min(...rows.filter((r) => isSector(r.code)).map((r) => r.year));
  const lastYear = Math.max(...rows.map((r) => r.year));
  const codes = Object.keys(SECTORS).filter(isSector);
  const units = new Map<string, Unit>();
  /** By sector, then unit: each year's sector and total jobs, and whether the sector was filled. */
  type Years = { year: number; jobs: number; total: number; filled: boolean }[];
  const sectors = new Map<Sector, Map<string, Years>>();
  const unitYears = groupBy(
    rows.filter((r) => r.year >= firstYear && (r.code === TOTAL || isSector(r.code))),
    (r) => `${r.area}/${String(r.year)}`,
  );
  for (const own of unitYears.values()) {
    const total = own.find((r) => r.code === TOTAL);
    const published = new Map(
      own.flatMap((r): [Sector, AreaRow][] => (isSector(r.code) ? [[r.code, r]] : [])),
    );
    const missing = codes.filter((c) => !published.has(c));
    if (total === undefined || missing.length > 1) continue;
    const rest = total.jobs - [...published.values()].reduce((s, r) => s + r.jobs, 0);
    if (!units.has(total.area))
      units.set(total.area, {
        fips: total.area,
        name: total.name,
        postal: POSTAL[total.area] ?? total.area,
      });
    for (const code of codes) {
      const byUnit = sectors.get(code) ?? new Map<string, Years>();
      const jobs = published.get(code)?.jobs ?? rest;
      byUnit.set(total.area, [
        ...(byUnit.get(total.area) ?? []),
        { year: total.year, jobs, total: total.jobs, filled: !published.has(code) },
      ]);
      sectors.set(code, byUnit);
    }
  }
  const line = (unit: Unit, points: readonly Point[], filled: boolean): Line | undefined => {
    const [head] = points;
    const tail = points.at(-1);
    return head && tail && head.year === firstYear
      ? { unit, points, first: head.share, last: tail.share, filled }
      : undefined;
  };
  const NATION: Unit = { fips: "", name: "50 states and DC", postal: "US" };
  const panels = [...sectors].flatMap(([code, byUnit]): Panel[] => {
    const lines = [...byUnit].flatMap(([fips, ys]) => {
      const unit = units.get(fips);
      const l =
        unit &&
        line(
          unit,
          ys.map((y) => ({ year: y.year, share: y.jobs / y.total })),
          ys.some((y) => y.filled),
        );
      return l ? [l] : [];
    });
    const sums = new Map<number, { jobs: number; total: number }>();
    for (const [fips, ys] of byUnit)
      for (const y of ys)
        // State FIPS codes stop at 56; Puerto Rico (72) and the Virgin Islands (78) are not pooled.
        if (Number(fips) <= 56) {
          const s = sums.get(y.year) ?? { jobs: 0, total: 0 };
          sums.set(y.year, { jobs: s.jobs + y.jobs, total: s.total + y.total });
        }
    const nation = line(
      NATION,
      [...sums]
        .toSorted(([a], [b]) => a - b)
        .map(([year, s]) => ({ year, share: s.jobs / s.total })),
      false,
    );
    return nation
      ? [
          {
            code,
            name: SHORT_SECTORS[code] ?? SECTORS[code],
            lines,
            nation,
            rose: lines.filter((l) => l.last > l.first).length,
          },
        ]
      : [];
  });
  const changes = panels.flatMap((p) =>
    p.lines.flatMap((l) => l.points.map((q) => q.share - l.first)),
  );
  return {
    firstYear,
    lastYear,
    panels: panels.toSorted(
      (a, b) => b.nation.last - b.nation.first - (a.nation.last - a.nation.first),
    ),
    units: [...units.values()].toSorted((a, b) => a.name.localeCompare(b.name)),
    domain: [Math.min(0, ...changes), Math.max(0, ...changes)],
  };
}

/** "+6.8 pts", "−17.3 pts": a change in share, in percentage points. */
export function formatPoints(change: number): string {
  const pts = Math.round(change * 1000) / 10;
  return `${pts > 0 ? "+" : pts < 0 ? "−" : "±"}${Math.abs(pts).toFixed(1)} pts`;
}
