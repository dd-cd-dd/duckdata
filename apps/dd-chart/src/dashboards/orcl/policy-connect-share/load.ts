import { MISSING_QUARTER, POLICY_CONNECT, loadReturns, once } from "../data";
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
}

/** Declarations by quarter, Policy Connect's apart from every other firm's. */
export const loadRegister = once(async (): Promise<Register> => {
  const returns = await loadReturns();
  const nil = new Set(
    returns
      .filter((r) => r.firm === POLICY_CONNECT.id && r.outcome === "nil")
      .map((r) => r.quarter),
  );
  const counts = new Map<number, { policyConnect: number; others: number }>();
  for (const { firm, quarter, clients } of returns) {
    const count = counts.get(quarter) ?? { policyConnect: 0, others: 0 };
    count[firm === POLICY_CONNECT.id ? "policyConnect" : "others"] += clients;
    counts.set(quarter, count);
  }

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
  };
});
