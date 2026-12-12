import { NONFARM, loadAnnual, shortName, type AnnualRow } from "../data";

/** The year the counterfactual holds the industry mix at: where the two charts split their story. */
export const BASE = 1990;

export interface Sector {
  readonly code: string;
  readonly name: string;
  readonly short: string;
  /** Women's share of the sector's jobs, 0 to 1, one per year of `Lines.years`. */
  readonly shares: readonly number[];
  /** The sector's share of all jobs (of the 11 supersectors' sum), one per year. */
  readonly weights: readonly number[];
}

export interface Lines {
  readonly years: readonly number[];
  /** Index of BASE in `years`. */
  readonly base: number;
  /** Women's share of all payroll jobs, per year. */
  readonly total: readonly number[];
  /** The same with every supersector held at its BASE share of all jobs, per year. */
  readonly fixed: readonly number[];
  readonly sectors: readonly Sector[];
}

/**
 * The national line, the 11 supersectors and the fixed-mix counterfactual, over the years all
 * twelve have a count of women. The counterfactual weights each year's within-sector shares by
 * the sectors' BASE employment, so it meets the actual line in BASE and parts from it elsewhere
 * only by where the jobs were.
 */
function buildLines(counts: readonly Count[]): Lines {
  const byCode = new Map<string, Map<number, Count>>();
  for (const c of counts) {
    const years = byCode.get(c.code) ?? new Map<number, Count>();
    years.set(c.year, c);
    byCode.set(c.code, years);
  }
  const total = byCode.get(NONFARM);
  const codes = [...byCode.keys()].filter((code) => code !== NONFARM).sort();
  if (total === undefined || codes.length === 0)
    throw new Error("The annual table has no total nonfarm or supersector counts of women");
  const years = [...total.keys()]
    .filter((year) => codes.every((code) => byCode.get(code)?.has(year) === true))
    .sort((a, b) => a - b);
  const base = years.indexOf(BASE);
  if (base < 0) throw new Error(`Not every supersector has a count of women in ${String(BASE)}`);
  const get = (code: string, year: number): Count => {
    const c = byCode.get(code)?.get(year);
    if (c === undefined || c.jobs <= 0) throw new Error(`No jobs for ${code} in ${String(year)}`);
    return c;
  };
  const jobs = years.map((year) => codes.reduce((sum, code) => sum + get(code, year).jobs, 0));
  const sectors = codes.map((code) => {
    const name = get(code, BASE).name;
    return {
      code,
      name,
      short: shortName(code, name),
      shares: years.map((year) => get(code, year).women / get(code, year).jobs),
      weights: years.map((year, y) => get(code, year).jobs / (jobs[y] ?? 1)),
    };
  });
  return {
    years,
    base,
    total: years.map((year) => get(NONFARM, year).women / get(NONFARM, year).jobs),
    fixed: years.map((_, y) =>
      sectors.reduce((sum, s) => sum + (s.weights[base] ?? 0) * (s.shares[y] ?? 0), 0),
    ),
    sectors,
  };
}

/** The same split at finer grain, BASE against the latest year, over the detailed industries. */
interface Check {
  readonly year: number;
  readonly industries: number;
  readonly missing: number;
  /** Women's share of the covered jobs, actual, in the latest year. */
  readonly actual: number;
  /** The latest year's jobs with each industry's BASE share of women: the mix alone. */
  readonly mixOnly: number;
  /** BASE jobs with each industry's latest share of women: the within-industry change alone. */
  readonly withinOnly: number;
  /** Women's share of the covered jobs in BASE. */
  readonly start: number;
}

export interface Women {
  readonly lines: Lines;
  readonly check: Check;
}

/** A row with a count of women: the only rows this section can use. */
type Count = AnnualRow & { readonly women: number };
const counted = (r: AnnualRow): r is Count => r.women !== null && r.jobs > 0;

/**
 * Total nonfarm and the 11 supersectors (the only level that sums to it), and the 82 industries
 * that partition it in BASE and the latest year.
 */
export async function loadWomen(): Promise<Women> {
  const rows = await loadAnnual();
  const latest = Math.max(...rows.map((r) => r.year));
  const detail = rows.filter((r) => r.partition && (r.year === BASE || r.year === latest));
  const pairs = [...new Set(detail.map((r) => r.code))].flatMap((code) => {
    const [from, to] = [BASE, latest].map((y) =>
      detail.find((r) => r.code === code && r.year === y),
    );
    return from !== undefined && to !== undefined && counted(from) && counted(to)
      ? [{ from, to }]
      : [];
  });
  const sum = (f: (p: (typeof pairs)[number]) => number) => pairs.reduce((a, p) => a + f(p), 0);
  return {
    lines: buildLines(rows.filter((r) => r.level === 0 || r.level === 2).filter(counted)),
    check: {
      year: latest,
      industries: pairs.length,
      missing: new Set(detail.map((r) => r.code)).size - pairs.length,
      actual: sum((p) => p.to.women) / sum((p) => p.to.jobs),
      mixOnly: sum((p) => (p.to.jobs * p.from.women) / p.from.jobs) / sum((p) => p.to.jobs),
      withinOnly: sum((p) => (p.from.jobs * p.to.women) / p.to.jobs) / sum((p) => p.from.jobs),
      start: sum((p) => p.from.women) / sum((p) => p.from.jobs),
    },
  };
}
