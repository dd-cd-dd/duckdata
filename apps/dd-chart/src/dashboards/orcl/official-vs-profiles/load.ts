import type { Bool, Int32, Utf8 } from "apache-arrow";
import {
  TABLE,
  TEST_ENTRY,
  daySql,
  loadFirms,
  loadReturns,
  once,
  quarterSql,
  read,
  readAny,
  sqlText,
  toDate,
} from "../data";

/** The register at one 31 March: the Registrar's count, and what the data can still show of it. */
export interface Year {
  /** The calendar year the financial year ends in: 2016 is 2015-16. */
  readonly year: number;
  /** Its 31 March, the day both counts are of, as days since 1970-01-01. */
  readonly day: number;
  /** Firms on the register that day, as the statement of accounts gives them. */
  readonly count: number;
  /** Firms the data holds today that, by their own two days, were registered that day. */
  readonly shown: number;
  /**
   * The count less the firms shown: a difference of two counts, not a list of firms. Below zero
   * where the data shows more than the Registrar counted.
   */
  readonly missing: number;
  /** The financial year of the statement the count is read from: "2017-18". */
  readonly statedIn: string;
  /** False where the year's own statement is not published and a later one gives its count. */
  readonly ownStatement: boolean;
}

/** One of the register files: every firm on the register when it was made, by name. */
export interface RegisterFile {
  readonly edition: string;
  /** The year in the file's name; the file can be made in the next one. */
  readonly year: number;
  /** The firms it names. */
  readonly names: number;
  /** The day its newest record was made: the file is of that day or a little later. */
  readonly newest: number;
}

/**
 * A register file made within days of a 31 March that has a count: the one place the two lines can
 * be set against a list of names and not only against each other.
 */
export interface FileCheck {
  readonly file: RegisterFile;
  /** The 31 March its newest record was made just before. */
  readonly year: Year;
  /** The firms it names that are on the data's line that day. */
  readonly onLine: number;
  /** Those it names that only a bulk file names: no dates, so on neither line. */
  readonly fileOnly: number;
  /** Those it names whose ceasing day is that day or earlier. */
  readonly ceased: number;
  /** The firms on the data's line that day that it does not name. */
  readonly unnamed: number;
  /** Those of them whose notes tell of rejoining the register. */
  readonly rejoined: number;
  /** Those of them whose record was made after that day. */
  readonly madeLater: number;
}
/** How many days before a 31 March a file's newest record can be for the two to be set side by side. */
const WITHIN_DAYS = 14;

/** The firms that filed for one quarter, by the client names on that return. */
export interface Band {
  readonly label: string;
  readonly filed: number;
  /** Those of them that have left the register since. */
  readonly left: number;
}
/** What a firm named for the quarter, fewest first; the first two are "one client or none". */
const BANDS = [
  { label: "that filed nil", to: 0 },
  { label: "that named one client", to: 1 },
  { label: "that named two to five", to: 5 },
  { label: "that named six or more", to: Infinity },
] as const;
/** The most client names of a firm that "named one client or none". */
const SMALL = 1;

export interface Register {
  /** Every 31 March with a count, oldest first. */
  readonly years: readonly [Year, ...Year[]];
  readonly last: Year;
  /** The year the data falls furthest short of the count. */
  readonly widest: Year;
  /** The last year it falls short, if that is another. */
  readonly lastShort: Year | undefined;
  /** The ceasing days the data holds: a firm that left before the earliest has no page and no returns. */
  readonly ceasing: {
    readonly firms: number;
    readonly earliest: number;
    /** Firms whose ceasing day is after the day the register was read: still registered. */
    readonly ahead: readonly { readonly name: string; readonly day: number }[];
  };
  /** Firms that only a bulk file names: no dates, so on neither line. The Registrar's test row is left out. */
  readonly fileOnly: {
    readonly firms: number;
    /** Their declarations that the quarterly files give back, and the quarters those are for. */
    readonly given:
      | {
          readonly firms: number;
          readonly declarations: number;
          readonly from: number;
          readonly to: number;
        }
      | undefined;
  };
  /** The yearly register files and the current register, oldest first. */
  readonly files: readonly RegisterFile[];
  /** Those of them made within days of a count, against the data's line of that day. */
  readonly checks: readonly FileCheck[];
  /**
   * Who leaves, where the data can see it: the firms with a return for the quarter of the earliest
   * ceasing day, and those of them that have left the register since.
   */
  readonly leavers: {
    readonly quarter: number;
    readonly filed: number;
    readonly left: number;
    /** The firms that named one client or none on that return, and the leavers among them. */
    readonly smallFiled: number;
    readonly small: number;
    readonly bands: readonly Band[];
  };
}

/**
 * The Registrar's count of each 31 March beside the firms the data still shows as registered that
 * day, with what the table's caption and the note say of the firms in between.
 */
export const loadRegister = once(async (): Promise<Register> => {
  const [firms, returns, counts, records, rejoiners, [given]] = await Promise.all([
    loadFirms(),
    loadReturns(),
    read<{ year: Int32; day: Int32; count: Int32; stated_in: Utf8; own_statement: Bool }>(
      `select year(year_end)::int as year, ${daySql("year_end")} as day, registrants::int as count,
  stated_in, stated_in = financial_year as own_statement
from ${TABLE.accounts_years}
order by year_end`,
      "statements of accounts",
    ),
    // Every record of every register file: a firm is named once in each file that holds it.
    readAny<{ edition: Utf8; year: Int32; firm: Utf8; made: Int32 }>(
      `select edition, register_year::int as year, registrant_id as firm,
  ${daySql("record_created_at::date")} as made
from ${TABLE.register_editions}
order by year, edition`,
    ),
    // The firms whose notes, free text of the Registrar's office, tell of rejoining the register.
    readAny<{ firm: Utf8 }>(
      `select registrant_id as firm
from ${TABLE.registrants}
where regexp_matches(notes, '(?i)rejoin|re-?regist')`,
    ),
    readAny<{ firms: Int32; declarations: Int32; from_quarter: Int32; to_quarter: Int32 }>(
      `select count(distinct registrant_id)::int as firms, count(*)::int as declarations,
  ${quarterSql("min(quarter_start)")} as from_quarter, ${quarterSql("max(quarter_start)")} as to_quarter
from ${TABLE.quarterly_file_clients}
where return_shows = 'no_profile' and registrant_id <> ${sqlText(TEST_ENTRY)}
having count(*) > 0`,
    ),
  ]);

  // A firm is on the data's line at a 31 March when it had registered by that day and had not
  // ceased by it. A firm that only a bulk file names has neither day, so it is on neither line.
  const all = [...firms.values()];
  const dated = all.flatMap((f) =>
    f.status === "no_profile" || f.registered === undefined
      ? []
      : [{ id: f.id, registered: f.registered, ceased: f.ceased }],
  );
  const onLine = (day: number): typeof dated =>
    dated.filter((f) => f.registered <= day && (f.ceased === undefined || f.ceased > day));
  const years = counts.map((c): Year => {
    const shown = onLine(c.day).length;
    return {
      year: c.year,
      day: c.day,
      count: c.count,
      shown,
      missing: c.count - shown,
      statedIn: c.stated_in,
      ownStatement: c.own_statement,
    };
  });
  const [first, ...rest] = years;
  const last = years.at(-1);
  if (first === undefined || last === undefined) throw new Error("No statements of accounts");
  const widest = years.reduce((a, b) => (b.missing > a.missing ? b : a), first);

  // The register files, and the day each firm's record was first made in any of them.
  const editions = new Map<string, { year: number; named: Set<string>; newest: number }>();
  const made = new Map<string, number>();
  for (const r of records) {
    const edition = editions.get(r.edition) ?? { year: r.year, named: new Set(), newest: r.made };
    edition.named.add(r.firm);
    edition.newest = Math.max(edition.newest, r.made);
    editions.set(r.edition, edition);
    made.set(r.firm, Math.min(made.get(r.firm) ?? r.made, r.made));
  }
  const rejoined = new Set(rejoiners.map((r) => r.firm));
  const files = [...editions].map(([edition, e]) => ({
    file: { edition, year: e.year, names: e.named.size, newest: e.newest },
    named: e.named,
  }));
  const checks = files.flatMap(({ file, named }): FileCheck[] => {
    const year = years.find((y) => y.day >= file.newest && y.day - file.newest <= WITHIN_DAYS);
    if (year === undefined) return [];
    const line = onLine(year.day);
    const unnamed = line.filter((f) => !named.has(f.id));
    return [
      {
        file,
        year,
        onLine: line.length - unnamed.length,
        fileOnly: [...named].filter((id) => firms.get(id)?.status === "no_profile").length,
        ceased: dated.filter(
          (f) => named.has(f.id) && f.ceased !== undefined && f.ceased <= year.day,
        ).length,
        unnamed: unnamed.length,
        rejoined: unnamed.filter((f) => rejoined.has(f.id)).length,
        madeLater: unnamed.filter((f) => (made.get(f.id) ?? year.day) > year.day).length,
      },
    ];
  });

  const ceased = all.flatMap((f) => (f.ceased === undefined ? [] : [{ ...f, day: f.ceased }]));
  if (ceased.length === 0) throw new Error("No firm has a ceasing day");
  const earliest = Math.min(...ceased.map((f) => f.day));

  // The quarter the earliest ceasing day falls in: the first whose filers can be followed out.
  const quarter =
    toDate(earliest).getUTCFullYear() * 4 + Math.floor(toDate(earliest).getUTCMonth() / 3);
  const named = new Map<string, number>();
  for (const r of returns)
    if (r.quarter === quarter) named.set(r.firm, Math.max(named.get(r.firm) ?? 0, r.clients));
  const filers = [...named].map(([id, clients]) => ({
    clients,
    left: firms.get(id)?.left ?? false,
  }));
  const leavers = filers.filter((f) => f.left);

  return {
    years: [first, ...rest],
    last,
    widest,
    lastShort: years.findLast((y) => y.missing > 0 && y !== widest),
    ceasing: {
      firms: ceased.length,
      earliest,
      ahead: ceased.filter((f) => !f.left).map((f) => ({ name: f.short, day: f.day })),
    },
    fileOnly: {
      firms: all.filter((f) => f.status === "no_profile" && f.id !== TEST_ENTRY).length,
      given: given && {
        firms: given.firms,
        declarations: given.declarations,
        from: given.from_quarter,
        to: given.to_quarter,
      },
    },
    files: files.map((f) => f.file),
    checks,
    leavers: {
      quarter,
      filed: filers.length,
      left: leavers.length,
      smallFiled: filers.filter((f) => f.clients <= SMALL).length,
      small: leavers.filter((f) => f.clients <= SMALL).length,
      bands: BANDS.map((band, i): Band => {
        const from = i === 0 ? 0 : (BANDS[i - 1]?.to ?? 0) + 1;
        const within = filers.filter((f) => f.clients >= from && f.clients <= band.to);
        return {
          label: band.label,
          filed: within.length,
          left: within.filter((f) => f.left).length,
        };
      }),
    },
  };
});
