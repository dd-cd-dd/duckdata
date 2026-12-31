import { MISSING_QUARTER, POLICY_CONNECT, loadReturns } from "../data";

/** What the y axis counts: declarations, or each band's share of the quarter's declarations. */
export type Show = "declarations" | "share";

/** One quarter's declarations: a client name on one firm's return for the quarter. */
export interface Quarter {
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  readonly policyConnect: number;
  readonly total: number;
  /** Policy Connect's fraction of the total: 0 of nothing. */
  readonly share: number;
  /** Policy Connect's own return for the quarter says nil. */
  readonly nil: boolean;
  /** No return shows the quarter: nothing was published, which is not nothing declared. */
  readonly missing: boolean;
}

/** Every quarter from the first with a return to the last, the unpublished one among them. */
export async function loadQuarters(): Promise<readonly Quarter[]> {
  const counts = new Map<number, { policyConnect: number; total: number; nil: boolean }>();
  for (const { firm, quarter, clients, outcome } of await loadReturns()) {
    const count = counts.get(quarter) ?? { policyConnect: 0, total: 0, nil: false };
    count.total += clients;
    if (firm === POLICY_CONNECT.id) {
      count.policyConnect += clients;
      count.nil ||= outcome === "nil";
    }
    counts.set(quarter, count);
  }
  const first = Math.min(...counts.keys());
  return Array.from({ length: Math.max(...counts.keys()) - first + 1 }, (_, i): Quarter => {
    const quarter = first + i;
    const count = counts.get(quarter) ?? { policyConnect: 0, total: 0, nil: false };
    return {
      ...count,
      quarter,
      share: count.policyConnect / Math.max(1, count.total),
      missing: quarter === MISSING_QUARTER,
    };
  });
}
