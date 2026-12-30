import {
  FIRST_QUARTER,
  LAST_QUARTER,
  loadFirms,
  loadReturns,
  once,
  quarterYear,
  toDate,
  type Outcome,
  type Return,
} from "../data";
import { formatCount, formatPercentWhole, formatQuarter } from "../format";

/** The outcomes in the order the strip stacks them, from the axis up. */
export const STACK: readonly Outcome[] = ["clients", "nil", "blank"];

/** What a firm's page says for one quarter. */
export interface Cell {
  /** Of the return the cell is coloured by: where a firm shows the quarter twice, the one that names clients. */
  readonly outcome: Outcome;
  /** The clients that return names. */
  readonly clients: number;
  /** How many returns the firm shows for the quarter: 1, or 2 for seven cells. */
  readonly returns: number;
}

/**
 * The three bands of the grid, by how a firm uses nil. A firm is in the third if more than half of
 * its returns are nil; else in the first if no return after its first is nil; else in the second.
 */
export const BANDS = [
  { id: 1, rule: "no nil after the first return" },
  { id: 2, rule: "some nil" },
  { id: 3, rule: "more than half nil" },
] as const;
export type BandId = (typeof BANDS)[number]["id"];

/** A firm with a return: one row of the grid. */
export interface Row {
  readonly id: string;
  /** Its name on the register today, and the short one of every label. */
  readonly name: string;
  readonly short: string;
  readonly band: BandId;
  /** The day it registered, and the day it left the register, if it has. */
  readonly registered: number;
  readonly left: number | undefined;
  /** The quarters (year × 4 + quarter − 1) of its first and last return. */
  readonly first: number;
  readonly last: number;
  /** Its returns, both of a quarter shown twice, and how many of them are nil. */
  readonly returns: number;
  readonly nil: number;
  /** By quarter; a quarter without a return is absent. */
  readonly cells: ReadonlyMap<number, Cell>;
}

/** One band: its firms are `rows.slice(from, from + firms)`. */
export interface Band {
  readonly id: BandId;
  readonly rule: string;
  readonly from: number;
  readonly firms: number;
  readonly returns: number;
  readonly nil: number;
  /** Its firms with no nil return at all, and with nothing but nil returns. */
  readonly neverNil: number;
  readonly onlyNil: number;
}

/** One quarter: its returns, by what they say. */
export interface Column {
  readonly quarter: number;
  readonly counts: Readonly<Record<Outcome, number>>;
  readonly total: number;
  /** Between quarters that have returns, it has none: never published. */
  readonly missing: boolean;
}

export interface Grid {
  /** In the order drawn: by band, then first return, then last return (latest first), then name. */
  readonly rows: readonly Row[];
  readonly bands: readonly Band[];
  /** The first and the last quarter any firm has a return for, as the data holds them now. */
  readonly from: number;
  readonly to: number;
  /** Every quarter from the first to the last, the unpublished one among them. */
  readonly columns: readonly Column[];
  /** The most returns any quarter has. */
  readonly peak: number;
  /** Every return, by what it says. */
  readonly counts: Readonly<Record<Outcome, number>>;
  readonly returns: number;
  /**
   * First returns: how many are nil, how many are for the quarter before the firm registered, how
   * many of those are nil, and the firms whose first return is for a quarter earlier still. Then
   * the same count of nil among every later return.
   */
  readonly first: {
    readonly nil: number;
    readonly before: number;
    readonly beforeNil: number;
    readonly earlier: readonly string[];
  };
  readonly later: { readonly nil: number; readonly returns: number };
  /** Cells that stand for two returns. */
  readonly twice: number;
  /** The calendar years with the lowest and the highest share of nil returns. */
  readonly nilByYear: {
    readonly low: { readonly year: number; readonly share: number };
    readonly high: { readonly year: number; readonly share: number };
  };
  /** Firms here that have left the register. */
  readonly left: number;
}

/** The figures the section's title, deck and note state. */
export interface Stated {
  readonly returns: number;
  readonly firms: number;
  /** The first and the last quarter with a return. */
  readonly from: number;
  readonly to: number;
  /** "Three in ten": nil returns in tenths of all returns, rounded. */
  readonly nilTenths: number;
  /** The band of more than half nil: its firms, and its share of all nil returns. */
  readonly mostlyNil: { readonly firms: number; readonly ofNil: number };
  /** First returns for the quarter before registration, and first returns that say nil. */
  readonly firstBefore: number;
  readonly firstNil: number;
}

/**
 * Those figures as counted on the data of 21 Dec 2026: held only until the read is in, which then
 * states them itself (`stated`), as a return is rewritten in place and a new quarter adds a column.
 */
export const STATED: Stated = {
  returns: 6_599,
  firms: 304,
  from: FIRST_QUARTER,
  to: LAST_QUARTER,
  nilTenths: 3,
  mostlyNil: { firms: 93, ofNil: 0.69 },
  firstBefore: 179,
  firstNil: 187,
};

/** The same figures from what the chart draws. */
export function stated(grid: Grid): Stated {
  const mostlyNil = grid.bands.find((band) => band.id === 3);
  return {
    returns: grid.returns,
    firms: grid.rows.length,
    from: grid.from,
    to: grid.to,
    nilTenths: Math.round((grid.counts.nil / grid.returns) * 10),
    mostlyNil: {
      firms: mostlyNil?.firms ?? 0,
      ofNil: grid.counts.nil === 0 ? 0 : (mostlyNil?.nil ?? 0) / grid.counts.nil,
    },
    firstBefore: grid.first.before,
    firstNil: grid.first.nil,
  };
}

/** The quarter a day falls in. */
const quarterOfDay = (day: number): number =>
  toDate(day).getUTCFullYear() * 4 + Math.floor(toDate(day).getUTCMonth() / 3);

/** Which of two returns of one quarter a cell shows: the one that names clients, then the longer list. */
const RANK = { clients: 2, nil: 1, blank: 0 } as const satisfies Record<Outcome, number>;

/**
 * Every return as a cell of a firm and a quarter, the firms in three bands by how they use nil, and
 * the returns of each quarter by what they say. Every return counts, the second of a quarter shown
 * twice too; a firm's first return is its earliest by quarter and return number. The quarters are
 * the data's own, from the first with a return to the last.
 */
export const loadGrid = once(async (): Promise<Grid> => {
  const [firms, returns] = await Promise.all([loadFirms(), loadReturns()]);

  // The returns arrive firm by firm, each firm's in order of quarter and return number.
  const byFirm = new Map<string, Return[]>();
  for (const r of returns) byFirm.set(r.firm, [...(byFirm.get(r.firm) ?? []), r]);

  const first = { nil: 0, before: 0, beforeNil: 0 };
  /** Firms whose first return is for a quarter earlier than the one before they registered. */
  const earlier: { readonly short: string; readonly quarter: number }[] = [];
  const unordered = [...byFirm].map(([id, own]): Row => {
    const firm = firms.get(id);
    const [opening, ...rest] = own;
    if (firm === undefined || opening === undefined) throw new Error(`No firm ${id}`);
    if (firm.registered === undefined) throw new Error(`No day of registration for ${firm.name}`);
    const nil = own.filter((r) => r.outcome === "nil").length;
    const registered = quarterOfDay(firm.registered);
    const before = opening.quarter === registered - 1;
    if (opening.quarter < registered - 1)
      earlier.push({ short: firm.short, quarter: opening.quarter });
    if (opening.outcome === "nil") first.nil += 1;
    if (before) first.before += 1;
    if (before && opening.outcome === "nil") first.beforeNil += 1;
    const cells = new Map<number, Cell>();
    for (const r of own) {
      const held = cells.get(r.quarter);
      const takes =
        held === undefined ||
        RANK[r.outcome] > RANK[held.outcome] ||
        (r.outcome === held.outcome && r.clients > held.clients);
      cells.set(r.quarter, {
        outcome: takes ? r.outcome : held.outcome,
        clients: takes ? r.clients : held.clients,
        returns: (held?.returns ?? 0) + 1,
      });
    }
    return {
      id,
      name: firm.name,
      short: firm.short,
      band: nil * 2 > own.length ? 3 : rest.every((r) => r.outcome !== "nil") ? 1 : 2,
      registered: firm.registered,
      left: firm.left ? firm.ceased : undefined,
      first: opening.quarter,
      last: own.at(-1)?.quarter ?? opening.quarter,
      returns: own.length,
      nil,
      cells,
    };
  });
  const rows = unordered.toSorted(
    (a, b) =>
      a.band - b.band ||
      a.first - b.first ||
      b.last - a.last ||
      a.name.localeCompare(b.name) ||
      a.id.localeCompare(b.id),
  );
  const bands = BANDS.map(({ id, rule }): Band => {
    const own = rows.filter((row) => row.band === id);
    return {
      id,
      rule,
      from: rows.findIndex((row) => row.band === id),
      firms: own.length,
      returns: own.reduce((sum, row) => sum + row.returns, 0),
      nil: own.reduce((sum, row) => sum + row.nil, 0),
      neverNil: own.filter((row) => row.nil === 0).length,
      onlyNil: own.filter((row) => row.nil === row.returns).length,
    };
  });

  const from = Math.min(...rows.map((row) => row.first));
  const to = Math.max(...rows.map((row) => row.last));
  const columns = Array.from({ length: to - from + 1 }, (_, i): Column => {
    const quarter = from + i;
    const counts = { clients: 0, nil: 0, blank: 0 };
    for (const r of returns) if (r.quarter === quarter) counts[r.outcome] += 1;
    const total = counts.clients + counts.nil + counts.blank;
    return { quarter, counts, total, missing: total === 0 };
  });
  const counts = {
    clients: columns.reduce((sum, c) => sum + c.counts.clients, 0),
    nil: columns.reduce((sum, c) => sum + c.counts.nil, 0),
    blank: columns.reduce((sum, c) => sum + c.counts.blank, 0),
  };
  const years = [...new Set(columns.filter((c) => !c.missing).map((c) => quarterYear(c.quarter)))];
  const shares = years
    .map((year) => {
      const own = columns.filter((c) => quarterYear(c.quarter) === year);
      return {
        year,
        share:
          own.reduce((nil, c) => nil + c.counts.nil, 0) / own.reduce((all, c) => all + c.total, 0),
      };
    })
    .toSorted((a, b) => a.share - b.share);
  const [low, high] = [shares[0], shares.at(-1)];
  if (low === undefined || high === undefined) throw new Error("No year with a return");

  const grid: Grid = {
    rows,
    bands,
    from,
    to,
    columns,
    peak: Math.max(...columns.map((c) => c.total)),
    counts,
    returns: returns.length,
    first: {
      ...first,
      earlier: earlier
        .toSorted((a, b) => a.quarter - b.quarter || a.short.localeCompare(b.short))
        .map((firm) => firm.short),
    },
    later: { nil: counts.nil - first.nil, returns: returns.length - rows.length },
    twice: rows.reduce(
      (sum, row) => sum + [...row.cells.values()].filter((cell) => cell.returns > 1).length,
      0,
    ),
    nilByYear: { low, high },
    left: rows.filter((row) => row.left !== undefined).length,
  };

  // In development only: the console says when the figures held for the time before the read
  // have fallen behind the data. The page states the data's own either way.
  if (import.meta.env.DEV) {
    const now = stated(grid);
    const said = (s: Stated): readonly (readonly [what: string, value: string])[] => [
      ["returns", formatCount(s.returns)],
      ["firms", formatCount(s.firms)],
      ["from", formatQuarter(s.from)],
      ["to", formatQuarter(s.to)],
      ["nilTenths", formatCount(s.nilTenths)],
      ["mostlyNil.firms", formatCount(s.mostlyNil.firms)],
      ["mostlyNil.ofNil", formatPercentWhole(s.mostlyNil.ofNil)],
      ["firstBefore", formatCount(s.firstBefore)],
      ["firstNil", formatCount(s.firstNil)],
    ];
    const found = said(now);
    const behind = said(STATED).flatMap(([what, held], i) =>
      held === found[i]?.[1] ? [] : [`${what}: held ${held}, now ${found[i]?.[1] ?? "nothing"}`],
    );
    if (behind.length > 0)
      console.warn(`firm-quarter-grid/load.ts: STATED is behind the data (${behind.join("; ")})`);
  }
  return grid;
});
