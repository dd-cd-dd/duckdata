import type { Bool, Int32, Utf8 } from "apache-arrow";
import { TABLE, quarterDate, quarterOf, quarterSql, quarterYear, read } from "../data";

// What a return shows in the `Funded by` box of a client: `return_clients.funded_by`, one row for
// each different text, two that differ only in their spacing being one. The field is free text, so
// nothing here reads it: a text is measured (its length), matched against patterns (the separators
// it holds) and counted (the client rows it stands on). It is not always what was typed: a return
// mostly shows a space where the client's own record (`clients.funded_by`) holds a line break, so
// the record is asked as well whether the same words stand there on several lines.
// docs/knowledge-base/orcl/rcl/what_a_return_says.md#funded_by says what the box can and cannot tell.

/**
 * A pattern a text can match, in the order they are named. `recorded` is a line break that no
 * return shows but the record of a client with the same words holds.
 */
export const PATTERNS = {
  numbers: { label: "numbers", splits: "numbers" },
  bullets: { label: "bullets", splits: "bullets" },
  semicolons: { label: "semicolons", splits: "semicolons" },
  lines: { label: "line breaks", splits: "line breaks" },
  recorded: { label: "line breaks, on the client’s record only", splits: "line breaks" },
  commas: { label: "commas", splits: "commas" },
} as const;
export type Pattern = keyof typeof PATTERNS;
const FOUND = [
  "numbers",
  "bullets",
  "semicolons",
  "lines",
  "recorded",
  "commas",
] as const satisfies readonly Pattern[];

/**
 * What a text could be split on, by pattern alone: a semicolon, a line break, a bullet or a
 * numbered item; failing those a comma; failing that nothing. A comma can as well sit in a
 * sentence, and a text with nothing can be one name, a sentence, or names run together.
 */
export const SEPARATORS = {
  commas: { label: "Commas only" },
  list: { label: "Semicolons, line breaks, bullets or numbers" },
  none: { label: "None: one name, a sentence, or breaks not shown" },
} as const;
export type Separator = keyof typeof SEPARATORS;

/**
 * The first quarter of 2022. Until then most firms left the box empty; the form for secretariats
 * of all-party groups was simplified in 2022-23.
 */
export const SINCE = quarterOf(2022, 1);
/** The year of `SINCE`, for the words. */
export const SINCE_YEAR = String(quarterYear(SINCE));
/** Whether the earliest return a text stands on today is for a quarter before `SINCE`. */
export const ERAS = {
  before: { label: `A quarter before ${SINCE_YEAR}` },
  since: { label: `${SINCE_YEAR} or later` },
} as const;
export type Era = keyof typeof ERAS;

/** The two ways to colour the dots. */
export type ColourBy = "separator" | "era";

/** One text as a return shows it, and where it stands. */
export interface FunderText {
  /** Its place by length, from 0: a key. */
  readonly id: number;
  /** The text; where returns show it with two spacings, the one with line breaks. */
  readonly text: string;
  /** Its length as the lake counts it, each run of spaces and line breaks as one space. */
  readonly characters: number;
  /** Client rows that carry it: a client on a return, once for each quarter it is shown. */
  readonly rows: number;
  /** The returns those rows are on: fewer where one return shows it under two clients. */
  readonly returns: number;
  readonly clientNames: number;
  readonly firms: number;
  /** The first and last quarter of a return that shows it (year × 4 + quarter − 1). */
  readonly first: number;
  readonly last: number;
  /** The client and the firm of the earliest return it stands on. */
  readonly client: string;
  readonly firm: string;
  /** Every pattern it matches, in the order of `PATTERNS`: none where it matches nothing. */
  readonly found: readonly Pattern[];
  readonly separator: Separator;
  /** The most lines a client's record gives the same words: 0 where none has a line break. */
  readonly recordLines: number;
  readonly era: Era;
}

/** A text the chart names, with what its label adds to the quote. */
export interface Notable {
  readonly text: FunderText;
  readonly fact: "none" | "rows" | "characters";
}

export interface Funders {
  /** Every different text, shortest first. */
  readonly texts: readonly FunderText[];
  /** The median length over the texts, each counted once. */
  readonly median: number;
  readonly shortest: FunderText;
  readonly longest: FunderText;
  /** The text on the most client rows. */
  readonly commonest: FunderText;
  readonly notable: readonly Notable[];
  readonly bySeparator: Readonly<Record<Separator, number>>;
  readonly byEra: Readonly<Record<Era, number>>;
  /** What the texts are split by, in words, commonest kind first: each pattern some text matches. */
  readonly splits: readonly string[];
  /** Texts that are a list only by the line breaks of a client's record. */
  readonly recordedOnly: number;
  /** All client rows, those with a text, and those of them on a return for `SINCE` or later. */
  readonly clientRows: number;
  readonly fundedRows: number;
  readonly fundedSince: number;
  /** Client rows whose text shows a line break, and the first and last quarter of their returns. */
  readonly brokenRows: number;
  readonly brokenFirst: number;
  readonly brokenLast: number;
  /** Client names with a text on more than one quarter, and those with the same text on all of them. */
  readonly clients: number;
  readonly unchanged: number;
  /** The earliest quarter of a return whose text names TikTok, or undefined where none does. */
  readonly tiktok: number | undefined;
}

/** Texts the chart quotes beside the shortest, the longest and the commonest, by how each begins. */
const QUOTED: readonly { readonly starts: string; readonly fact: Notable["fact"] }[] = [
  { starts: "Pro bono", fact: "none" },
  { starts: "No funders. Operated by secretariat", fact: "rows" },
  { starts: "BAE Systems, London South BanaBAE Systems", fact: "rows" },
];

/** Every different funder text (211), and the counts the section's sentences state. */
export async function loadFunders(): Promise<Funders> {
  // Two texts are one where they differ only in spacing: a return for the latest quarter can show
  // the line breaks that earlier returns of the same client show as spaces.
  const folded = String.raw`trim(regexp_replace(funded_by, '\s+', ' ', 'g'))`;
  const shown = `(select *, ${folded} as folded from ${TABLE.return_clients} where funded_by is not null)`;
  const [rows, totals] = await Promise.all([
    read<{
      text: Utf8;
      characters: Int32;
      client_rows: Int32;
      returns: Int32;
      client_names: Int32;
      firms: Int32;
      first: Int32;
      last: Int32;
      client: Utf8;
      firm: Utf8;
      numbers: Bool;
      bullets: Bool;
      semicolons: Bool;
      lines: Bool;
      record_lines: Int32;
      commas: Bool;
    }>(
      String.raw`with record as (
  select ${folded} as folded, max(len(string_split(funded_by, chr(10))))::int as record_lines
  from ${TABLE.clients} where contains(funded_by, chr(10)) group by 1
)
select arg_max(funded_by, (contains(funded_by, chr(10)), -length(funded_by), funded_by)) as text,
  length(folded)::int as characters, count(*)::int as client_rows,
  count(distinct (registrant_id, quarter_start, return_no))::int as returns,
  count(distinct client_name)::int as client_names, count(distinct registrant_id)::int as firms,
  min(${quarterSql()}) as first, max(${quarterSql()}) as last,
  arg_min(client_name, (quarter_start, client_name)) as client,
  arg_min(registrant_name, (quarter_start, client_name)) as firm,
  bool_or(regexp_matches(funded_by, '(^|\s)\d+[.)]\s')) as numbers,
  bool_or(contains(funded_by, '•')) as bullets, bool_or(contains(funded_by, ';')) as semicolons,
  bool_or(contains(funded_by, chr(10))) as lines,
  coalesce(any_value(record.record_lines), 0)::int as record_lines,
  bool_or(contains(funded_by, ',')) as commas
from ${shown} left join record using (folded)
group by folded
order by characters, folded`,
      "funder texts",
    ),
    read<{
      client_rows: Int32;
      funded_rows: Int32;
      funded_since: Int32;
      broken_rows: Int32;
      broken_first: Int32;
      broken_last: Int32;
      clients: Int32;
      unchanged: Int32;
      tiktok: Int32;
    }>(
      `select count(*)::int as client_rows, count(funded_by)::int as funded_rows,
  (count(*) filter (where funded_by is not null and quarter_start >= ${quarterDate(SINCE)}))::int as funded_since,
  (count(*) filter (where contains(funded_by, chr(10))))::int as broken_rows,
  coalesce(min(${quarterSql()}) filter (where contains(funded_by, chr(10))), 0) as broken_first,
  coalesce(max(${quarterSql()}) filter (where contains(funded_by, chr(10))), 0) as broken_last,
  (select count(*)::int from (select client_name from ${shown} group by 1
    having count(distinct quarter_start) > 1)) as clients,
  (select count(*)::int from (select client_name from ${shown} group by 1
    having count(distinct quarter_start) > 1 and count(distinct folded) = 1)) as unchanged,
  coalesce(min(${quarterSql()}) filter (where funded_by ilike '%tiktok%'), 0) as tiktok
from ${TABLE.return_clients}`,
      "client rows",
    ),
  ]);
  const texts = rows.map((r, id): FunderText => {
    const matched: Readonly<Record<Pattern, boolean>> = {
      numbers: r.numbers,
      bullets: r.bullets,
      semicolons: r.semicolons,
      lines: r.lines,
      recorded: r.record_lines > 1 && !r.lines,
      commas: r.commas,
    };
    const found = FOUND.filter((p) => matched[p]);
    return {
      id,
      text: r.text,
      characters: r.characters,
      rows: r.client_rows,
      returns: r.returns,
      clientNames: r.client_names,
      firms: r.firms,
      first: r.first,
      last: r.last,
      client: r.client,
      firm: r.firm,
      found,
      separator: found.some((p) => p !== "commas")
        ? "list"
        : found.includes("commas")
          ? "commas"
          : "none",
      recordLines: r.record_lines,
      era: r.first < SINCE ? "before" : "since",
    };
  });
  const [shortest, longest, total] = [texts[0], texts.at(-1), totals[0]];
  if (shortest === undefined || longest === undefined || total === undefined)
    throw new Error("No funder texts");
  const commonest = texts.reduce((most, t) => (t.rows > most.rows ? t : most), shortest);
  const middle = [
    texts[Math.floor((texts.length - 1) / 2)],
    texts[Math.ceil((texts.length - 1) / 2)],
  ];
  const count = (of: (t: FunderText) => boolean): number => texts.filter(of).length;
  const bySeparator = {
    commas: count((t) => t.separator === "commas"),
    list: count((t) => t.separator === "list"),
    none: count((t) => t.separator === "none"),
  };
  return {
    texts,
    median: ((middle[0]?.characters ?? 0) + (middle[1]?.characters ?? 0)) / 2,
    shortest,
    longest,
    commonest,
    notable: [
      { text: shortest, fact: "characters" },
      ...QUOTED.flatMap(({ starts, fact }): Notable[] => {
        const text = texts.find((t) => t.text.startsWith(starts));
        return text === undefined || [shortest, longest, commonest].includes(text)
          ? []
          : [{ text, fact }];
      }),
      { text: commonest, fact: "rows" },
      { text: longest, fact: "characters" },
    ],
    bySeparator,
    byEra: { before: count((t) => t.era === "before"), since: count((t) => t.era === "since") },
    splits: [
      ...new Set(
        (["commas", "semicolons", "bullets", "numbers", "lines", "recorded"] as const)
          .filter((p) => texts.some((t) => t.found.includes(p)))
          .map((p) => PATTERNS[p].splits),
      ),
      ...(bySeparator.none > 0 ? ["nothing"] : []),
    ],
    recordedOnly: count(
      (t) =>
        t.found.includes("recorded") && t.found.every((p) => p === "recorded" || p === "commas"),
    ),
    clientRows: total.client_rows,
    fundedRows: total.funded_rows,
    fundedSince: total.funded_since,
    brokenRows: total.broken_rows,
    brokenFirst: total.broken_first,
    brokenLast: total.broken_last,
    clients: total.clients,
    unchanged: total.unchanged,
    tiktok: total.tiktok === 0 ? undefined : total.tiktok,
  };
}
