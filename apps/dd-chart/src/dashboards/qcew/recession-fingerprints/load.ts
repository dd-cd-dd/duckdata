import { SECTORS, loadQuarterly } from "../data";
import { formatQuarter, formatYears } from "../format";

/** Changes that are bookkeeping, not jobs, left undrawn: a sector's quarters, and why. */
export const ARTIFACTS: readonly {
  readonly codes: readonly string[];
  readonly quarters: readonly string[];
  readonly why: string;
}[] = [
  {
    codes: ["55"],
    quarters: ["1991 Q1", "1991 Q2", "1991 Q3", "1991 Q4"],
    why: "1990 is reconstructed from SIC codes, and Management of companies jumps 25% out of it.",
  },
  {
    codes: ["52"],
    quarters: ["1997 Q2", "1998 Q2"],
    why: "Finance and insurance jobs for May and June 1997 are published 700,000 above the months around them.",
  },
  {
    codes: ["81", "62"],
    quarters: ["2013 Q1", "2013 Q2", "2013 Q3", "2013 Q4"],
    why: "In 2013 about 500,000 household employees were moved from Other services to Health care and social assistance.",
  },
];

export interface Sector {
  readonly code: string;
  readonly label: string;
  readonly name: string;
  /** Per column, average jobs over the quarter's three months and the same quarter a year before. */
  readonly jobs: readonly (readonly [now: number, before: number] | undefined)[];
  /** Per column, the change from the same quarter a year before; none for an artifact. */
  readonly change: readonly (number | undefined)[];
  /** Per column, why the change is not drawn, where it is an artifact. */
  readonly artifact: readonly (string | undefined)[];
  /** Mean change over the columns in which private jobs fell: the row order, most hurt first. */
  readonly inDownturns: number;
  readonly shrinking: number;
  readonly measured: number;
}

/** A run of columns, inclusive. */
export interface Run {
  readonly from: number;
  readonly to: number;
  readonly label: string;
}

export interface Fingerprints {
  /** The columns, as quarters since Q1 of year 0: every quarter with one a year before it. */
  readonly quarters: readonly number[];
  /** The first preliminary column; quarters.length when none is. */
  readonly preliminary: number;
  /** Sectors, hardest hit in downturns first. */
  readonly sectors: readonly Sector[];
  /** All private employers, read from its own row. */
  readonly total: Sector;
  /** Per column, how many sectors had fewer jobs than a year before, of how many measured. */
  readonly breadth: readonly { readonly shrank: number; readonly of: number }[];
  /** Runs of two quarters or more in which private jobs were below the same quarter a year before. */
  readonly downturns: readonly Run[];
  /**
   * When private jobs are growing now yet a third of sectors or more shrink: the run of growing
   * quarters, ending with the latest, with at least as many shrinking, and the last growing quarter
   * before it that had as many (undefined if none).
   */
  readonly split: { readonly run: Run; readonly since: number | undefined } | undefined;
}

/** The private total and private sectors of the shared quarterly read, quarter on quarter. */
export async function loadFingerprints(): Promise<Fingerprints> {
  const rows = (await loadQuarterly()).filter(
    (r) => r.ownership === "private" && (r.level === "ownership_total" || r.level === "sector"),
  );
  const start = Math.min(...rows.map((r) => r.quarter));
  const end = Math.max(...rows.map((r) => r.quarter));
  // Columns start a year in, so every one has a year-earlier quarter to compare with.
  const quarters = Array.from({ length: end - start - 3 }, (_, i) => start + 4 + i);
  const byCode = new Map<string, { name: string; jobs: Map<number, number> }>();
  let preliminary = quarters.length;
  for (const r of rows) {
    const code = r.level === "ownership_total" ? "private" : r.code;
    const own = byCode.get(code) ?? { name: r.name, jobs: new Map<number, number>() };
    byCode.set(code, own);
    own.jobs.set(r.quarter, (r.jobs[0] + r.jobs[1] + r.jobs[2]) / 3);
    if (r.preliminary) preliminary = Math.min(preliminary, Math.max(0, r.quarter - start - 4));
  }

  const series = (code: string, own: ReadonlyMap<number, number>) => {
    const jobs = quarters.map((q): readonly [number, number] | undefined => {
      const [now, before] = [own.get(q), own.get(q - 4)];
      return now === undefined || before === undefined || before <= 0 ? undefined : [now, before];
    });
    const artifact = quarters.map(
      (q) =>
        ARTIFACTS.find((a) => a.codes.includes(code) && a.quarters.includes(formatQuarter(q)))?.why,
    );
    const change = jobs.map((pair, i) =>
      pair === undefined || artifact[i] !== undefined ? undefined : pair[0] / pair[1] - 1,
    );
    return { jobs, change, artifact };
  };

  const privateJobs = byCode.get("private")?.jobs;
  if (privateJobs === undefined) throw new Error("national_quarterly has no private total");
  const falling = series("private", privateJobs).change.map((c) => c !== undefined && c < 0);

  const sector = (code: string, name: string, own: ReadonlyMap<number, number>): Sector => {
    const { jobs, change, artifact } = series(code, own);
    const measured = change.filter((c) => c !== undefined);
    const down = change.flatMap((c, i) => (c !== undefined && falling[i] === true ? [c] : []));
    return {
      code,
      label: SECTORS[code] ?? name,
      name,
      jobs,
      change,
      artifact,
      inDownturns: down.reduce((a, c) => a + c, 0) / Math.max(1, down.length),
      shrinking: measured.filter((c) => c < 0).length,
      measured: measured.length,
    };
  };
  const sectors = [...byCode]
    .filter(([code]) => code !== "private")
    .map(([code, own]) => sector(code, own.name, own.jobs))
    .toSorted((a, b) => a.inDownturns - b.inDownturns);
  const total = {
    ...sector("private", "", privateJobs),
    label: "All private",
    name: "All private employers",
  };

  const breadth = quarters.map((_, i) => {
    const measured = sectors.flatMap((s) => {
      const c = s.change[i];
      return c === undefined ? [] : [c];
    });
    return { shrank: measured.filter((c) => c < 0).length, of: measured.length };
  });

  const runs: { from: number; to: number }[] = [];
  falling.forEach((down, i) => {
    const last = runs.at(-1);
    if (!down) return;
    if (last?.to === i - 1) last.to = i;
    else runs.push({ from: i, to: i });
  });
  const year = (i: number) => Math.floor((quarters[i] ?? 0) / 4);
  const last = quarters.length - 1;
  const now = breadth[last]?.shrank ?? 0;
  const broad = (i: number) => falling[i] === false && (breadth[i]?.shrank ?? 0) >= now;
  let from = last;
  while (from > 0 && broad(from - 1)) from--;
  let since = from - 1;
  while (since >= 0 && !broad(since)) since--;
  return {
    quarters,
    preliminary,
    sectors,
    total,
    breadth,
    split:
      broad(last) && 3 * now >= sectors.length
        ? { run: { from, to: last, label: "now" }, since: since < 0 ? undefined : since }
        : undefined,
    downturns: runs
      .filter((d) => d.to > d.from)
      .map((d) => ({ ...d, label: formatYears(year(d.from), year(d.to)) })),
  };
}
