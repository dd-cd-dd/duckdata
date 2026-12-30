import { quarterStart, quarterYear } from "../data";
import { MONTHS, formatCount, formatPercent, formatQuarterMonths } from "../format";
import { level, type Change, type Changes } from "./load";

// The section's sentences, written from the changes the chart draws: the register is rewritten in
// place, so a figure typed in here would drift from the bars at the next crawl. Each takes no model
// while the data loads and then says only what needs no figure.

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
const word = (n: number): string => NUMBERS[n] ?? formatCount(n);
const listed = (items: readonly string[]): string =>
  items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1) ?? ""}`;
/** A change as a size, its direction left to the word beside it: "22%". */
const size = (fraction: number, digits = 0): string => formatPercent(Math.abs(fraction), digits);
const span = (changes: readonly number[]): string => {
  const sizes = changes.map(Math.abs);
  const [low, high] = [size(Math.min(...sizes)), size(Math.max(...sizes))];
  return low === high ? low : `${low} to ${high}`;
};
/** "three of the four largest falls", or "the three largest rises" where none comes between. */
const among = (picked: readonly Change[], ranked: readonly Change[], what: string): string => {
  const reach = Math.max(...picked.map((c) => ranked.indexOf(c))) + 1;
  return reach === picked.length
    ? `the ${word(reach)} largest ${what}`
    : `${word(picked.length)} of the ${word(reach)} largest ${what}`;
};
const months = (quarter: number): string =>
  `${MONTHS[(quarter % 4) * 3] ?? ""} to ${MONTHS[(quarter % 4) * 3 + 2] ?? ""}`;

/** The elections measured like the other quarters, and those measured from first returns. */
const sorted = (model: Changes) => ({
  clean: model.runs.filter((r) => !r.campaign.fromFirst),
  first: model.runs.filter((r) => r.campaign.fromFirst),
});

export function title(model: Changes | undefined): string {
  const plain =
    "In the quarter of a general-election campaign the same firms named fewer clients, and in the quarter after more";
  if (model === undefined) return plain;
  const { clean } = sorted(model);
  // The sentence holds only while every campaign quarter is a fall and every quarter after a rise.
  return clean.length < 2 || clean.some((r) => r.campaign.change >= 0 || r.after.change <= 0)
    ? plain
    : `In the campaign quarters of the last ${word(clean.length)} general elections the same firms named ${span(clean.map((r) => r.campaign.change))} fewer clients, and in the quarter after ${span(clean.map((r) => r.after.change))} more`;
}

export function deck(model: Changes | undefined): string {
  const what =
    "Change in the number of clients named from one quarter to the next since 2015, among firms with a return in both, a firm's first return never being the earlier of the two.";
  if (model === undefined) return what;
  const { clean, first } = sorted(model);
  const falls = model.changes.toSorted((a, b) => a.change - b.change);
  const ranks =
    clean.length === 0
      ? ""
      : ` Those ${word(clean.length * 2)} quarters are ${among(
          clean.map((r) => r.campaign),
          falls,
          "falls",
        )} and ${among(
          clean.map((r) => r.after),
          falls.toReversed(),
          "rises",
        )} of the ${formatCount(model.changes.length)}.`;
  const outlined = first
    .map(
      (r) =>
        ` The ${String(quarterYear(r.campaign.quarter))} campaign, outlined, can only be measured from the firms' first returns: ${size(r.campaign.change)} ${r.campaign.change < 0 ? "fewer" : "more"} clients, then ${size(r.after.change)} ${r.after.change < 0 ? "fewer" : "more"}.`,
    )
    .join("");
  return `${what}${ranks}${outlined}`;
}

export function note(model: Changes | undefined): string {
  const timing =
    "The election dates are typed into the chart, not read from the register, and the link is one of timing only: a return has no dates, subjects or counts, so the chart cannot say whether less lobbying was done, whether there was nobody to lobby, or what happened on which side of polling day.";
  if (model === undefined) return timing;
  const { first } = sorted(model);
  const late = model.runs
    .filter((r) => r.election.polled >= quarterStart(r.campaign.quarter + 1))
    .map(
      (r) =>
        ` In ${String(quarterYear(r.campaign.quarter))} polling day fell ${word(r.election.polled - quarterStart(r.campaign.quarter + 1) + 1)} days into the quarter after the campaign's.`,
    )
    .join("");
  const others = model.changes.filter((c) => c.flag === "other");
  const deepest = others.toSorted((a, b) => a.change - b.change)[0];
  const shallower = model.runs.filter(
    (r) => deepest !== undefined && r.campaign.change > deepest.change,
  );
  const unprompted =
    deepest === undefined || deepest.change >= 0
      ? ""
      : ` ${formatQuarterMonths(deepest.quarter)} fell ${size(deepest.change, 1)} with no election${
          shallower.length === 0
            ? ""
            : `, more than the campaign ${shallower.length === 1 ? "quarter" : "quarters"} of ${listed(shallower.map((r) => String(quarterYear(r.campaign.quarter))))}`
        }.`;
  const levels =
    model.runs.length === 0
      ? ""
      : ` The rises start from a lowered quarter: against the quarter before the campaign, the firms of each fall stood at ${listed(model.runs.map((r) => formatPercent(level(r), 0)))} in the quarter after.`;
  const thin = first
    .filter((r) => r.campaign.change < 0)
    .map((r) => {
      const season = others.filter((c) => c.quarter % 4 === r.after.quarter % 4);
      const usual = season.reduce((sum, c) => sum + c.change, 0) / season.length;
      return ` The ${String(quarterYear(r.campaign.quarter))} fall rests on ${formatCount(r.campaign.firms)} firms measured from their first return, a first return being for the three months before a firm applied, and one firm accounts for ${formatCount(r.campaign.largestLoss)} of the net loss of ${formatCount(r.campaign.before - r.campaign.after)} clients${
        season.length === 0
          ? ""
          : `; the ${size(r.after.change)} ${r.after.change < 0 ? "fall" : "rise"} after it compares with ${formatPercent(usual, 0)} on average in the ${word(season.length)} other ${months(r.after.quarter)} quarters`
      }.`;
    })
    .join("");
  const compared =
    model.runs.length === 0
      ? ""
      : ` Only firms that still have a profile are compared (${listed(model.runs.map((r) => formatCount(r.campaign.firms)))} at the ${word(model.runs.length)} elections); a client named by two firms counts twice.`;
  return `${timing}${late}${unprompted}${levels}${thin}${compared}`;
}
