import type { Bool, Float64, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { GROUPS, SECTORS, YEAR } from "../data";

/**
 * What one industry's row shows in one major group's column: its share of the industry's jobs, a
 * share BLS withheld, or nothing, when BLS published no row for the pair.
 */
export type Cell =
  | {
      readonly kind: "share";
      /** Fraction of the industry's jobs. */
      readonly share: number;
      readonly jobs: number;
      /** The group's largest detailed occupation in the industry, if any was published. */
      readonly top: { readonly name: string; readonly jobs: number } | undefined;
    }
  | { readonly kind: "withheld" }
  | { readonly kind: "none" };

export interface Industry {
  /** NAICS code: "62" for a sector, "621000" or "621100" below it. */
  readonly code: string;
  /** BLS's name, its "(OEWS Designation)" dropped. */
  readonly name: string;
  /** The row label. */
  readonly short: string;
  readonly jobs: number;
  /** One cell per group, in Matrix.groups' order (code order until seriated). */
  readonly cells: readonly Cell[];
  /** Position on the seriation axis: rows and columns are sorted by it. */
  readonly score: number;
}

export interface Sector extends Industry {
  /**
   * The industries that make up the sector, at the finest NAICS level whose industries add up to
   * all of its jobs (naics4 where that is published in full, else naics3); empty when that is the
   * sector itself.
   */
  readonly parts: readonly Industry[];
}

export interface Group {
  /** The SOC major group's two digits: "43". */
  readonly code: string;
  readonly name: string;
  readonly short: string;
  readonly score: number;
  /** Its smallest share of any sector's jobs: 0 where some sector has none of it. */
  readonly floor: number;
  /** A sizeable part of every sector (EVERYWHERE): drawn apart, at the right. */
  readonly everywhere: boolean;
}

/** A group whose share of every sector's jobs rounds to at least 3% is part of every sector. */
export const EVERYWHERE = 0.025;

export interface Matrix {
  /**
   * Seriated: the cells holding most of each row's jobs run down the diagonal, except that the
   * groups found everywhere come last.
   */
  readonly sectors: readonly Sector[];
  readonly groups: readonly Group[];
}

/** Sector 99's BLS name is a sentence; this is what it means. */
const GOVERNMENT =
  "Government: federal, state and local, except public schools, public hospitals and the Postal Service";

/** An industry's row label: its name without the clauses that only qualify it. */
const shortIndustry = (name: string): string =>
  name
    .replace(/ \(OEWS Designation\)$/, "")
    .replace(/ \((?:except|excluding) [^)]*\)/, "")
    .replace(/,? excluding .*$/, "")
    .replace(/,? and Related (?:Activities|Services|Industries)$/, "")
    .replace(/ Industries$/, "");

/**
 * The seriation axis: the first axis of a correspondence analysis of the sector-by-group shares,
 * found by reciprocal averaging. Each sector sits at the share-weighted mean of its groups and
 * each group at the job-weighted mean of its sectors, so sectors built on the same groups sit
 * together and each group sits beside the sectors it is most of. Returns group scores; a row's
 * score is its share-weighted mean of them, which also places industries the analysis never saw.
 */
function seriate(shares: readonly (readonly number[])[], groups: number): number[] {
  const rowTotal = shares.map((row) => row.reduce((a, b) => a + b, 0));
  const colTotal = Array.from({ length: groups }, (_, j) =>
    shares.reduce((a, row) => a + (row[j] ?? 0), 0),
  );
  const all = colTotal.reduce((a, b) => a + b, 0);
  /** Centred and scaled to unit variance under the column weights, so the trivial axis drops out. */
  const standardise = (x: readonly number[]): number[] => {
    const mean = x.reduce((a, v, j) => a + v * (colTotal[j] ?? 0), 0) / all;
    const sd = Math.sqrt(x.reduce((a, v, j) => a + (v - mean) ** 2 * (colTotal[j] ?? 0), 0) / all);
    return x.map((v) => (v - mean) / (sd > 0 ? sd : 1));
  };
  let x = standardise(Array.from({ length: groups }, (_, j) => j));
  for (let step = 0; step < 200; step++) {
    const y = shares.map(
      (row, i) =>
        row.reduce((a, p, j) => a + p * (x[j] ?? 0), 0) / Math.max(rowTotal[i] ?? 0, 1e-9),
    );
    const next = standardise(
      colTotal.map(
        (c, j) =>
          shares.reduce((a, row, i) => a + (row[j] ?? 0) * (y[i] ?? 0), 0) / Math.max(c, 1e-9),
      ),
    );
    const moved = next.reduce((a, v, j) => Math.max(a, Math.abs(v - (x[j] ?? 0))), 0);
    x = next;
    if (moved < 1e-9) break;
  }
  return x;
}

const shareOf = (cell: Cell | undefined): number => (cell?.kind === "share" ? cell.share : 0);
const placed = (cells: readonly Cell[], scores: readonly number[]): number =>
  cells.reduce((a, c, j) => a + shareOf(c) * (scores[j] ?? 0), 0) /
  (cells.reduce((a, c) => a + shareOf(c), 0) || 1);

/**
 * May YEAR's staffing pattern of every sector and of the industries that make it up: each major
 * occupation group's share of the industry's jobs, and the group's largest detailed occupation
 * there. One year's file of national_industry, nine of its columns; the detailed rows are reduced
 * to one per cell in SQL.
 */
export async function loadMatrix(): Promise<Matrix> {
  const rows = await query<{
    sector: Utf8;
    code: Utf8;
    name: Utf8;
    level: Utf8;
    grp: Utf8;
    grp_name: Utf8;
    withheld: Bool;
    share: Float64;
    jobs: Float64;
    top_name: Utf8;
    top_jobs: Float64;
  }>(
    `with r as (
  select sector_code, naics_code, industry_name, industry_level, occupation_code, occupation_name,
    occupation_group, employment, pct_of_industry_employment
  from lake.data.bls.oews.national_industry
  where year = ${String(YEAR)} and industry_level in ('sector', 'naics3', 'naics4')
    and occupation_group in ('total', 'major', 'detailed')
), top as (
  select naics_code, left(occupation_code, 2) as grp, arg_max(occupation_name, employment) as top_name,
    max(employment) as top_jobs
  from r where occupation_group = 'detailed' and employment is not null
  group by all
)
select r.sector_code as sector, r.naics_code as code, r.industry_name as name, r.industry_level as level,
  left(r.occupation_code, 2) as grp, r.occupation_name as grp_name,
  r.pct_of_industry_employment is null as withheld,
  coalesce(r.pct_of_industry_employment / 100, 0) as share, coalesce(r.employment, 0)::double as jobs,
  coalesce(top.top_name, '') as top_name, coalesce(top.top_jobs, 0)::double as top_jobs
from r left join top on top.naics_code = r.naics_code and top.grp = left(r.occupation_code, 2)
where r.occupation_group = 'major' or (r.occupation_group = 'total' and r.occupation_code = '00-0000')`,
  );

  const codes = [...new Set(rows.filter((r) => r.grp !== "00").map((r) => r.grp))].toSorted();
  const groupNames = new Map(
    rows.filter((r) => r.grp !== "00").map((r) => [r.grp, r.grp_name.replace(/ Occupations$/, "")]),
  );
  // One entry per industry: its jobs, level, sector and cells by group code.
  const byCode = new Map<
    string,
    { sector: string; level: string; name: string; jobs: number; cells: Map<string, Cell> }
  >();
  for (const r of rows) {
    const entry = byCode.get(r.code) ?? {
      sector: r.sector,
      level: r.level,
      name: r.name.replace(/ \(OEWS Designation\)$/, ""),
      jobs: 0,
      cells: new Map<string, Cell>(),
    };
    byCode.set(r.code, entry);
    if (r.grp === "00") entry.jobs = r.jobs;
    else
      entry.cells.set(
        r.grp,
        r.withheld
          ? { kind: "withheld" }
          : {
              kind: "share",
              share: r.share,
              jobs: r.jobs,
              top: r.top_name === "" ? undefined : { name: r.top_name, jobs: r.top_jobs },
            },
      );
  }
  const cellsOf = (cells: ReadonlyMap<string, Cell>): Cell[] =>
    codes.map((g) => cells.get(g) ?? { kind: "none" });
  const entries = [...byCode.entries()];
  const sectorEntries = entries.filter(([, e]) => e.level === "sector");
  if (sectorEntries.length === 0)
    throw new Error(`national_industry has no May ${String(YEAR)} sector rows`);

  const scores = seriate(
    sectorEntries.map(([, e]) => cellsOf(e.cells).map(shareOf)),
    codes.length,
  );
  const industry = (code: string, e: (typeof entries)[number][1]): Industry => {
    const cells = cellsOf(e.cells);
    return {
      code,
      name: e.name,
      short:
        e.level === "sector" ? (SECTORS.get(code) ?? shortIndustry(e.name)) : shortIndustry(e.name),
      jobs: e.jobs,
      cells,
      score: placed(cells, scores),
    };
  };

  let sectors: Sector[] = sectorEntries.map(([code, e]): Sector => {
    const level = (name: string) =>
      entries.filter(([, p]) => p.sector === code && p.level === name);
    const fine = level("naics4");
    // naics4 rounds each industry to 10 jobs; anything more missing means industries left out.
    const whole = (parts: typeof entries) =>
      Math.abs(parts.reduce((a, [, p]) => a + p.jobs, 0) - e.jobs) <= 10 * parts.length;
    const parts = (whole(fine) ? fine : level("naics3")).map(([c, p]) => industry(c, p));
    const self = industry(code, e);
    return {
      ...self,
      name: code === "99" ? GOVERNMENT : self.name,
      parts: parts.length > 1 ? parts : [],
    };
  });

  // The axis has no sign of its own: turn it so the most single-minded sector comes first.
  const peak = (s: Sector) => Math.max(...s.cells.map(shareOf));
  const first = sectors.reduce((a, b) => (peak(b) > peak(a) ? b : a));
  const sign = first.score > 0 ? -1 : 1;
  const flip = <T extends { readonly score: number }>(t: T): T => ({ ...t, score: sign * t.score });
  sectors = sectors
    .map((s) => ({ ...flip(s), parts: s.parts.map(flip).toSorted((a, b) => a.score - b.score) }))
    .toSorted((a, b) => a.score - b.score);
  const groups = codes
    .map((code, j): Group => {
      const floor = Math.min(...sectors.map((s) => shareOf(s.cells[j])));
      return {
        code,
        name: groupNames.get(code) ?? code,
        short: GROUPS.get(code) ?? groupNames.get(code) ?? code,
        score: sign * (scores[j] ?? 0),
        floor,
        everywhere: floor >= EVERYWHERE,
      };
    })
    .toSorted((a, b) => Number(a.everywhere) - Number(b.everywhere) || a.score - b.score);
  // Reorder every row's cells to the seriated columns.
  const order = groups.map((g) => codes.indexOf(g.code));
  const reorder = <T extends Industry>(t: T): T => ({
    ...t,
    cells: order.map((j) => t.cells[j] ?? { kind: "none" }),
  });
  return {
    sectors: sectors.map((s) => ({ ...reorder(s), parts: s.parts.map(reorder) })),
    groups,
  };
}
