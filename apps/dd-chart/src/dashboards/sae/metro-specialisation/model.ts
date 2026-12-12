import { shortName } from "../areas";
import {
  SECTORS,
  TOTAL,
  isSector,
  loadMetros,
  loadStates,
  type AreaRow,
  type Sector,
} from "../data";
import { median } from "../stats";

export interface Metro {
  readonly code: string;
  readonly name: string;
  /** First city and first state: "Elkhart, IN" for "Elkhart-Goshen, IN". */
  readonly short: string;
  readonly total: number;
  /** Shares of the supersectors it publishes; an absent one is unpublished, not zero. */
  readonly shares: ReadonlyMap<Sector, number>;
}

/** One metro's dot in one strip. */
export interface Dot {
  readonly metro: Metro;
  readonly share: number;
  /** Its share over the strip's median metro share: 2 is twice the typical metro's. */
  readonly ratio: number;
}

export interface Strip {
  readonly sector: Sector;
  readonly label: string;
  readonly median: number;
  /** Metros that publish this supersector, by share ascending. */
  readonly dots: readonly Dot[];
  /** The lowest and highest of the 50 states. */
  readonly states: {
    readonly low: { readonly name: string; readonly share: number };
    readonly high: { readonly name: string; readonly share: number };
  };
}

export interface Specialisation {
  readonly year: number;
  /** Top to bottom, by median metro share descending. */
  readonly strips: readonly Strip[];
  readonly metros: readonly Metro[];
}

/**
 * Each area's supersector jobs over its own total nonfarm row, not a sum of what it publishes, since
 * 74 metros publish fewer than ten supersectors.
 */
function shares(rows: readonly AreaRow[]) {
  const totals = new Map(
    rows.filter((r) => r.code === TOTAL && r.jobs > 0).map((r) => [r.area, r]),
  );
  return rows.flatMap((r) => {
    const total = totals.get(r.area);
    return isSector(r.code) && total !== undefined
      ? [
          {
            area: r.area,
            name: r.name,
            total: total.jobs,
            sector: r.code,
            share: r.jobs / total.jobs,
          },
        ]
      : [];
  });
}

/**
 * Every metro's and every state's supersector shares in the latest annual year. States are the 50
 * only: DC is a city, and Puerto Rico and the Virgin Islands are not states.
 */
export async function loadSpecialisation(): Promise<Specialisation> {
  const [metroRows, stateRows] = await Promise.all([loadMetros(), loadStates()]);
  const year = metroRows[0]?.year ?? 0;
  const metros = new Map<string, { name: string; total: number; shares: Map<Sector, number> }>();
  for (const row of shares(metroRows)) {
    const metro = metros.get(row.area) ?? { name: row.name, total: row.total, shares: new Map() };
    metro.shares.set(row.sector, row.share);
    metros.set(row.area, metro);
  }
  const states = shares(
    stateRows.filter((r) => r.year === year && Number(r.area) <= 56 && r.area !== "11"),
  );
  const all: Metro[] = [...metros].map(([code, m]) => ({ code, ...m, short: shortName(m.name) }));
  const strips = Object.entries(SECTORS).flatMap(([sector, label]): Strip[] => {
    if (!isSector(sector)) return [];
    const published = all
      .flatMap((metro) => {
        const share = metro.shares.get(sector);
        return share === undefined ? [] : [{ metro, share }];
      })
      .toSorted((a, b) => a.share - b.share);
    const ranged = states.filter((s) => s.sector === sector).toSorted((a, b) => a.share - b.share);
    const [low, high] = [ranged[0], ranged.at(-1)];
    if (published.length === 0 || low === undefined || high === undefined) return [];
    const mid = median(published.map((d) => d.share));
    return [
      {
        sector,
        label,
        median: mid,
        dots: published.map((d) => ({ ...d, ratio: d.share / mid })),
        states: { low, high },
      },
    ];
  });
  if (strips.length === 0) throw new Error(`No metro publishes a supersector in ${String(year)}`);
  return {
    year,
    strips: strips.toSorted((a, b) => b.median - a.median),
    metros: all.toSorted((a, b) => a.name.localeCompare(b.name)),
  };
}
