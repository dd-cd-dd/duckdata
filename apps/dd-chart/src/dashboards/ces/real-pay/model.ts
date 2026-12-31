import { PRIVATE, loadAnnual, shortName, type AnnualRow } from "../data";
import { formatChange, formatDollars, formatPercent } from "../format";

const PAID = [
  "production",
  "productionHours",
  "productionHourly",
  "productionRealHourly",
  "productionRealWeekly",
] as const;
/** One industry's year whose production and nonsupervisory pay is all published (1964 on). */
export type Year = AnnualRow & Readonly<Record<(typeof PAID)[number], number>>;

/** Where real weekly pay peaked before its long fall. Fixed, so a new peak cannot move the comparison. */
const BASE = 1972;

export type RealPay = Awaited<ReturnType<typeof loadRealPay>>;
/** An industry from the base year to the last. */
export type Move = RealPay["moves"][number];

/** A share as a whole percent, to a tenth under 1%: "22%", "0.4%". */
const formatShare = (share: number): string => formatPercent(share, share < 0.0095 ? 1 : 0);

/** "$380 → $430 (+13%)". */
const moved = ([from, to]: readonly [number, number], format: (v: number) => string): string =>
  `${format(from)} → ${format(to)} (${formatChange(to / from - 1, 0)})`;

export async function loadRealPay() {
  const paid = (await loadAnnual()).filter((r): r is Year => PAID.every((k) => r[k] !== null));
  const years = paid.filter((r) => r.code === PRIVATE);
  const base = years.find((y) => y.year === BASE);
  const last = years.at(-1);
  if (base === undefined || last === undefined)
    throw new Error(`no production-worker pay for total private in ${String(BASE)}`);
  // Total private and its ten supersectors: nothing else has production pay before 1990.
  const moves = paid
    .filter((r) => r.year === BASE)
    .flatMap((from) => {
      const to = paid.find((r) => r.code === from.code && r.year === last.year);
      if (to === undefined) return [];
      const weekly = [from.productionRealWeekly, to.productionRealWeekly] as const;
      const hourly = [from.productionRealHourly, to.productionRealHourly] as const;
      const hours = [from.productionHours, to.productionHours] as const;
      const shares = [from.production / base.production, to.production / last.production] as const;
      return {
        code: from.code,
        name: shortName(from.code, from.name),
        total: from.code === PRIVATE,
        weekly,
        /** Shares of total private's production jobs. */
        shares,
        facts: [
          { label: "Weekly pay", value: moved(weekly, (v) => formatDollars(v, false)) },
          { label: "Hourly pay", value: moved(hourly, formatDollars) },
          { label: "Weekly hours", value: moved(hours, (v) => v.toFixed(1)) },
          { label: "Share of jobs", value: shares.map(formatShare).join(" → ") },
        ],
      };
    })
    .toSorted(
      (a, b) =>
        Number(a.total) - Number(b.total) || b.weekly[1] / b.weekly[0] - a.weekly[1] / a.weekly[0],
    );
  return {
    years,
    base,
    last,
    /** The first later year whose real hourly pay is above the base year's. */
    regained: years.find(
      (y) => y.year > BASE && y.productionRealHourly > base.productionRealHourly,
    ),
    /** Most gained first, then total private. */
    moves,
  };
}
