import type { Float64, Int32 } from "apache-arrow";
import { fetched } from "../../access";
import { palette } from "../../palette";
import { formatPercent } from "./format";

// What more than one chart shares: the years the lake holds, read once per page from the filers
// table, and the words every chart uses for lenders and decisions.

/** One activity year of the filers table, one row per lender. */
export interface Year {
  readonly year: number;
  /** Lenders that filed. */
  readonly filers: number;
  /** Every record they filed (lar_count): applications, denials, withdrawals, purchased loans. */
  readonly records: number;
  /** Records filed by the ten, and the hundred, lenders that filed the most. */
  readonly top10: number;
  readonly top100: number;
  /** The median lender's records. */
  readonly median: number;
}

let years: Promise<readonly Year[]> | undefined;

/** Every year HMDA holds, oldest first. */
export const loadYears = (): Promise<readonly Year[]> =>
  (years ??= (async () => {
    const rows = await fetched<{
      year: Int32;
      filers: Int32;
      records: Float64;
      top10: Float64;
      top100: Float64;
      median: Float64;
    }>(`with f as (
  select activity_year, lar_count,
    row_number() over (partition by activity_year order by lar_count desc, lei) as rank
  from lake.data.ffiec.hmda.filers
)
select activity_year::int as year, count(*)::int as filers, sum(lar_count)::double as records,
  sum(lar_count) filter (where rank <= 10)::double as top10,
  sum(lar_count) filter (where rank <= 100)::double as top100, median(lar_count)::double as median
from f group by all order by year`);
    if (rows.length === 0) throw new Error("lake.data.ffiec.hmda.filers holds no years");
    return rows;
  })());

/** The newest year HMDA holds: what every one-year chart reads. */
export const loadLatestYear = async (): Promise<number> =>
  Math.max(...(await loadYears()).map((y) => y.year));

/** A year of the filers table, and what a chart reads for it, undefined until it has. */
export interface YearOf<T> extends Year {
  readonly data: T | undefined;
}

/**
 * Reads every year with one `read` each, all at once, so each can be drawn as it lands: `show` gets
 * every year, oldest first, each time one does. The newest is asked for first.
 */
export async function loadEachYear<T>(
  read: (year: number) => Promise<T>,
  show: (years: readonly YearOf<T>[]) => void,
): Promise<readonly YearOf<T>[]> {
  let all: readonly YearOf<T>[] = (await loadYears()).map((y) => ({ ...y, data: undefined }));
  await Promise.all(
    all.toReversed().map(async ({ year }) => {
      const data = await read(year);
      all = all.map((y) => (y.year === year ? { ...y, data } : y));
      show(all);
    }),
  );
  return all;
}

/** filers.agency: the lender's federal supervisor, which is not its type. */
export const AGENCIES = {
  hud: "HUD",
  cfpb: "CFPB",
  ncua: "NCUA",
  fdic: "FDIC",
  occ: "OCC",
  frb: "Federal Reserve",
} as const;
export type Agency = keyof typeof AGENCIES;
export const isAgency = (value: string): value is Agency => value in AGENCIES;

/**
 * What a lender is, as far as the filing can tell: filers carry no bank or non-bank flag, so it is
 * derived from the supervisor and the name (kindSql). One colour each in every chart that names them.
 */
export type LenderKind = "nonbank" | "bank" | "credit_union";

export const LENDER_KINDS: Readonly<
  Record<LenderKind, Readonly<Record<"label" | "plural" | "gloss" | "fill", string>>>
> = {
  nonbank: {
    label: "Non-bank lender",
    plural: "Non-bank lenders",
    gloss:
      "Mortgage companies and other lenders that take no deposits, including those a bank owns",
    fill: palette.categorical[4],
  },
  bank: {
    label: "Bank",
    plural: "Banks",
    gloss: "Banks, savings banks and thrifts, of every size",
    fill: palette.categorical[1],
  },
  credit_union: {
    label: "Credit union",
    plural: "Credit unions",
    gloss: "Credit unions, of every size",
    fill: palette.categorical[0],
  },
};
/** The order every chart stacks and lists them in. */
export const LENDER_KIND_ORDER: readonly LenderKind[] = ["nonbank", "bank", "credit_union"];
/** The colour key of the lender types. */
export const LENDER_KEY = LENDER_KIND_ORDER.map((k) => ({
  label: LENDER_KINDS[k].plural,
  colour: LENDER_KINDS[k].fill,
  gloss: LENDER_KINDS[k].gloss,
}));
export const isLenderKind = (value: string): value is LenderKind => value in LENDER_KINDS;

/**
 * The SQL for a filer's LenderKind from its agency and respondent_name columns, named as the query
 * names them. HUD files for a few dozen small credit unions, so their names are tested first. Under
 * a bank regulator a name saying mortgage, lending, LLC... and not bank is a bank-owned mortgage
 * company; under the CFPB (the largest of every kind) the name decides. RE2 has no lookahead:
 * 'bank($|[^e])' keeps "bankers" out.
 */
export const kindSql = (agency: string, name: string): string => `case
  when ${agency} = 'ncua' or (regexp_matches(${name}, '(?i)credit uni|\\bfcu\\b|cooperativa|coop\\b')
    and not regexp_matches(${name}, '(?i)mortgage')) then 'credit_union'
  when ${agency} = 'hud' then 'nonbank'
  when ${agency} in ('fdic', 'occ', 'frb') then case
    when regexp_matches(${name}, '(?i)mortgage|\\bmtg\\b|lending|home loan|funding|\\bllc\\b|finance|financial')
      and not regexp_matches(${name}, '(?i)bank($|[^e])|banc|savings|\\bfsb\\b|\\bn\\.?\\s?a\\.?$|building (&|and) loan')
    then 'nonbank' else 'bank' end
  when regexp_matches(${name}, '(?i)bank($|[^e])|\\bbk\\b|banc|savings|\\bfsb\\b|\\bssb\\b|trust co|\\bn\\.?\\s?a\\.?$|national association|cbna|federal$|building (&|and) loan') then 'bank'
  else 'nonbank' end`;

/** Records the CFPB counts as decided: the denominator of a denial rate. */
export const DECIDED = "action_taken in ('originated', 'approved_not_accepted', 'denied')";

/** Decided applications, and the denied among them. */
export interface Decisions {
  readonly decided: number;
  readonly denied: number;
}

/** denied / decided, 0 to 1; undefined where nothing was decided. */
export const denialRate = (d: Decisions): number | undefined =>
  d.decided === 0 ? undefined : d.denied / d.decided;

/** A denial rate to one decimal: "27.8%"; "–" where nothing was decided. */
export function formatDenialRate(d: Decisions): string {
  const r = denialRate(d);
  return r === undefined ? "–" : formatPercent(r, 1);
}

/** Words kept in capitals when a shouting name is put into title case, and words put in lower case. */
const UPPER = new Set("US NA EQ FSB SSB CMG DHI NFM USAA PNC TD BMO HSBC UBS".split(" "));
const LOWER = new Set("AND OF THE FOR AT".split(" "));
const SUFFIX =
  /[,.\s]+(llc|l\.l\.c|inc|incorporated|corp|corporation|company|co|ltd|lp|na|n\.a|national association|fsb|ssb|f\.s\.b)\.?$/i;

/**
 * A filer's name as a reader would say it: legal suffixes dropped ("Rocket Mortgage", not "ROCKET
 * MORTGAGE, LLC"), and an all-capital name given the mixed-case spelling of one of the lender's
 * `others` names where it has one ("CrossCountry Mortgage"), else title case keeping initialisms.
 */
export function tidyName(name: string, others: readonly string[] = []): string {
  const strip = (raw: string): string => {
    let short = raw.trim();
    for (let cut = short.replace(SUFFIX, ""); cut !== short && cut.length > 2;)
      [short, cut] = [cut, cut.replace(SUFFIX, "")];
    return short;
  };
  const short = strip(name);
  if (short !== short.toUpperCase()) return short;
  const spelled = others
    .map(strip)
    .find((o) => o.toLowerCase() === short.toLowerCase() && o !== o.toUpperCase());
  return (
    spelled ??
    short
      .split(" ")
      .map((w, i) =>
        UPPER.has(w.replace(/[^A-Z]/g, ""))
          ? w
          : i > 0 && LOWER.has(w)
            ? w.toLowerCase()
            : w.charAt(0) + w.slice(1).toLowerCase(),
      )
      .join(" ")
  );
}
