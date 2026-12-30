import type { Int32 } from "apache-arrow";
import {
  MISSING_QUARTER,
  NOT_MISDATED,
  POLICY_CONNECT,
  TABLE,
  loadDeclarations,
  loadReturns,
  once,
  quarterSql,
  read,
} from "../data";
import { formatQuarter } from "../format";

/** What the y axis counts: declarations, or each band's share of the quarter's declarations. */
export type Show = "declarations" | "share";

/** Policy Connect's long run of large shares lasts while it has over two fifths of a quarter. */
const TWO_FIFTHS = 0.4;

/** One quarter's declarations: a client name on one firm's return for the quarter. */
export interface Quarter {
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  /** Declarations on Policy Connect's return. */
  readonly policyConnect: number;
  /** Declarations on the returns of every other firm: the reading without Policy Connect. */
  readonly others: number;
  readonly total: number;
  /** Policy Connect's fraction of the quarter's declarations: 0 of nothing. */
  readonly share: number;
  /** Policy Connect's own return for the quarter says nil. */
  readonly nil: boolean;
  /** No return shows the quarter: nothing was published, which is not nothing declared. */
  readonly missing: boolean;
}

/** A quarter beside the one before it. */
export interface Step {
  readonly before: Quarter;
  readonly at: Quarter;
}

/**
 * Of the declarations on returns whose firm also has a return for the next quarter, those whose
 * client name is on that next return.
 */
export interface Kept {
  readonly seen: number;
  readonly kept: number;
  /** `kept` of `seen`, 0 to 1. */
  readonly share: number;
}

export interface Register {
  /** Every quarter from the first with a declaration to the last, the unpublished one among them. */
  readonly quarters: readonly Quarter[];
  /** The most declarations any quarter has. */
  readonly peak: number;
  /** The quarter Policy Connect began to name hundreds of clients, beside the one before. */
  readonly arrival: Step;
  /**
   * From its arrival, the unbroken run of quarters in which it has over two fifths of the
   * declarations: how many, the last of them, and the least and the most of a quarter it has.
   */
  readonly plateau: {
    /** The share a quarter of the run has more than. */
    readonly over: number;
    readonly quarters: number;
    readonly to: number;
    readonly low: number;
    readonly high: number;
  };
  /** The largest fall of all declarations from one published quarter to the next. */
  readonly dip: Step;
  readonly latest: Quarter;
  /** Before its arrival: the most it named for a quarter, and the nil returns that close that time. */
  readonly earlier: { readonly most: number; readonly nil: readonly number[] };
  /**
   * Over all quarters: every declaration, Policy Connect's, the client names it gives and those of
   * them another firm names too, letter for letter.
   */
  readonly all: {
    readonly declarations: number;
    readonly policyConnect: number;
    readonly names: number;
    readonly shared: number;
  };
  /**
   * How much of a list is on the firm's next return, for Policy Connect and for all other firms,
   * and the quarters left out of both because the data has no quarter after them.
   */
  readonly kept: {
    readonly policyConnect: Kept;
    readonly others: Kept;
    readonly noNext: readonly number[];
  };
  /**
   * The lists that look misdated, which a chart of changes leaves out and this one counts where
   * the data puts them: how many, their declarations and their quarter (0 where there is none).
   */
  readonly misdated: {
    readonly lists: number;
    readonly declarations: number;
    readonly quarter: number;
  };
}

/**
 * Declarations by quarter, Policy Connect's apart from every other firm's, with what the section's
 * words need beside them. All of it is counted here from the page's shared reading of
 * `return_clients` and `returns`: every declaration counts once, 31,275 in all, the three misdated
 * returns of 2015 Q4 among them, so the quarters add up to the count the page gives elsewhere.
 */
export const loadRegister = once(async (): Promise<Register> => {
  const [returns, declarations, [misdated]] = await Promise.all([
    loadReturns(),
    loadDeclarations(),
    read<{ lists: Int32; declarations: Int32; quarter: Int32 }>(
      `select count(distinct registrant_id)::int as lists, count(*)::int as declarations,
  coalesce(min(${quarterSql()}), 0)::int as quarter
from ${TABLE.return_clients} where not (${NOT_MISDATED})`,
      "count of misdated lists",
    ),
  ]);
  const isPolicyConnect = (firm: string): boolean => firm === POLICY_CONNECT.id;
  const key = (firm: string, quarter: number): string => `${firm} ${String(quarter)}`;

  const filed = new Set(returns.map((r) => key(r.firm, r.quarter)));
  const published = new Set(returns.map((r) => r.quarter));
  const nil = new Set(
    returns.filter((r) => isPolicyConnect(r.firm) && r.outcome === "nil").map((r) => r.quarter),
  );
  /** The client names of each firm's quarter, and the declarations of each quarter. */
  const lists = new Map<string, Set<string>>();
  const counts = new Map<number, { policyConnect: number; others: number }>();
  const names = { policyConnect: new Set<string>(), others: new Set<string>() };
  for (const d of declarations) {
    const who = isPolicyConnect(d.firm) ? "policyConnect" : "others";
    const list = lists.get(key(d.firm, d.quarter)) ?? new Set<string>();
    lists.set(key(d.firm, d.quarter), list.add(d.name));
    const count = counts.get(d.quarter) ?? { policyConnect: 0, others: 0 };
    count[who] += 1;
    counts.set(d.quarter, count);
    names[who].add(d.name);
  }
  /** A declaration is seen where its firm filed for the next quarter, and kept where that return has its name. */
  const tally = { policyConnect: { seen: 0, kept: 0 }, others: { seen: 0, kept: 0 } };
  for (const d of declarations) {
    if (!filed.has(key(d.firm, d.quarter + 1))) continue;
    const who = tally[isPolicyConnect(d.firm) ? "policyConnect" : "others"];
    who.seen += 1;
    if (lists.get(key(d.firm, d.quarter + 1))?.has(d.name) === true) who.kept += 1;
  }
  const kept = ({ seen, kept }: { seen: number; kept: number }): Kept => ({
    seen,
    kept,
    share: seen === 0 ? 0 : kept / seen,
  });

  const [first, last] = [Math.min(...counts.keys()), Math.max(...counts.keys())];
  const quarters = Array.from({ length: last - first + 1 }, (_, i): Quarter => {
    const quarter = first + i;
    const { policyConnect, others } = counts.get(quarter) ?? { policyConnect: 0, others: 0 };
    const total = policyConnect + others;
    return {
      quarter,
      policyConnect,
      others,
      total,
      share: total === 0 ? 0 : policyConnect / total,
      nil: nil.has(quarter),
      missing: quarter === MISSING_QUARTER,
    };
  });
  const at = (quarter: number): Quarter => {
    const found = quarters[quarter - first];
    if (found === undefined || found.missing)
      throw new Error(`No declarations for ${formatQuarter(quarter)}`);
    return found;
  };
  const steps = quarters
    .slice(1)
    .map((q, i): Step => ({ before: quarters[i] ?? q, at: q }))
    .filter((s) => !s.before.missing && !s.at.missing);
  const [step] = steps;
  if (step === undefined) throw new Error("Fewer than two quarters of declarations in a row");

  const since = quarters.slice(POLICY_CONNECT.from - first);
  const end = since.findIndex((q) => q.share <= TWO_FIFTHS);
  const held = since.slice(0, end === -1 ? since.length : end);
  if (held.length === 0)
    throw new Error(
      `Policy Connect has no more than two fifths of the declarations of ${formatQuarter(POLICY_CONNECT.from)}`,
    );
  const before = quarters.slice(0, POLICY_CONNECT.from - first);
  const lastNamed = before.findLastIndex((q) => !q.nil);

  return {
    quarters,
    peak: Math.max(...quarters.map((q) => q.total)),
    arrival: { before: at(POLICY_CONNECT.from - 1), at: at(POLICY_CONNECT.from) },
    plateau: {
      over: TWO_FIFTHS,
      quarters: held.length,
      to: POLICY_CONNECT.from + held.length - 1,
      low: Math.min(...held.map((q) => q.share)),
      high: Math.max(...held.map((q) => q.share)),
    },
    dip: steps.reduce(
      (most, s) => (s.at.total - s.before.total < most.at.total - most.before.total ? s : most),
      step,
    ),
    latest: at(last),
    earlier: {
      most: Math.max(0, ...before.map((q) => q.policyConnect)),
      nil: before
        .slice(lastNamed + 1)
        .filter((q) => q.nil)
        .map((q) => q.quarter),
    },
    all: {
      declarations: declarations.length,
      policyConnect: quarters.reduce((all, q) => all + q.policyConnect, 0),
      names: names.policyConnect.size,
      shared: [...names.policyConnect].filter((name) => names.others.has(name)).length,
    },
    kept: {
      policyConnect: kept(tally.policyConnect),
      others: kept(tally.others),
      noNext: quarters
        .filter((q) => !q.missing && !published.has(q.quarter + 1))
        .map((q) => q.quarter),
    },
    misdated: misdated ?? { lists: 0, declarations: 0, quarter: 0 },
  };
});
