import {
  SECTORS,
  TOTAL,
  isSector,
  loadMetros,
  loadStates,
  type AreaRow,
  type Sector,
} from "../data";
import { groupBy, median } from "../stats";

/** A metro or a state. */
export interface Area {
  readonly code: string;
  readonly name: string;
  readonly total: number;
  /** Shares of the supersectors it publishes; an absent one is unpublished, not zero. */
  readonly shares: ReadonlyMap<Sector, number>;
}

/** One area's share of its jobs in a strip's supersector. */
export interface Dot {
  readonly area: Area;
  readonly share: number;
}

export interface Strip {
  readonly sector: Sector;
  readonly label: string;
  readonly median: number;
  /** Metros that publish this supersector, by share ascending. */
  readonly dots: readonly Dot[];
  /** The states with the lowest and the highest share. */
  readonly low: Dot;
  readonly high: Dot;
}

export interface Specialisation {
  readonly year: number;
  /** Top to bottom, by median metro share descending. */
  readonly strips: readonly Strip[];
  /** By name. */
  readonly metros: readonly Area[];
}

/** Shares are of an area's own total, not of a sum: many metros publish only some supersectors. */
const areas = (rows: readonly AreaRow[]): Area[] =>
  [...groupBy(rows, (r) => r.area)].flatMap(([code, own]) => {
    const total = own.find((r) => r.code === TOTAL);
    if (total === undefined) return [];
    const shares = new Map<Sector, number>();
    for (const r of own) if (isSector(r.code)) shares.set(r.code, r.jobs / total.jobs);
    return [{ code, name: total.name, total: total.jobs, shares }];
  });

/** The areas that publish a supersector, by share ascending. */
const ranked = (all: readonly Area[], sector: Sector): Dot[] =>
  all
    .flatMap((area) => {
      const share = area.shares.get(sector);
      return share === undefined ? [] : [{ area, share }];
    })
    .toSorted((a, b) => a.share - b.share);

/** Every metro's supersector shares in the latest annual year, and the 50 states' range. */
export async function loadSpecialisation(): Promise<Specialisation> {
  const [metroRows, stateRows] = await Promise.all([loadMetros(), loadStates()]);
  const year = metroRows[0]?.year ?? 0;
  const metros = areas(metroRows);
  // Not DC (11), which is a city, nor the territories, whose codes follow Wyoming's 56.
  const states = areas(
    stateRows.filter((r) => r.year === year && r.area !== "11" && Number(r.area) <= 56),
  );
  const strips = Object.entries(SECTORS).flatMap(([sector, label]): Strip[] => {
    if (!isSector(sector)) return [];
    const dots = ranked(metros, sector);
    const range = ranked(states, sector);
    const [low, high] = [range[0], range.at(-1)];
    if (dots.length === 0 || low === undefined || high === undefined) return [];
    return [{ sector, label, median: median(dots.map((d) => d.share)), dots, low, high }];
  });
  if (strips.length === 0) throw new Error(`No supersector shares for ${String(year)}`);
  return {
    year,
    strips: strips.toSorted((a, b) => b.median - a.median),
    metros: metros.toSorted((a, b) => a.name.localeCompare(b.name)),
  };
}
