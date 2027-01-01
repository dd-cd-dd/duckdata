import type { Bool, Int32, Utf8 } from "apache-arrow";
import { RCL, TEST_ENTRY, daySql, loadFirms, loadReturns, once, quarterStart, read } from "../data";

/** The register at one 31 March: the Registrar's count, and what the data can still show of it. */
export interface Year {
  /** The calendar year the financial year ends in: 2016 is 2015-16. */
  readonly year: number;
  /** Its 31 March, the day both counts are of. */
  readonly day: number;
  /** Firms on the register that day, as the statement of accounts gives them. */
  readonly count: number;
  /** Firms the data holds today that, by their own two days, were registered that day. */
  readonly shown: number;
  /** The count less the firms shown: below zero where the data shows more. */
  readonly missing: number;
  /** The financial year of the statement the count is read from: "2017-18". */
  readonly statedIn: string;
  /** False where the year's own statement is not published and a later one gives its count. */
  readonly ownStatement: boolean;
}

/** Firms that filed for one quarter, and those of them that have left the register since. */
export interface Filers {
  readonly filed: number;
  readonly left: number;
}

export interface Register {
  /** Every 31 March with a count, oldest first. */
  readonly years: readonly Year[];
  readonly last: Year;
  /** The year the data falls furthest short of the count. */
  readonly widest: Year;
  /** The last year it falls short, if that is another. */
  readonly lastShort: Year | undefined;
  /** The ceasing days the data holds: a firm that left before the earliest has no page and no returns. */
  readonly ceasing: { readonly firms: number; readonly earliest: number };
  /** Firms that only a bulk file names: no dates, so on neither line. */
  readonly fileOnly: number;
  /** Who leaves: the firms that filed for the quarter of the earliest ceasing day, by the clients they named. */
  readonly leavers: {
    readonly quarter: number;
    readonly all: Filers;
    /** One client or none. */
    readonly small: Filers;
    /** Two to five. */
    readonly middling: Filers;
    /** Six or more. */
    readonly large: Filers;
  };
}

/** The Registrar's count of each 31 March beside the firms the data still shows as registered then. */
export const loadRegister = once(async (): Promise<Register> => {
  const [firms, returns, counts] = await Promise.all([
    loadFirms(),
    loadReturns(),
    read<{ year: Int32; day: Int32; count: Int32; statedIn: Utf8; ownStatement: Bool }>(
      `select year(year_end)::int as year, ${daySql("year_end")} as day, registrants::int as count,
  stated_in as "statedIn", stated_in = financial_year as "ownStatement"
from ${RCL}.accounts_years
order by year_end`,
      "statements of accounts",
    ),
  ]);

  const all = [...firms.values()];
  const years = counts.map((c): Year => {
    const shown = all.filter(
      ({ registered, ceased }) =>
        registered !== undefined && registered <= c.day && (ceased === undefined || ceased > c.day),
    ).length;
    return { ...c, shown, missing: c.count - shown };
  });
  const widest = years.reduce((a, b) => (b.missing > a.missing ? b : a));

  const ceased = all.flatMap((f) => f.ceased ?? []);
  const earliest = Math.min(...ceased);
  const quarter = Math.max(
    ...returns.map((r) => r.quarter).filter((q) => quarterStart(q) <= earliest),
  );
  /** The clients each firm named for the quarter: the most, where it shows two returns. */
  const named = new Map<string, number>();
  for (const r of returns)
    if (r.quarter === quarter) named.set(r.firm, Math.max(named.get(r.firm) ?? 0, r.clients));
  const filers = (from: number, to: number): Filers => {
    const within = [...named].filter(([, clients]) => clients >= from && clients <= to);
    return {
      filed: within.length,
      left: within.filter(([firm]) => firms.get(firm)?.left).length,
    };
  };

  return {
    years,
    last: years.reduce((a, b) => (b.day > a.day ? b : a)),
    widest,
    lastShort: years.findLast((y) => y.missing > 0 && y !== widest),
    ceasing: { firms: ceased.length, earliest },
    fileOnly: all.filter((f) => f.fileOnly && f.id !== TEST_ENTRY).length,
    leavers: {
      quarter,
      all: filers(0, Infinity),
      small: filers(0, 1),
      middling: filers(2, 5),
      large: filers(6, Infinity),
    },
  };
});
