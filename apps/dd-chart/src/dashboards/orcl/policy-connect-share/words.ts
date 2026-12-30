import { SURVIVORSHIP_POINTER } from "../data";
import { formatCount, formatPercent, formatPercentWhole, formatQuarter } from "../format";
import type { Quarter, Register } from "./load";

// The section's sentences. Those with a figure are written from what the chart draws: a return is
// rewritten in place, so a figure typed in here could come to disagree with the bands at the next
// reading of the register.

const NUMBERS = [
  "no",
  "one",
  "two",
  "three",
  "four",
  "five",
  "six",
  "seven",
  "eight",
  "nine",
  "ten",
  "eleven",
  "twelve",
];

/** A small count in words: "ten". */
const counted = (count: number): string => NUMBERS[count] ?? formatCount(count);

/** "a, b and c". */
const listed = (parts: readonly string[]): string =>
  parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1) ?? ""}`;

/** What Policy Connect's return said for a quarter: "a nil return" or its count of names. */
export const said = (q: Quarter): string =>
  q.nil ? "a nil return" : `${formatCount(q.policyConnect)} names`;

/** The title's four figures as they stood on 21 Dec 2026, for the time before the data is read. */
const HELD = { quarters: 10, from: "2017 Q3", low: 0.42, high: 0.5 } as const;
export function title(register: Register | undefined): string {
  const { quarters, from, low, high } =
    register === undefined
      ? HELD
      : { ...register.plateau, from: formatQuarter(register.arrival.at.quarter) };
  return `For ${counted(quarters)} quarters from ${from}, Policy Connect alone made ${formatPercentWhole(low)} to ${formatPercentWhole(high)} of client declarations`;
}

/** The heading where the data could not be read: what the chart would show, and no finding. */
export const UNREAD = "Policy Connect's share of client declarations by quarter since 2015";

export const DECK =
  "Client declarations on the returns the data still holds, by quarter since 2015, Policy Connect's apart from every other firm's; a declaration is one client name on one firm's return for one quarter.";

export const NOTE = `Policy Connect seems to list the paying members of the parliamentary groups it runs: an inference from the names. Early quarters are undercounted and Policy Connect's share overstated, as ${SURVIVORSHIP_POINTER}.`;

/**
 * What the title, deck and note have no room for. Above the table: what was counted and which
 * quarters the title means. Under it: the firm's list in full, and the series without it.
 */
export function words(register: Register): { caption: string[]; detail: string[] } {
  const { quarters, arrival, plateau, earlier, all, kept, latest, misdated } = register;
  const [first] = quarters;
  /** The quarter that ends the title's run, where the data has one. */
  const ended = quarters.find((q) => q.quarter === plateau.to + 1 && !q.missing);
  return {
    caption: [
      `Every declaration in the data is counted once, ${formatCount(all.declarations)} in all, and a quarter's share is Policy Connect's part of the declarations on the returns the data still holds for it.${misdated.declarations === 0 ? "" : ` ${formatQuarter(misdated.quarter)} includes ${formatCount(misdated.declarations)} declarations of ${counted(misdated.lists)} lists that look misdated (left out of chart 7).`}`,
      `The ${counted(plateau.quarters)} quarters of the title are the unbroken run from ${formatQuarter(arrival.at.quarter)} in which its share is over ${formatPercentWhole(plateau.over)}${ended === undefined ? "" : `; for ${formatQuarter(ended.quarter)} it is ${formatPercent(ended.share)}`}.`,
    ],
    detail: [
      `Before ${formatQuarter(arrival.at.quarter)} Policy Connect named at most ${formatCount(earlier.most)} clients a quarter${earlier.nil.length === 0 ? "" : ` and filed a nil return for ${listed(earlier.nil.map(formatQuarter))}`}. Over all quarters ${formatCount(all.policyConnect)} of the ${formatCount(all.declarations)} declarations (${formatPercent(all.policyConnect / all.declarations)}) are its own, under ${formatCount(all.names)} client names, ${formatCount(all.shared)} of them also named, letter for letter, by another firm.`,
      `Its list is a standing one: ${formatPercent(kept.policyConnect.share)} of its declarations are on its next return, against ${formatPercent(kept.others.share)} for all other firms (counted where the firm filed for the next quarter${kept.noNext.length === 0 ? "" : `; ${listed(kept.noNext.map(formatQuarter))}, which have no next quarter here, are left out`}).`,
      ...(first === undefined
        ? []
        : [
            `Without Policy Connect, the other firms' declarations run from ${formatCount(first.others)} for ${formatQuarter(first.quarter)} to ${formatCount(latest.others)} for ${formatQuarter(latest.quarter)}; part of that rise is firms missing from the early quarters (chart 1).`,
          ]),
    ],
  };
}
