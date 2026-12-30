import {
  LAST_QUARTER,
  loadFirms,
  loadReturns,
  once,
  quarterNumber,
  quarterYear,
  toDate,
  type Return,
} from "../data";

/** A firm with a return for the quarter. */
export interface Filer {
  readonly id: string;
  /** Its name on the register today, in full and as every label shortens it. */
  readonly name: string;
  readonly short: string;
  /** The day it registered, in days since 1970-01-01. */
  readonly registered: number;
  /** Client names on its return for the quarter; 0 is a nil return. */
  readonly clients: number;
}

/** The smoothed spread of a group at one point of the log axis. */
export interface Spread {
  /** log10 of a number of clients. */
  readonly at: number;
  /** Firms per tenfold step of list length there. */
  readonly firms: number;
}

/** The firms of one violin, and what its marks state. */
export interface Group {
  readonly key: string;
  /** The years of registration, both included: "2017 to 2020", or "2017-20" under a narrow violin. */
  readonly label: string;
  readonly short: string;
  readonly from: number;
  /** Those that named at least one client, shortest list first. */
  readonly naming: readonly Filer[];
  /** Those that filed nil, by name. */
  readonly nil: readonly Filer[];
  /** The quartiles of the lists of `naming`. */
  readonly q1: number;
  readonly median: number;
  readonly q3: number;
  /** The median over every firm of the group that filed, a nil return being a list of none. */
  readonly medianFiled: number;
  readonly largest: Filer;
  /**
   * The smoothed spread of `naming`, from its shortest list to its longest and no further; the area
   * under it is the number of firms, so four of them drawn on one scale weigh what their groups do.
   */
  readonly spread: readonly Spread[];
}

/** What every firm that named clients has in common, whatever its group. */
export interface Overall {
  readonly naming: number;
  readonly nil: number;
  readonly q1: number;
  readonly median: number;
  readonly q3: number;
  /** The median over every firm that filed, a nil return being a list of none. */
  readonly medianFiled: number;
  /** How many name one client, four or fewer, and twenty or more. */
  readonly one: number;
  readonly upToFour: number;
  readonly twentyPlus: number;
  readonly largest: number;
}

/** A run of years, both included, and the median list over the same quarter of each. */
export interface Span {
  readonly from: number;
  readonly to: number;
  readonly median: number;
}

/** Two checks on what the newest group's short lists mean, and one on the median of all firms. */
export interface Checks {
  /** The quarter of the year they are all read in, 1 to 4: the latest quarter's own. */
  readonly quarter: number;
  /** The lowest and the highest median of all firms naming clients, over that quarter of each year. */
  readonly all: {
    readonly from: number;
    readonly to: number;
    readonly low: number;
    readonly high: number;
  };
  /**
   * Firms that registered in the year of the return or one of the two before: their median in each
   * of the last five years, first year first.
   */
  readonly young: {
    readonly from: number;
    readonly to: number;
    readonly medians: readonly number[];
  };
  /** The firms of the oldest group that filed for the latest quarter: their median early and late. */
  readonly oldest: { readonly label: string; readonly early: Span; readonly late: Span };
}

export interface Books {
  /** The quarter of the returns, as year × 4 + quarter − 1. */
  readonly quarter: number;
  readonly groups: readonly Group[];
  readonly overall: Overall;
  /** Firms whose return for the quarter is blank, neither clients nor nil: in no group. */
  readonly blank: number;
  /**
   * Firms in the groups with a return for a quarter more than one before the quarter they registered
   * in: the day of registration the Registrar holds is not always a firm's first.
   */
  readonly early: number;
  readonly checks: Checks;
}

/** The bandwidth of the smoothing, in log10 units: wide enough that the whole numbers 1, 2 and 3 run together. */
export const BANDWIDTH = 0.18;
const STEPS = 120;

/** The groups by calendar year of registration; the register opened in 2015. */
const GROUPS = [
  { key: "2015", label: "2015 to 2016", short: "2015-16", from: 2015, to: 2016 },
  { key: "2017", label: "2017 to 2020", short: "2017-20", from: 2017, to: 2020 },
  { key: "2021", label: "2021 to 2023", short: "2021-23", from: 2021, to: 2023 },
  {
    key: "2024",
    label: "2024 to 2026",
    short: "2024-26",
    from: 2024,
    to: quarterYear(LAST_QUARTER),
  },
] as const;

/** The value a fraction `p` of the way through `sorted`, between its two nearest: DuckDB's quantile_cont. */
function quantile(sorted: readonly number[], p: number): number {
  const place = p * (sorted.length - 1);
  const below = sorted[Math.floor(place)] ?? Number.NaN;
  return below + (place % 1) * ((sorted[Math.ceil(place)] ?? below) - below);
}
const median = (values: readonly number[]): number =>
  quantile(
    values.toSorted((a, b) => a - b),
    0.5,
  );

/**
 * A Gaussian kernel density of `logs` (log10 of each list, ascending), so that the shape is true on
 * a log axis. No list is shorter than one client, log10 0, so each kernel is reflected there: the
 * half that would fall below one client is folded back above it, and the many firms at one are not
 * smoothed away. The shape is cut at the shortest and the longest list, as the group holds nothing
 * beyond them, and what is left is scaled so that its area is the number of firms. No spread for a
 * group whose lists are all one length.
 */
function spread(logs: readonly number[]): Spread[] {
  const [low = 0, high = 0] = [logs[0], logs.at(-1)];
  if (high <= low) return [];
  const step = (high - low) / STEPS;
  const kernel = (off: number): number => Math.exp(-0.5 * (off / BANDWIDTH) ** 2);
  const raw = Array.from({ length: STEPS + 1 }, (_, i) => {
    const at = low + i * step;
    return logs.reduce((sum, v) => sum + kernel(at - v) + kernel(at + v), 0);
  });
  const kept = raw.reduce(
    (sum, v, i) => sum + (i === 0 ? 0 : ((v + (raw[i - 1] ?? v)) / 2) * step),
    0,
  );
  return raw.map((v, i): Spread => ({ at: low + i * step, firms: (v * logs.length) / kept }));
}

/** The spread of a group at `at`, between its two nearest steps; at its nearest end beyond them. */
export function spreadAt(steps: readonly Spread[], at: number): number {
  const [first, last] = [steps[0], steps.at(-1)];
  if (first === undefined || last === undefined || last.at <= first.at) return 0;
  const place =
    ((Math.min(last.at, Math.max(first.at, at)) - first.at) / (last.at - first.at)) *
    (steps.length - 1);
  const below = steps[Math.floor(place)]?.firms ?? 0;
  return below + (place % 1) * ((steps[Math.ceil(place)]?.firms ?? below) - below);
}

/**
 * What each firm's return for `quarter` says: the length of its list, 0 for nil. A firm that shows
 * the quarter twice counts once, by its longer list; a blank return says neither and is left out.
 */
function lists(returns: readonly Return[], quarter: number): Map<string, number> {
  const found = new Map<string, number>();
  for (const r of returns)
    if (r.quarter === quarter && r.outcome !== "blank")
      found.set(r.firm, Math.max(found.get(r.firm) ?? 0, r.clients));
  return found;
}

/**
 * Every firm with a return for the latest quarter, by the year it registered: 258 firms for 2026 Q3,
 * 188 naming clients and 70 nil, the firms of the treemap before this chart. All of it is counted
 * here from the page's shared returns and firms, the checks of the table's caption included. A firm
 * with a return and no day of registration would fail the read rather than be left out unseen.
 */
export const loadBooks = once(async (): Promise<Books> => {
  const [firms, returns] = await Promise.all([loadFirms(), loadReturns()]);
  const registered = (id: string): number => {
    const day = firms.get(id)?.registered;
    if (day === undefined)
      throw new Error(`No day of registration for the firm ${firms.get(id)?.name ?? id}`);
    return day;
  };
  const year = (id: string): number => toDate(registered(id)).getUTCFullYear();

  const latest = lists(returns, LAST_QUARTER);
  const filers = [...latest].map(([id, clients]): Filer & { readonly year: number } => {
    const firm = firms.get(id);
    return {
      id,
      name: firm?.name ?? id,
      short: firm?.short ?? id,
      registered: registered(id),
      clients,
      year: year(id),
    };
  });
  const stray = filers.find((f) => !GROUPS.some((g) => f.year >= g.from && f.year <= g.to));
  if (stray !== undefined)
    throw new Error(`${stray.name} registered in ${String(stray.year)}, in none of the groups`);

  const groups = GROUPS.map(({ key, label, short, from, to }): Group => {
    const mine = filers.filter((f) => f.year >= from && f.year <= to);
    const naming = mine
      .filter((f) => f.clients > 0)
      .toSorted((a, b) => a.clients - b.clients || a.name.localeCompare(b.name));
    const sizes = naming.map((f) => f.clients);
    const largest = naming.at(-1);
    if (largest === undefined) throw new Error(`No firm registered ${label} named a client`);
    return {
      key,
      label,
      short,
      from,
      naming,
      nil: mine.filter((f) => f.clients === 0).toSorted((a, b) => a.name.localeCompare(b.name)),
      q1: quantile(sizes, 0.25),
      median: quantile(sizes, 0.5),
      q3: quantile(sizes, 0.75),
      medianFiled: median(mine.map((f) => f.clients)),
      largest,
      spread: spread(sizes.map(Math.log10)),
    };
  });

  const sizes = filers
    .map((f) => f.clients)
    .filter((c) => c > 0)
    .toSorted((a, b) => a - b);
  const blank = new Set(
    returns.filter((r) => r.quarter === LAST_QUARTER && !latest.has(r.firm)).map((r) => r.firm),
  ).size;

  // A first return is for the quarter of registration or the one before it. A firm with an older
  // one registered before the day the Registrar holds for it, or has a return under a wrong quarter.
  const first = new Map<string, number>();
  for (const r of returns) first.set(r.firm, Math.min(first.get(r.firm) ?? r.quarter, r.quarter));
  const early = filers.filter((f) => {
    const day = toDate(f.registered);
    const quarter = day.getUTCFullYear() * 4 + Math.floor(day.getUTCMonth() / 3);
    return (first.get(f.id) ?? quarter) < quarter - 1;
  }).length;

  // The same quarter of earlier years, to see whether the newest group's short lists are those of
  // new firms in any year, and how the lists of the oldest group's survivors have moved.
  const lastYear = quarterYear(LAST_QUARTER);
  const quarter = quarterNumber(LAST_QUARTER);
  const named = (y: number, keep: (firm: string) => boolean): number[] =>
    [...lists(returns, y * 4 + quarter - 1)]
      .filter(([firm, clients]) => clients > 0 && keep(firm))
      .map(([, clients]) => clients);
  const years = (from: number, to: number): number[] =>
    Array.from({ length: to - from + 1 }, (_, i) => from + i);
  const [oldest] = groups;
  if (oldest === undefined) throw new Error("No groups");
  const survivors = new Set([...oldest.naming, ...oldest.nil].map((f) => f.id));
  const span = (from: number, to: number): Span => ({
    from,
    to,
    median: median(years(from, to).flatMap((y) => named(y, (firm) => survivors.has(firm)))),
  });
  const every = years(oldest.from + 1, lastYear).map((y) => median(named(y, () => true)));

  return {
    quarter: LAST_QUARTER,
    groups,
    overall: {
      naming: sizes.length,
      nil: filers.length - sizes.length,
      q1: quantile(sizes, 0.25),
      median: quantile(sizes, 0.5),
      q3: quantile(sizes, 0.75),
      medianFiled: median(filers.map((f) => f.clients)),
      one: sizes.filter((c) => c === 1).length,
      upToFour: sizes.filter((c) => c <= 4).length,
      twentyPlus: sizes.filter((c) => c >= 20).length,
      largest: sizes.at(-1) ?? 1,
    },
    blank,
    early,
    checks: {
      quarter,
      all: {
        from: oldest.from + 1,
        to: lastYear,
        low: Math.min(...every),
        high: Math.max(...every),
      },
      young: {
        from: lastYear - 4,
        to: lastYear,
        medians: years(lastYear - 4, lastYear).map((y) =>
          median(named(y, (firm) => year(firm) >= y - 2)),
        ),
      },
      oldest: {
        label: oldest.label,
        early: span(oldest.from + 1, oldest.from + 3),
        late: span(lastYear - 2, lastYear),
      },
    },
  };
});
