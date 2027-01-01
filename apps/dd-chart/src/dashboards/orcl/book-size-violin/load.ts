import { lastQuarter, loadFirms, loadReturns, toDate, type Firm } from "../data";

/** A firm with a return for the quarter: `clients` is the length of its list, 0 for a nil return. */
export type Filer = Firm & { readonly registered: number; readonly clients: number };

/** The firms of one violin. */
export interface Group {
  /** The years of registration, both included: "2017 to 2020", or "2017-20" on a phone. */
  readonly label: string;
  readonly short: string;
  readonly from: number;
  /** Those that named at least one client, shortest list first. */
  readonly naming: readonly Filer[];
  readonly nil: readonly Filer[];
  /** The quartiles of the lists of `naming`. */
  readonly q1: number;
  readonly median: number;
  readonly q3: number;
}

export interface Books {
  /** The latest quarter, as year × 4 + quarter − 1. */
  readonly quarter: number;
  readonly groups: readonly Group[];
  /** Every firm that named clients or filed nil, whatever its group. */
  readonly all: Omit<Group, "label" | "short" | "from">;
}

/** The first year of registration of each group; the last runs to the newest firm. */
const STARTS = [2015, 2017, 2021, 2024] as const;

/** What the marks state of `filers`, which are in order of name. */
function summarise(filers: readonly Filer[]) {
  const naming = filers.filter((f) => f.clients > 0).toSorted((a, b) => a.clients - b.clients);
  /** The length of list a fraction `p` of the way through, between its two nearest. */
  const quantile = (p: number): number => {
    const place = p * (naming.length - 1);
    const below = naming[Math.floor(place)]?.clients ?? 0;
    return below + (place % 1) * ((naming[Math.ceil(place)]?.clients ?? below) - below);
  };
  return {
    naming,
    nil: filers.filter((f) => f.clients === 0),
    q1: quantile(0.25),
    median: quantile(0.5),
    q3: quantile(0.75),
  };
}

export async function loadBooks(): Promise<Books> {
  const [firms, returns] = await Promise.all([loadFirms(), loadReturns()]);
  const quarter = lastQuarter(returns);
  // A firm that shows the quarter twice counts once, by its longer list; a blank return says neither.
  const lists = new Map<string, number>();
  for (const r of returns)
    if (r.quarter === quarter && r.outcome !== "blank")
      lists.set(r.firm, Math.max(lists.get(r.firm) ?? 0, r.clients));
  const filers = [...firms.values()].flatMap((firm): Filer[] => {
    const clients = lists.get(firm.id);
    // Only a firm without a page, so without returns, has no day of registration.
    return clients === undefined || firm.registered === undefined
      ? []
      : [{ ...firm, registered: firm.registered, clients }];
  });
  const year = (f: Filer): number => toDate(f.registered).getUTCFullYear();
  const newest = Math.max(...filers.map(year));

  return {
    quarter,
    groups: STARTS.map((from, i): Group => {
      const to = (STARTS[i + 1] ?? newest + 1) - 1;
      return {
        label: `${String(from)} to ${String(to)}`,
        short: `${String(from)}-${String(to % 100)}`,
        from,
        ...summarise(filers.filter((f) => year(f) >= from && year(f) <= to)),
      };
    }),
    all: summarise(filers),
  };
}
