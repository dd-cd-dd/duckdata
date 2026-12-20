import { ink } from "../../../palette";
import { firstState, regionColour, regionOf, shortName, type Region } from "../areas";
import { TOTAL, TOTAL_PRIVATE, loadMetros } from "../data";
import { fit, groupBy, median, type Fit } from "../stats";

export type View = "size" | "trend";

/** Rows of the trend view, top to bottom; a metro's region is its first-named state's. */
export const ROWS: readonly Region[] = ["West", "Northeast", "Midwest", "South", "Territory"];
/** Every territory metro is in Puerto Rico. */
export const regionName = (region: Region): string =>
  region === "Territory" ? "Puerto Rico" : region;

/**
 * West and South, mostly above and mostly below the trend, in their colours from the page's region
 * key; Northeast and Midwest, which sit either side of it, hardly darker than the ground inside a grey
 * outline; Puerto Rico in solid grey.
 */
export const KEY: readonly {
  readonly label: string;
  readonly regions: readonly Region[];
  readonly fill: string;
  readonly stroke: string;
  /** Draw order: the greys under the two hues. */
  readonly order: number;
}[] = [
  { label: "West", regions: ["West"], fill: regionColour("West"), stroke: ink.primary, order: 1 },
  {
    label: "South",
    regions: ["South"],
    fill: regionColour("South"),
    stroke: ink.primary,
    order: 1,
  },
  {
    label: "Northeast and Midwest",
    regions: ["Northeast", "Midwest"],
    fill: ink.hairline,
    stroke: ink.mixed,
    order: 0,
  },
  {
    label: "Puerto Rico",
    regions: ["Territory"],
    fill: regionColour("Territory"),
    stroke: ink.mixed,
    order: 0,
  },
];
export const paint = (region: Region): Omit<(typeof KEY)[number], "label" | "regions"> =>
  KEY.find((k) => k.regions.includes(region)) ?? { fill: ink.mixed, stroke: ink.mixed, order: 0 };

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
  /** What the U.S. trend predicts for a metro of this size, USD an hour. */
  readonly expected: number;
  /** pay / expected − 1: +0.2 is 20% above the trend. */
  readonly gap: number;
}

export interface PayVsSize {
  readonly year: number;
  /** Every metro with published pay, largest first. */
  readonly metros: readonly Metro[];
  /** ln(pay) on ln(jobs), least squares over the U.S. metros (Puerto Rico left out). */
  readonly fit: Fit;
  /** How much more the trend pays for each doubling of jobs: 0.054 is 5.4%. */
  readonly perDoubling: number;
  readonly usCount: number;
  readonly medianPay: number;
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
  if (us.length === 0) throw new Error("metro_annual has no metro with total private pay");
  const line = fit(us.map((m) => [Math.log(m.jobs), Math.log(m.pay)]));
  return {
    year: rows[0]?.year ?? 0,
    metros: parsed
      .map((m): Metro => {
        const expected = Math.exp(line.intercept + line.slope * Math.log(m.jobs));
        return { ...m, expected, gap: m.pay / expected - 1 };
      })
      .toSorted((p, q) => q.jobs - p.jobs),
    fit: line,
    perDoubling: 2 ** line.slope - 1,
    usCount: us.length,
    medianPay: median(us.map((m) => m.pay)),
  };
}
