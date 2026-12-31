import { firstState, regionOf, shortName, type Region } from "../areas";
import { TOTAL, TOTAL_PRIVATE, loadMetros } from "../data";
import { fit, groupBy } from "../stats";

export type View = "size" | "trend";

/** Rows of the trend view, top to bottom; a metro's region is its first-named state's. */
export const ROWS: readonly Region[] = ["West", "Northeast", "Midwest", "South", "Territory"];
/** Every territory metro is in Puerto Rico. */
export const regionName = (region: Region): string =>
  region === "Territory" ? "Puerto Rico" : region;

/** One metro in the latest annual year. */
export interface Metro {
  readonly code: string;
  /** BLS's full name: "San Jose-Sunnyvale-Santa Clara, CA". */
  readonly name: string;
  /** "San Jose, CA". */
  readonly short: string;
  readonly region: Region;
  /** Total nonfarm jobs, annual average. */
  readonly jobs: number;
  /** Total private average hourly earnings, USD. */
  readonly pay: number;
  /** Total private average weekly hours. */
  readonly hours: number;
  /** The trend's USD an hour for this many jobs: ln(pay) on ln(jobs), without Puerto Rico. */
  readonly expected: number;
  /** pay / expected − 1: +0.2 is 20% above the trend. */
  readonly gap: number;
}

export interface PayVsSize {
  readonly year: number;
  /** Every metro with published pay, largest first. */
  readonly metros: readonly Metro[];
}

export async function loadPayVsSize(): Promise<PayVsSize> {
  const rows = await loadMetros();
  const parsed = [...groupBy(rows, (r) => r.area).values()].flatMap((own) => {
    const total = own.find((r) => r.code === TOTAL);
    const pay = own.find((r) => r.code === TOTAL_PRIVATE)?.pay;
    if (total === undefined || pay === undefined) return [];
    const { area: code, name, jobs } = total;
    const region = regionOf(firstState(name));
    return [
      { code, name, short: shortName(name), region, jobs, pay: pay.hourly, hours: pay.hours },
    ];
  });
  const us = parsed.filter((m) => m.region !== "Territory");
  const line = fit(us.map((m) => [Math.log(m.jobs), Math.log(m.pay)]));
  return {
    year: rows[0]?.year ?? 0,
    metros: parsed
      .map((m): Metro => {
        const expected = Math.exp(line.intercept + line.slope * Math.log(m.jobs));
        return { ...m, expected, gap: m.pay / expected - 1 };
      })
      .toSorted((p, q) => q.jobs - p.jobs),
  };
}
