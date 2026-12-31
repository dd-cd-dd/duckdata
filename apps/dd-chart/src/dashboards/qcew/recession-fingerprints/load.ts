import { SECTORS, loadQuarterly } from "../data";
import { formatQuarter, formatYears } from "../format";

/** Changes that are bookkeeping, not jobs, left undrawn: a sector's quarters, and why. */
const ARTIFACTS = [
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

/** Why a sector's change in a quarter is not drawn, where it is an artifact. */
export const artifact = (code: string, quarter: number): string | undefined =>
  ARTIFACTS.find((a) => a.codes.includes(code) && a.quarters.includes(formatQuarter(quarter)))?.why;

export interface Sector {
  readonly code: string;
  readonly label: string;
  readonly name: string;
  /** Average jobs over the three months of each quarter. */
  readonly jobs: ReadonlyMap<number, number>;
  /** Per column, the change from the same quarter a year before; none for an artifact. */
  readonly change: readonly (number | undefined)[];
}

export interface Fingerprints {
  /** The columns, as quarters since Q1 of year 0: every quarter with one a year before it. */
  readonly quarters: readonly number[];
  readonly preliminary: ReadonlySet<number>;
  /** Sectors, hardest hit in downturns first. */
  readonly sectors: readonly Sector[];
  /** All private employers, read from its own row. */
  readonly total: Sector;
  /** Runs of columns, inclusive: two quarters or more with fewer private jobs than a year before. */
  readonly downturns: readonly {
    readonly from: number;
    readonly to: number;
    readonly label: string;
  }[];
}

/** How many of the changes drawn are falls: "7 of 19". */
export function shrinking(changes: readonly (number | undefined)[]) {
  const drawn = changes.filter((c) => c !== undefined);
  const shrank = drawn.filter((c) => c < 0).length;
  return { shrank, text: `${String(shrank)} of ${String(drawn.length)}` };
}

/** The private total and private sectors of the shared quarterly read, quarter on quarter. */
export async function loadFingerprints(): Promise<Fingerprints> {
  const rows = (await loadQuarterly()).filter(
    (r) => r.ownership === "private" && r.level !== "naics4",
  );
  const quarters = [...new Set(rows.map((r) => r.quarter))].toSorted((a, b) => a - b).slice(4);

  const sector = (code: string, label: string, name: string): Sector => {
    const jobs = new Map(
      rows
        .filter((r) => r.code === code)
        .map((r) => [r.quarter, (r.jobs[0] + r.jobs[1] + r.jobs[2]) / 3]),
    );
    const change = quarters.map((q) => {
      const [now, before] = [jobs.get(q), jobs.get(q - 4)];
      return now === undefined || before === undefined || artifact(code, q) !== undefined
        ? undefined
        : now / before - 1;
    });
    return { code, label, name, jobs, change };
  };

  const total = sector("10", "All private", "All private employers");
  const runs: { from: number; to: number }[] = [];
  total.change.forEach((c, i) => {
    if (c === undefined || c >= 0) return;
    const last = runs.at(-1);
    if (last?.to === i - 1) last.to = i;
    else runs.push({ from: i, to: i });
  });
  const downturns = runs.filter((d) => d.to > d.from);

  /** A sector's mean change over the downturns. */
  const hit = ({ change }: Sector) => {
    const down = downturns
      .flatMap((d) => change.slice(d.from, d.to + 1))
      .filter((c) => c !== undefined);
    return down.reduce((a, c) => a + c, 0) / down.length;
  };
  const names = new Map(rows.filter((r) => r.level === "sector").map((r) => [r.code, r.name]));
  const year = (i: number) => Math.floor((quarters[i] ?? 0) / 4);
  return {
    quarters,
    preliminary: new Set(rows.filter((r) => r.preliminary).map((r) => r.quarter)),
    sectors: [...names]
      .map(([code, name]) => sector(code, SECTORS[code] ?? name, name))
      .toSorted((a, b) => hit(a) - hit(b)),
    total,
    downturns: downturns.map((d) => ({ ...d, label: formatYears(year(d.from), year(d.to)) })),
  };
}
