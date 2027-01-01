import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { GROUPS, SECTORS, loadYear } from "../data";

/** One major group's part of one industry. */
export interface Cell {
  /** Fraction of the industry's jobs. */
  readonly share: number;
  readonly jobs: number;
  /** The group's largest detailed occupation in the industry, "" if none was published. */
  readonly top: string;
  readonly top_jobs: number;
}

export interface Industry {
  /** NAICS code: "62" for a sector, "621000" or "621100" below it. */
  readonly code: string;
  /** BLS's name, its "(OEWS Designation)" dropped. */
  readonly name: string;
  /** The row label. */
  readonly short: string;
  readonly jobs: number;
  /** By group code; a share BLS did not publish is missing. */
  readonly cells: ReadonlyMap<string, Cell>;
}

export interface Sector extends Industry {
  /** The industries that make up the sector; empty when that is the sector itself. */
  readonly parts: readonly Industry[];
}

export interface Group {
  /** The SOC major group's two digits: "43". */
  readonly code: string;
  readonly short: string;
  /** At least EVERYWHERE of every sector: drawn apart, at the right. */
  readonly everywhere: boolean;
}

export const EVERYWHERE = 0.025;

/**
 * Seriated: the cells holding most of each row's jobs run down the diagonal, except that the
 * groups found everywhere come last.
 */
export interface Matrix {
  readonly sectors: readonly Sector[];
  readonly groups: readonly Group[];
}

/** What an industry's row label leaves out: the clauses that only qualify its name. */
const QUALIFIERS =
  / \([^)]*\)|,? excluding .*|,? and (?:Related|Allied) .*|(?: Products?)? Manufacturing$| Industries$/g;

const sum = (values: readonly number[]): number => values.reduce((a, v) => a + v, 0);
const mean = (values: readonly number[], weights: readonly number[]): number =>
  sum(values.map((v, i) => v * (weights[i] ?? 0))) / (sum(weights) || 1);

/**
 * A score per group (column), from each sector's shares (rows): the first axis of a correspondence
 * analysis, found by reciprocal averaging. A sector's score is the mean of its groups' and a
 * group's that of its sectors', so sectors built on the same groups sit together, beside them.
 */
function seriate(sectors: readonly (readonly number[])[]): number[] {
  const groups = (sectors[0] ?? []).map((_, j) => sectors.map((shares) => shares[j] ?? 0));
  const weights = groups.map(sum);
  let scores = groups.map((_, j) => j);
  for (let step = 0; step < 200; step++) {
    const rows = sectors.map((shares) => mean(scores, shares));
    const next = groups.map((shares) => mean(rows, shares));
    // Centred and scaled, or every score would shrink to the same value.
    const centre = mean(next, weights);
    const variance = next.map((v) => (v - centre) ** 2);
    const spread = Math.sqrt(mean(variance, weights)) || 1;
    scores = next.map((v) => (v - centre) / spread);
  }
  // The axis has no sign of its own: turn it so the most single-minded sector comes first.
  const [first = []] = sectors.toSorted((a, b) => Math.max(...b) - Math.max(...a));
  return mean(scores, first) > 0 ? scores.map((v) => -v) : scores;
}

/** The latest May's staffing pattern of every sector and of the industries that make it up. */
export async function loadMatrix(): Promise<Matrix> {
  const year = await loadYear();
  const rows = await fetched<{
    sector: Utf8;
    level: Utf8;
    code: Utf8;
    name: Utf8;
    grp: Utf8;
    share: Float64;
    jobs: Float64;
    top: Utf8;
    top_jobs: Float64;
  }>(
    `select sector_code as sector, industry_level as level, naics_code as code, industry_name as name,
  left(occupation_code, 2) as grp,
  max(pct_of_industry_employment) filter (where occupation_group <> 'detailed') / 100 as share,
  max(employment) filter (where occupation_group <> 'detailed')::double as jobs,
  coalesce(arg_max(occupation_name, employment) filter (where occupation_group = 'detailed'), '') as top,
  coalesce(max(employment) filter (where occupation_group = 'detailed'), 0)::double as top_jobs
from lake.data.bls.oews.national_industry
where year = ${String(year)} and industry_level in ('sector', 'naics3', 'naics4')
  and occupation_group in ('total', 'major', 'detailed')
group by all
having share is not null`,
    { by: "year", values: [year] },
  );

  const cells = new Map<string, Map<string, Cell>>();
  const industries: (Industry & { readonly sector: string; readonly level: string })[] = [];
  for (const { sector, level, code, name, grp, ...cell } of rows) {
    const own = cells.get(code) ?? new Map<string, Cell>();
    cells.set(code, own.set(grp, cell));
    // Group 00 is all occupations.
    if (grp === "00")
      industries.push({
        sector,
        level,
        code,
        name: name.replace(" (OEWS Designation)", ""),
        short: SECTORS.get(code) ?? name.replace(QUALIFIERS, ""),
        jobs: cell.jobs,
        cells: own,
      });
  }

  const codes = [...new Set(rows.map((r) => r.grp))].filter((g) => g !== "00").toSorted();
  const shares = (i: Industry) => codes.map((g) => i.cells.get(g)?.share ?? 0);
  const sectors = industries.filter((i) => i.level === "sector");
  const scores = seriate(sectors.map(shares));
  const byScore = (a: Industry, b: Industry) => mean(scores, shares(a)) - mean(scores, shares(b));
  return {
    sectors: sectors.toSorted(byScore).map((s): Sector => {
      const within = industries.filter((i) => i.sector === s.code);
      // BLS leaves some four-digit industries out of a few sectors, but no three-digit ones.
      const fine = within.filter((i) => i.level === "naics4");
      const whole = sum(fine.map((i) => i.jobs)) > 0.99 * s.jobs;
      const parts = whole ? fine : within.filter((i) => i.level === "naics3");
      return { ...s, parts: parts.length > 1 ? parts.toSorted(byScore) : [] };
    }),
    groups: codes
      .map((code, j) => ({
        code,
        short: GROUPS.get(code) ?? code,
        everywhere: sectors.every((s) => (s.cells.get(code)?.share ?? 0) >= EVERYWHERE),
        score: scores[j] ?? 0,
      }))
      .toSorted((a, b) => Number(a.everywhere) - Number(b.everywhere) || a.score - b.score),
  };
}
