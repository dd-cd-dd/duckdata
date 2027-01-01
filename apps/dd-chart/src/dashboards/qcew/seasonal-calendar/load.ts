import { change } from "../../../palette";
import { NAICS_2022, SECTORS, loadQuarterly } from "../data";
import { MONTHS, formatPercent, formatYears } from "../format";

export const QUARTERS = ["Q1", "Q2", "Q3", "Q4"] as const;

/** One private four-digit industry's year. Every index is a departure from trend: 0.05 is 5% above. */
export interface Industry {
  readonly code: string;
  readonly name: string;
  readonly sector: string;
  /** Average monthly jobs over the whole window. */
  readonly jobs: number;
  /** Jobs by calendar month. */
  readonly months: readonly number[];
  /** Pay per job by quarter. */
  readonly quarters: readonly number[];
  /** The largest departure from trend in any month, and its name: "Dips in July". */
  readonly reach: number;
  readonly season: string;
}

/** A sector's (or all private industries') pay per job by quarter. */
export interface Sector {
  readonly code: string;
  readonly name: string;
  readonly quarters: readonly number[];
  readonly season: string;
  /** Its industries with the biggest pay swings, biggest first. */
  readonly widest: readonly Industry[];
}

export interface Group<T> {
  readonly label: string;
  readonly rows: readonly T[];
}

export interface Calendar {
  /** The years averaged: "2022–25". */
  readonly years: string;
  /** How many industries there are, and how many reach SEASONAL. */
  readonly total: number;
  readonly listed: number;
  /** The listed industries, grouped by their most extreme month. */
  readonly jobs: readonly Group<Industry>[];
  /** All private industries first, then the sectors grouped by their highest-paid quarter. */
  readonly pay: readonly Group<Sector>[];
}

/** An industry is seasonal when some month sits at least this far off its trend. */
export const SEASONAL = 0.05;

/** Bin edges of the colour key: each doubles, from SEASONAL, so every coloured month is seasonal. */
export const EDGES = [SEASONAL, 0.1, 0.2] as const;

/** Blue below the trend, green above, near white within SEASONAL of it. */
export function fill(off: number): string {
  const step = EDGES.filter((edge) => Math.abs(off) >= edge).length;
  return change((1.5 * Math.sign(off) * step) / EDGES.length);
}

const mean = (values: readonly number[]) => values.reduce((a, b) => a + b, 0) / values.length;
const swing = (values: readonly number[]) => Math.max(...values) - Math.min(...values);

/**
 * Each month's or quarter's usual departure from trend, for a series that starts in January or Q1.
 * The trend is the centred average of a year (2 × `period`), not the calendar year's mean, so an
 * industry growing through the year does not read as busiest in December.
 */
function seasonal(values: readonly number[], period: number): number[] {
  const half = period / 2;
  const ratios = values.slice(half, -half).map((v, i) => {
    const [before, after] = [values.slice(i, i + period), values.slice(i + 1, i + period + 1)];
    return v / mean([mean(before), mean(after)]);
  });
  return Array.from(
    { length: period },
    (_, slot) => mean(ratios.filter((_, i) => (i + half) % period === slot)) - 1,
  );
}

/**
 * Monthly jobs without reclassifications, which QCEW makes each January: a turn of the year far
 * from the industry's quietest one is a break, and the later years are levelled to the earlier.
 */
function levelled(jobs: readonly number[]): number[] {
  const turns = jobs.flatMap((v, i) =>
    i > 0 && i % 12 === 0 ? [Math.log(v / (jobs[i - 1] ?? v))] : [],
  );
  const usual = turns.reduce((a, b) => (Math.abs(b) < Math.abs(a) ? b : a));
  const breaks = turns.map((turn) => (Math.abs(turn - usual) > 0.2 ? turn - usual : 0));
  return jobs.map(
    (v, i) => v / Math.exp(breaks.slice(0, Math.floor(i / 12)).reduce((a, b) => a + b, 0)),
  );
}

const grouped = <T extends { readonly season: string }>(
  labels: readonly string[],
  rows: readonly T[],
): Group<T>[] =>
  labels
    .map((label) => ({ label, rows: rows.filter((r) => r.season === label) }))
    .filter((g) => g.rows.length > 0);

/** The final quarters from NAICS_2022 on, for each private series that has them all. */
export async function loadCalendar(): Promise<Calendar> {
  const rows = (await loadQuarterly()).filter(
    (r) => r.ownership === "private" && r.quarter >= NAICS_2022 * 4 && !r.preliminary,
  );
  const last = Math.max(...rows.map((r) => r.quarter));
  const series = rows
    .filter((r) => r.quarter === last)
    .map(({ level, code, name }) => {
      const own = rows.filter((r) => r.level === level && r.code === code);
      const pay = own.map((r) => r.wages / mean(r.jobs));
      const jobs = own.flatMap((r) => r.jobs);
      return {
        level,
        code,
        name,
        jobs,
        wages: own.map((r) => r.wages),
        quarters: seasonal(pay, 4),
      };
    })
    .filter(
      (s) =>
        s.wages.length === last - NAICS_2022 * 4 + 1 && [...s.wages, ...s.jobs].every((v) => v > 0),
    );

  const industries: Industry[] = series
    .filter((s) => s.level === "naics4")
    .map(({ code, name, jobs, quarters }) => {
      const months = seasonal(levelled(jobs), 12);
      const sizes = months.map(Math.abs);
      const reach = Math.max(...sizes);
      const at = sizes.indexOf(reach);
      const two = Number(code.slice(0, 2));
      return {
        code,
        // BLS writes the one initialism among the four-digit names as a word.
        name: name.replace(/^Rv /, "RV "),
        // "31-33" spans 31 to 33.
        sector:
          Object.entries(SECTORS).find(([codes]) => {
            const [from = "", to = from] = codes.split("-");
            return two >= Number(from) && two <= Number(to);
          })?.[1] ?? "",
        jobs: mean(jobs),
        months,
        quarters,
        reach,
        season: `${(months[at] ?? 0) > 0 ? "Peaks" : "Dips"} in ${MONTHS[at] ?? ""}`,
      };
    });
  const listed = industries
    .filter((i) => i.reach >= SEASONAL)
    .toSorted((a, b) => b.reach - a.reach);

  const flat = `Within ${formatPercent(SEASONAL)}`;
  const sectors: Sector[] = series
    .filter((s) => s.level !== "naics4")
    .map(({ level, code, name: full, quarters }) => {
      const name = level === "sector" ? (SECTORS[code] ?? full) : "All private industries";
      const within = industries.filter((i) => i.sector === name);
      const peak = QUARTERS[quarters.indexOf(Math.max(...quarters))] ?? "";
      const seasonless = quarters.every((q) => Math.abs(q) < SEASONAL);
      return {
        code,
        name,
        quarters,
        season: level !== "sector" ? "" : seasonless ? flat : `Peaks in ${peak}`,
        // A sector that is one industry has nothing inside it to point to.
        widest:
          within.length < 2
            ? []
            : within.toSorted((a, b) => swing(b.quarters) - swing(a.quarters)).slice(0, 3),
      };
    })
    .toSorted((a, b) => swing(b.quarters) - swing(a.quarters));

  return {
    years: formatYears(NAICS_2022, Math.floor(last / 4)),
    total: industries.length,
    listed: listed.length,
    // Through the year by when the industry is busy: a July dip (the school year) sits with January.
    jobs: grouped(
      MONTHS.flatMap((m, i) => [`Peaks in ${m}`, `Dips in ${MONTHS[(i + 6) % 12] ?? ""}`]),
      listed,
    ),
    pay: grouped(["", ...QUARTERS.map((q) => `Peaks in ${q}`), flat], sectors),
  };
}
