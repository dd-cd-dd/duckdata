import type { Bool, Int32, Utf8 } from "apache-arrow";
import { LAST_QUARTER, NO_DAY, TABLE, daySql, quarterDate, read } from "../data";

/** A firm that filed a return for the quarter. */
export interface Firm {
  readonly id: string;
  /** The name on the register today. */
  readonly name: string;
  /** `registered_since`, in days since 1970-01-01; it can be backdated, or hide a time away. */
  readonly registered: number;
  /** Whether its profile declares a code of conduct today. */
  readonly code: boolean;
  /** Client names on its return for the quarter; 0 is a nil return. */
  readonly clients: number;
}

/** The firms that have ceased and still show returns: what is left to see of those that leave. */
export interface Leavers {
  readonly firms: number;
  /** Those that never named more than one client in a quarter. */
  readonly small: number;
  /** Those of `small` in the newest group by year registered. */
  readonly smallNewest: number;
}

/** The smoothed spread at one point of the log axis. */
export interface Spread {
  /** log10 of a number of clients. */
  readonly at: number;
  /** Firms per tenfold step of list length there. */
  readonly firms: number;
}

/** The firms of one violin, and what its marks state. */
export interface Group {
  readonly key: string;
  readonly label: string;
  /** The label for a narrow band. */
  readonly short: string;
  /** Those naming at least one client, shortest list first. */
  readonly naming: readonly Firm[];
  /** Those that filed nil, by name. */
  readonly nil: readonly Firm[];
  /** The quartiles and the 90th percentile of the lists of `naming`, between the two nearest firms. */
  readonly q1: number;
  readonly median: number;
  readonly q3: number;
  readonly p90: number;
  /** How many name exactly one client. */
  readonly one: number;
  readonly largest: Firm;
  /** The smoothed spread of `naming`, from one client to where it has all but gone past the largest list. */
  readonly spread: readonly Spread[];
}

/** The first year of the newest group by year registered. */
const NEWEST = 2024;

/** The year a firm registered, both ends included, or whether it declares a code of conduct. */
export const GROUPINGS = {
  cohort: {
    label: "year registered",
    /** Before a group's label where it stands alone, as in a tooltip. */
    tip: "Registered ",
    axis: "Year the firm joined the register",
    groups: [
      { key: "2015", label: "2015 to 2016", short: "2015–16", from: 0, to: 2016 },
      { key: "2017", label: "2017 to 2020", short: "2017–20", from: 2017, to: 2020 },
      { key: "2021", label: "2021 to 2023", short: "2021–23", from: 2021, to: NEWEST - 1 },
      { key: "2024", label: "2024 to 2026", short: "2024–26", from: NEWEST, to: 9999 },
    ].map(({ from, to, ...group }) => ({
      ...group,
      has: (firm: Pick<Firm, "code"> & { readonly year: number }) =>
        firm.year >= from && firm.year <= to,
    })),
  },
  code: {
    label: "code of conduct declared",
    tip: "",
    axis: "What the firm's profile says today",
    groups: [
      { key: "code", label: "Declares a code of conduct", short: "Declares a code", code: true },
      { key: "none", label: "Declares no code of conduct", short: "Declares none", code: false },
    ].map(({ code, ...group }) => ({
      ...group,
      has: (firm: Pick<Firm, "code"> & { readonly year: number }) => firm.code === code,
    })),
  },
} as const;
export type Grouping = keyof typeof GROUPINGS;
export const isGrouping = (value: string): value is Grouping => value in GROUPINGS;

export interface Books {
  /** The quarter of the returns, as year × 4 + quarter − 1. */
  readonly quarter: number;
  /** Every firm that filed clients or nil, as one group. */
  readonly all: Group;
  readonly groups: Readonly<Record<Grouping, readonly Group[]>>;
  /** Firms whose return for the quarter is blank, neither clients nor nil: in no group. */
  readonly blank: number;
  readonly leavers: Leavers;
}

/** The value a fraction `p` of the way through `sorted`, between its two nearest: DuckDB's quantile_cont. */
function quantile(sorted: readonly number[], p: number): number {
  const place = p * (sorted.length - 1);
  const below = sorted[Math.floor(place)] ?? Number.NaN;
  return below + (place % 1) * ((sorted[Math.ceil(place)] ?? below) - below);
}

const STEPS = 96;
/** Bandwidths past the longest list at which the shape ends: a kernel is at 1% of its height there. */
const TAIL = 3;
/**
 * A Gaussian kernel density of `logs` (log10 of each list, ascending), so that the shape is true on a
 * log axis: Silverman's bandwidth, mirrored at one client as no list is shorter, and left to die
 * away above the longest, where nothing bounds a list.
 */
function spread(logs: readonly number[]): Spread[] {
  const n = logs.length;
  const mean = logs.reduce((sum, v) => sum + v, 0) / n;
  const sd = Math.sqrt(logs.reduce((sum, v) => sum + (v - mean) ** 2, 0) / Math.max(1, n - 1));
  const middle = (quantile(logs, 0.75) - quantile(logs, 0.25)) / 1.34;
  const h = Math.max(0.05, 0.9 * Math.min(sd, middle > 0 ? middle : sd) * n ** -0.2);
  const top = (logs.at(-1) ?? 0) + TAIL * h;
  return Array.from({ length: STEPS + 1 }, (_, i): Spread => {
    const at = (top * i) / STEPS;
    const weight = logs.reduce(
      (sum, v) => sum + Math.exp(-0.5 * ((at - v) / h) ** 2) + Math.exp(-0.5 * ((at + v) / h) ** 2),
      0,
    );
    return { at, firms: weight / (h * Math.sqrt(2 * Math.PI)) };
  });
}

/** One group of firms, or none where no firm of it names a client: there is then no violin to draw. */
function summarise(
  { key, label, short }: Pick<Group, "key" | "label" | "short">,
  firms: readonly Firm[],
): Group[] {
  const naming = firms.filter((f) => f.clients > 0).toSorted((a, b) => a.clients - b.clients);
  const lists = naming.map((f) => f.clients);
  return naming.slice(-1).map((largest) => ({
    key,
    label,
    short,
    naming,
    nil: firms.filter((f) => f.clients === 0).toSorted((a, b) => a.name.localeCompare(b.name)),
    q1: quantile(lists, 0.25),
    median: quantile(lists, 0.5),
    q3: quantile(lists, 0.75),
    p90: quantile(lists, 0.9),
    one: lists.filter((c) => c === 1).length,
    largest,
    spread: spread(lists.map(Math.log10)),
  }));
}

/**
 * Every firm with a return for the latest quarter of the crawl, with what its profile says of it:
 * 258 firms for July to September 2026, 70 of them nil. A firm that shows the quarter twice counts
 * once, by its longer list, as nothing says which prevails (none does for this quarter). Nil is what
 * the return declares, not a list of no length: a blank return is counted apart and drawn nowhere.
 * Every return hangs on a profile with a date and a code; one that did not would fail the read
 * rather than leave the firm out unseen.
 */
export async function loadBooks(): Promise<Books> {
  const [rows, [leavers]] = await Promise.all([
    read<{
      id: Utf8;
      name: Utf8;
      registered: Int32;
      year: Int32;
      code: Bool;
      clients: Int32;
      nil: Bool;
      profiled: Bool;
    }>(
      `with filed as (
  select registrant_id, any_value(registrant_name) as registrant_name,
    max(clients_named)::int as clients, bool_or(outcome = 'nil') as nil
  from ${TABLE.returns}
  where quarter_start = ${quarterDate(LAST_QUARTER)}
  group by registrant_id
)
select f.registrant_id as id, coalesce(g.registrant_name, f.registrant_name) as name,
  coalesce(${daySql("g.registered_since")}, ${String(NO_DAY)}) as registered,
  coalesce(year(g.registered_since)::int, 0) as year,
  coalesce(g.code_of_conduct_declared, false) as code, f.clients, f.nil,
  g.registered_since is not null and g.code_of_conduct_declared is not null as profiled
from filed as f
left join ${TABLE.registrants} as g using (registrant_id)
order by f.clients, name`,
      "returns for the latest quarter",
    ),
    read<{ firms: Int32; small: Int32; smallNewest: Int32 }>(
      `with largest as (
  select registrant_id, max(clients_named) as clients from ${TABLE.returns} group by registrant_id
)
select count(*)::int as firms, count(*) filter (where l.clients <= 1)::int as small,
  count(*) filter (where l.clients <= 1 and year(g.registered_since) >= ${String(NEWEST)})::int as "smallNewest"
from ${TABLE.registrants} as g
inner join largest as l using (registrant_id)
where g.status = 'ceased'`,
      "returns of firms that have ceased",
    ),
  ]);
  const stray = rows.filter((row) => !row.profiled);
  if (stray.length > 0)
    throw new Error(
      `${String(stray.length)} firms with a return have no registration date or code on a profile, ${stray[0]?.name ?? ""} among them`,
    );
  if (leavers === undefined) throw new Error("No count of the firms that have ceased");
  // Clients or nil: a blank return says neither, so its firm has no place on the chart.
  const firms = rows.filter((row) => row.clients > 0 || row.nil);
  const groups = (grouping: Grouping): Group[] =>
    GROUPINGS[grouping].groups.flatMap((group) => summarise(group, firms.filter(group.has)));
  const [all] = summarise({ key: "all", label: "All firms", short: "All" }, firms);
  if (all === undefined) throw new Error("No firm named a client in the latest quarter");
  return {
    quarter: LAST_QUARTER,
    all,
    groups: { cohort: groups("cohort"), code: groups("code") },
    blank: rows.length - firms.length,
    leavers,
  };
}
