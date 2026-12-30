import { formatCount, formatFinancialYear, formatGbp, formatQuarter, plural } from "../format";
import type { Coverage } from "./load";
import { monthOf, months, quarterOfDay, shortfall, unnamedPenalties } from "./rows";

// The section's sentences, written from what the chart draws: a profile is rewritten in place and
// a file may become readable, so a figure typed in here could disagree with the rows at the next
// crawl. Each takes no coverage while the data loads and then says only what needs no figure.

const LEAD = "What each source can speak for";
/** Not in the lake: the government's response to the Ethics and Integrity Commission. */
const TO_CHANGE =
  "The last band lists what the Act does not ask for today: the government said on 16 December 2026 that it will require the subject matter by regulations, and gave no date.";

export function title(c: Coverage | undefined): string {
  if (c === undefined)
    return `${LEAD}: returns for nearly every quarter, but only from firms whose profile survives; bulk files for a minority of quarters; leaving days for recent leavers only; penalties named in the accounts for the first years only`;
  // The quarters whose returns were due at the crawl, and the bulk files the Registrar lists.
  const due = c.quarters.filter((q) => q.quarter < quarterOfDay(c.crawled));
  const listed = c.quarters.filter((q) => q.file !== "none");
  const held = listed.filter((q) => q.file !== "unreadable");
  const fragments = held.filter((q) => q.file === "fragment").length;
  const last = c.penalties.at(-1);
  return [
    `${LEAD}: returns for ${formatCount(due.filter((q) => q.firmsFiling > 0).length)} of ${plural(due.length, "quarter")}, but only from firms whose profile survives`,
    `bulk files for ${formatCount(held.length)} of the ${formatCount(listed.length)} quarters listed${fragments > 0 ? `, ${formatCount(fragments)} of them fragments` : ""}`,
    `leaving days from ${monthOf(c.earliestCeased)}`,
    ...(last === undefined ? [] : [`penalties named in the accounts to ${monthOf(last.day)}`]),
  ].join("; ");
}

export function deck(c: Coverage | undefined): string {
  const span =
    c === undefined
      ? "since 2015"
      : `from ${formatQuarter(c.quarters[0].quarter)} to ${formatQuarter(c.quarters[0].quarter + c.quarters.length - 1)}`;
  return `The thirteen tables of the register on one axis, a column for each quarter ${span}: where each holds rows, which files are listed but cannot be read, and under them what no table holds; a filled cell says there are rows, not that they are complete.`;
}

export function note(c: Coverage | undefined): string {
  const survive =
    "The returns and client pages show only firms whose profile still exists, and as they read today, not as filed";
  const files =
    "Registration days are likewise those of surviving profiles. No register file is dated: each stands at the day of its newest record, an inference, and the yearly files that cannot be read stand at mid-year.";
  if (c === undefined) return `${survive}. ${files} ${TO_CHANGE}`;
  const short = shortfall(c);
  // The fragment that holds the most of the quarter before it, where that is more than of its own.
  const stray = c.quarters
    .filter((q) => q.file === "fragment" && q.filePrevious > q.fileOwn)
    .toSorted((a, b) => b.filePrevious - b.fileOwn - (a.filePrevious - a.fileOwn))[0];
  const last = c.penalties.at(-1);
  const since = unnamedPenalties(c);
  const went = [
    ...(since.collected === undefined
      ? []
      : [
          `${formatGbp(since.collected.pounds)} collected in ${formatFinancialYear(since.collected.year)}`,
        ]),
    ...(since.issued === undefined
      ? []
      : [
          `${formatCount(since.issued.penalties)} issued in ${formatFinancialYear(since.issued.year)}`,
        ]),
  ];
  return [
    short === undefined
      ? `${survive}.`
      : `${survive}: ${plural(short.firms, "firm")} have a return for ${months(short.quarter)}, when the official register had ${formatCount(short.registrants)}.`,
    files,
    ...(stray === undefined
      ? []
      : [
          `A fragment may not even hold its own quarter: of the ${formatCount(stray.fileRows)} rows of the ${formatQuarter(stray.quarter)} file, ${formatCount(stray.fileOwn)} are on the same firm's return for that quarter and ${formatCount(stray.filePrevious)} on its return for ${formatQuarter(stray.quarter - 1)}.`,
        ]),
    ...(last === undefined || went.length === 0
      ? []
      : [
          `Penalties went on after ${monthOf(last.day)} (${went.join(", ")}), but later statements name no firm: those to 2023-24 point to the Registrar's own site, which was not read.`,
        ]),
    TO_CHANGE,
  ].join(" ");
}
