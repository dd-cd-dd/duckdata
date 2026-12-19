import type { Float64, Int32 } from "apache-arrow";
import { fetched } from "../../access";
import { ink, palette } from "../../palette";
import { formatPercent } from "./format";

// What more than one chart shares: the years the lake holds, read once per page from the filers
// table (2 MB), and the words every chart uses for lenders and decisions. Every chart reads with
// `fetched`, which downloads the columns a query names in parallel: a query must spell them out.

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

/** Every year HMDA holds, oldest first: a few seconds, most of it starting the engine. */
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
export async function loadLatestYear(): Promise<number> {
  const latest = (await loadYears()).at(-1);
  if (latest === undefined) throw new Error("lake.data.ffiec.hmda.filers holds no years");
  return latest.year;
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
 * derived from the supervisor and the name (kindSql). Colours as the business-models chart gives
 * its supervisor groups: orange for the non-bank mortgage companies, blue for credit unions, grey for
 * banks. In LENDER_KINDS order everywhere: the order the two context charts stack them in.
 */
export type LenderKind = "nonbank" | "bank" | "credit_union";

export const LENDER_KINDS: Readonly<
  Record<
    LenderKind,
    {
      readonly label: string;
      readonly plural: string;
      readonly gloss: string;
      readonly fill: string;
    }
  >
> = {
  nonbank: {
    label: "Non-bank lender",
    plural: "Non-bank lenders",
    gloss:
      "Mortgage companies and other lenders that take no deposits, including those a bank owns",
    fill: palette.categorical[2],
  },
  bank: {
    label: "Bank",
    plural: "Banks",
    gloss: "Banks, savings banks and thrifts, of every size",
    fill: ink.mixed,
  },
  credit_union: {
    label: "Credit union",
    plural: "Credit unions",
    gloss: "Credit unions, of every size",
    fill: palette.categorical[0],
  },
};
export const LENDER_KIND_ORDER: readonly LenderKind[] = ["nonbank", "bank", "credit_union"];
export const isLenderKind = (value: string): value is LenderKind => value in LENDER_KINDS;

/** How the lender type is derived, for a chart's small print. */
export const LENDER_KIND_NOTE =
  "Lender type is derived from the filer's federal supervisor and its name: the NCUA supervises credit unions and HUD mostly non-bank mortgage companies, but the CFPB supervises the largest lenders of every kind, so for those, for the few bank-owned mortgage companies under a bank regulator and for the few dozen small credit unions under HUD, the name decides.";

/**
 * The SQL for a filer's LenderKind from its agency and respondent_name columns (pass them as the
 * query names them, "f.agency"). A credit union by its supervisor (the NCUA) or its name, first:
 * HUD files for a few dozen small ones, Puerto Rico's cooperativas among them, but not for the
 * credit-union mortgage companies. Then HUD's are non-banks; under a bank regulator a name saying
 * mortgage, lending, LLC... and not bank is a bank-owned mortgage company; under the CFPB (the
 * largest of every kind, and from 2025 data non-banks that moved from HUD) the name decides. RE2
 * has no lookahead: 'bank($|[^e])' keeps "bankers" out.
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

/** Short words kept in capitals when a shouting name is put into title case. */
const UPPER = new Set([
  "US",
  "NA",
  "EQ",
  "FSB",
  "SSB",
  "CMG",
  "DHI",
  "NFM",
  "USAA",
  "PNC",
  "TD",
  "BMO",
  "HSBC",
  "UBS",
]);
/** Short words put in lower case inside a name. */
const LOWER = new Set(["AND", "OF", "THE", "FOR", "AT"]);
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
