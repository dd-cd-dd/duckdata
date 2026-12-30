import { formatCount, formatPercent, formatQuarters, formatShare, plural } from "../format";
import { ORDER, PUBLICATIONS, type Agreement, type Combination } from "./load";

// What the section's heading, the chart, its tooltip and its table say, in one place so they agree.
// Every figure comes from the agreement as loaded: none is typed in.

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
/** A small count as a word, a larger one in figures: "nine", "46". */
export const counted = (n: number): string => NUMBERS[n] ?? formatCount(n);
/** "nine quarters", "one quarter". */
const quarters = (n: number): string => `${counted(n)} ${n === 1 ? "quarter" : "quarters"}`;

/** "nine quarters between 2023 Q1 and 2026 Q1": the quarters compared, which are not every one between. */
export function span({ quarters: compared }: Agreement): string {
  const [first, last] = [compared[0] ?? 0, compared.at(-1) ?? 0];
  return last - first + 1 === compared.length
    ? `${quarters(compared.length)}, ${formatQuarters(first, last)}`
    : `${quarters(compared.length)} between ${formatQuarters(first, last).replace(" to ", " and ")}`;
}

/** How many times the three tables added count a key: "2.9". */
const times = (rows: number, keys: number): string => (rows / keys).toFixed(1);

/** The sentence the chart draws its conclusion with, scoped to the quarters compared. */
export const added = (agreement: Agreement): string =>
  `In these ${quarters(agreement.quarters.length)} the three tables hold ${formatCount(agreement.rows)} rows for ${formatCount(agreement.total)} keys: each counted ${times(agreement.rows, agreement.total)} times.`;

const WHAT = "One declaration, three publications: returns, client pages and quarterly files";
const KEY = "Every key (one firm, one quarter, one exact client name: a firm-client-quarter)";
const ONE_FILING =
  "all three come from one filing, so agreement means three copies match, not that a declaration is true or complete";

export function title(agreement: Agreement | undefined): string {
  if (agreement === undefined)
    return `${WHAT} repeat the same firm-client-quarters, so adding the three tables counts each more than once`;
  const ratio = agreement.rows / agreement.total;
  // "Nearly three times", or the figure where it is not that.
  const often =
    ratio >= 2.75 && ratio < 3
      ? "nearly three times"
      : `${times(agreement.rows, agreement.total)} times`;
  return `${WHAT} agree on ${formatCount(agreement.agreed.keys)} of ${formatCount(agreement.total)} firm-client-quarters, so in those quarters adding the three tables counts each ${often}`;
}

export const deck = (agreement: Agreement | undefined): string =>
  `${KEY} in the ${agreement === undefined ? "quarters" : span(agreement)} that have a whole quarterly file, by which of the register's three publications have it; ${ONE_FILING}.`;

export function note(agreement: Agreement | undefined): string {
  const undated =
    "A return and a client's page show the register as it stands today, a file an earlier state of unknown date, so a difference is not an error in either and cannot be dated.";
  const counts =
    "The lines under the bars count keys that have a property; they are not proven reasons.";
  if (agreement === undefined)
    return `The key is the exact client name, so one client spelt two ways counts as a difference. ${undated} ${counts}`;
  const { coverage, whole } = agreement;
  // Why the other quarters with a return cannot be compared, each cause only where it has a quarter.
  const lacking = [
    {
      n: coverage.unread,
      text: `the files of ${coverage.unreadFrom === coverage.unreadTo ? String(coverage.unreadFrom) : `${String(coverage.unreadFrom)} to ${String(coverage.unreadTo)}`} could not be collected`,
    },
    {
      n: coverage.fragments,
      text: `${counted(coverage.fragments)} later ${coverage.fragments === 1 ? "one is a fragment" : "ones are fragments"}`,
    },
    {
      n: coverage.noFile,
      text: `${quarters(coverage.noFile)} ${coverage.noFile === 1 ? "has" : "have"} none yet`,
    },
  ]
    .filter((cause) => cause.n > 0)
    .map((cause) => cause.text);
  const without = coverage.unread + coverage.noFile;
  return [
    `The key is the exact client name, so one client spelt two ways counts as a difference: real disagreement is smaller than ${formatPercent(agreement.differ / agreement.total)}.`,
    `Only ${counted(agreement.quarters.length)} of the ${formatCount(coverage.quarters)} quarters with returns can be compared${lacking.length === 0 ? "" : `: ${lacking.length > 1 ? `${lacking.slice(0, -1).join(", ")} and ${lacking.at(-1) ?? ""}` : (lacking[0] ?? "")}`}.`,
    `Whole, the three tables hold ${formatCount(whole.rows)} rows for ${formatCount(whole.keys)} keys, ${times(whole.rows, whole.keys)} times: fewer, as ${formatCount(without)} of the ${formatCount(coverage.quarters)} quarters have no file here.`,
    undated,
    counts,
  ].join(" ");
}

/** "On the return and in the quarterly file, not on the client's page". */
export function where(held: Combination["held"]): string {
  const has = ORDER.filter((p) => held[p]).map((p) => PUBLICATIONS[p].place);
  const lacks = ORDER.filter((p) => !held[p]).map((p) => PUBLICATIONS[p].place);
  const text =
    lacks.length === 0
      ? "in all three publications"
      : has.length === 1
        ? `only ${has[0] ?? ""}`
        : `${has.join(" and ")}, not ${lacks.join(" or ")}`;
  return `${text.charAt(0).toUpperCase()}${text.slice(1)}`;
}

/** "Return + file", "File only", "All three": for a table's row and a narrow chart. */
export function brief(held: Combination["held"]): string {
  const has = ORDER.filter((p) => held[p]).map((p) => PUBLICATIONS[p].short);
  if (has.length === ORDER.length) return "All three";
  const text = has.length === 1 ? `${has[0] ?? ""} only` : has.join(" + ");
  return `${text.charAt(0)}${text.slice(1).toLowerCase()}`;
}

/** `keys` of `total` to the tenth of a percent where that tells, and finer for the few: "93.6%", "0.02%". */
export const shareOf = (keys: number, total: number): string =>
  keys / total >= 0.0995 ? formatPercent(keys / total) : formatShare(keys, total);

/** A property that some of a combination's keys have, which may explain where they are missing. */
export interface Cause {
  readonly keys: number;
  readonly text: string;
  /** More for a tooltip or a table than fits under a bar; "" where there is none. */
  readonly detail: string;
  /** Whether it says where a key is missing, and so may stand under a bar; the rest are for the tooltip. */
  readonly under: boolean;
}

/**
 * The properties worth naming for a combination, most keys first. Each is a count of keys that have
 * it, not a proven reason, and one key can have two. Where a key is missing from the file or the
 * return, the commonest is that the other has a client name of its own for the same firm and
 * quarter: nearly always the same client respelt, which the exact-name key cannot tell.
 */
export function causes({ held, counts }: Combination): readonly Cause[] {
  const fromFile = held.file && !held.return;
  return [
    {
      keys: counts.noClientRecord,
      text: "the name matches no client record, so no page",
      detail: "",
      under: true,
      applies: held.return && !held.page,
    },
    {
      keys: counts.pageElsewhere,
      text: "the client's page lists the firm in other quarters only",
      detail: "",
      under: true,
      applies: held.return && !held.page,
    },
    {
      keys: counts.fileNamesAnother,
      text: "the file has a different client name for the same firm and quarter",
      detail: "a name the return lacks",
      under: true,
      applies: !held.file,
    },
    {
      keys: counts.returnNamesAnother,
      text: "the return has a different client name for the same firm and quarter",
      detail: "a name the file lacks",
      under: true,
      applies: !held.return,
    },
    {
      keys: counts.fundersShown,
      text: "the return shows a Funded by block",
      detail: "",
      under: false,
      applies: held.return && !held.page && !held.file,
    },
    {
      keys: counts.noProfile,
      text: "the firm has no profile",
      detail: `${plural(counts.noProfileFirms, "entry", "entries")}${counts.test > 0 ? ", the Registrar's test row among them" : ""}`,
      under: true,
      applies: fromFile,
    },
    {
      keys: counts.nil,
      text: "the firm's return now says nil",
      detail: "",
      under: true,
      applies: fromFile,
    },
  ]
    .filter((cause) => cause.applies && cause.keys > 0)
    .map(({ keys, text, detail, under }) => ({ keys, text, detail, under }))
    .toSorted((a, b) => b.keys - a.keys);
}

/** The two commonest of them as one line under a bar: "the firm has no profile (136); …". */
export const causeLine = (combination: Combination): string =>
  causes(combination)
    .filter((cause) => cause.under)
    .slice(0, 2)
    .map((cause) => `${cause.text} (${String(cause.keys)})`)
    .join("; ");
