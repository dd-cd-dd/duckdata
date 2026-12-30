import type { Int32 } from "apache-arrow";
import { MISSING_QUARTER, TABLE, quarterSql, read, type Outcome } from "../data";

/** The outcomes in the order the columns stack them, from the axis up. */
export const STACK: readonly Outcome[] = ["clients", "nil", "blank"];

/** One quarter's returns by what they say. */
export interface Quarter {
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  readonly counts: Readonly<Record<Outcome, number>>;
  readonly total: number;
  /** No profile shows the quarter: nothing was published, which is not nothing filed. */
  readonly missing: boolean;
}

export interface Filed {
  /** Every quarter from the first with a return to the last, the unpublished one among them. */
  readonly quarters: readonly Quarter[];
  /** The most returns any quarter has. */
  readonly peak: number;
}

/** Every return on a profile, counted by quarter and outcome: the 30 KB `returns` table, whole. */
export async function loadFiled(): Promise<Filed> {
  const rows = await read<{ quarter: Int32; clients: Int32; nil: Int32; blank: Int32 }>(
    `select ${quarterSql()} as quarter,
  count(*) filter (where outcome = 'clients')::int as clients,
  count(*) filter (where outcome = 'nil')::int as nil,
  count(*) filter (where outcome = 'blank')::int as blank
from ${TABLE.returns}
group by all
order by quarter`,
    "returns",
  );
  const byQuarter = new Map(rows.map((r) => [r.quarter, r]));
  const [first, last] = [rows[0]?.quarter ?? 0, rows.at(-1)?.quarter ?? 0];
  const quarters = Array.from({ length: last - first + 1 }, (_, i): Quarter => {
    const quarter = first + i;
    const counts = byQuarter.get(quarter) ?? { clients: 0, nil: 0, blank: 0 };
    return {
      quarter,
      counts: { clients: counts.clients, nil: counts.nil, blank: counts.blank },
      total: counts.clients + counts.nil + counts.blank,
      missing: quarter === MISSING_QUARTER,
    };
  });
  return { quarters, peak: Math.max(...quarters.map((q) => q.total)) };
}
