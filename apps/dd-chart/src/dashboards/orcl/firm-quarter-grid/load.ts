import {
  groupBy,
  lastQuarter,
  loadFirms,
  loadReturns,
  once,
  readDay,
  toDate,
  type Firm,
  type Outcome,
  type Return,
} from "../data";

/** The outcomes in the order the strip stacks them, from the axis up. */
export const STACK: readonly Outcome[] = ["clients", "nil", "blank"];

/**
 * The three bands of the grid, by how a firm uses nil. A firm is in the last if more than half of
 * its returns are nil; else in the first if no return after its first is nil; else in the second.
 */
export const BANDS = ["no nil after the first return", "some nil", "more than half nil"] as const;

/** What a firm's page says for one quarter. */
export interface Cell {
  /** Of the return that names more clients, where a firm shows the quarter twice. */
  readonly outcome: Outcome;
  readonly clients: number;
  /** How many returns the firm shows for the quarter. */
  readonly returns: number;
}

/** A firm with a return: one row of the grid. */
export interface Row {
  readonly firm: Firm;
  /** Its place in `BANDS`. */
  readonly band: 0 | 1 | 2;
  /** The quarters of its first and last return. */
  readonly first: number;
  readonly last: number;
  /** Its returns, both of a quarter shown twice, and how many of them are nil. */
  readonly returns: number;
  readonly nil: number;
  /** By quarter; a quarter without a return is absent. */
  readonly cells: ReadonlyMap<number, Cell>;
}

type Counts = Readonly<Record<Outcome, number>>;

export interface Grid {
  /** In the order drawn: by band, then first return, then last return (latest first), then name. */
  readonly rows: readonly Row[];
  /** Each of `BANDS`: the rows above it, its own, and their nil returns. */
  readonly bands: readonly {
    readonly rule: string;
    readonly from: number;
    readonly firms: number;
    readonly nil: number;
  }[];
  /** The first and the last quarter with a return. */
  readonly from: number;
  readonly to: number;
  /** Every quarter between them; one with no return at all was never published. */
  readonly columns: readonly {
    readonly quarter: number;
    readonly counts: Counts;
    readonly total: number;
  }[];
  /** Every return, by what it says. */
  readonly counts: Counts;
  readonly returns: number;
  /** First returns that are nil, and that are for the quarter before the firm registered. */
  readonly first: { readonly nil: number; readonly before: number };
  /** The day the register was read. */
  readonly readOn: number;
}

/** The quarter a day falls in. */
const quarterOfDay = (day: number): number =>
  toDate(day).getUTCFullYear() * 4 + Math.floor(toDate(day).getUTCMonth() / 3);

const tally = (returns: readonly Return[]): Counts => {
  const counts = { clients: 0, nil: 0, blank: 0 };
  for (const r of returns) counts[r.outcome] += 1;
  return counts;
};

/** Every return as a cell of a firm and a quarter. The second return of a quarter shown twice counts too. */
export const loadGrid = once(async (): Promise<Grid> => {
  const [firms, returns] = await Promise.all([loadFirms(), loadReturns()]);

  // Firms arrive by name, which the sort keeps, and a firm's returns by quarter and return number.
  const byFirm = groupBy(returns, (r) => r.firm);
  const first = { nil: 0, before: 0 };
  const rows = [...firms.values()]
    .flatMap((firm): Row[] => {
      const own = byFirm.get(firm.id) ?? [];
      const [opening, ...rest] = own;
      if (opening === undefined) return [];
      if (opening.outcome === "nil") first.nil += 1;
      if (firm.registered !== undefined && opening.quarter === quarterOfDay(firm.registered) - 1)
        first.before += 1;
      const cells = new Map<number, Cell>();
      for (const { quarter, outcome, clients } of own) {
        const held = cells.get(quarter);
        const shown = held === undefined || clients > held.clients ? { outcome, clients } : held;
        cells.set(quarter, { ...shown, returns: (held?.returns ?? 0) + 1 });
      }
      const { nil } = tally(own);
      return [
        {
          firm,
          band: nil * 2 > own.length ? 2 : rest.some((r) => r.outcome === "nil") ? 1 : 0,
          first: opening.quarter,
          last: own.at(-1)?.quarter ?? opening.quarter,
          returns: own.length,
          nil,
          cells,
        },
      ];
    })
    .toSorted((a, b) => a.band - b.band || a.first - b.first || b.last - a.last);

  const from = Math.min(...returns.map((r) => r.quarter));
  const to = lastQuarter(returns);
  const byQuarter = groupBy(returns, (r) => r.quarter);
  return {
    rows,
    bands: BANDS.map((rule, band) => {
      const own = rows.filter((row) => row.band === band);
      return {
        rule,
        from: rows.filter((row) => row.band < band).length,
        firms: own.length,
        nil: own.reduce((sum, row) => sum + row.nil, 0),
      };
    }),
    from,
    to,
    columns: Array.from({ length: to - from + 1 }, (_, i) => {
      const own = byQuarter.get(from + i) ?? [];
      return { quarter: from + i, counts: tally(own), total: own.length };
    }),
    counts: tally(returns),
    returns: returns.length,
    first,
    readOn: readDay(firms),
  };
});
