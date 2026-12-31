import { SURVIVORSHIP_POINTER } from "../data";
import { formatCount, formatPercent, formatPercentWhole, formatQuarter, inWords } from "../format";
import type { Quarter, Register } from "./load";

/** What Policy Connect's return said for a quarter: "a nil return" or its count of names. */
export const said = (q: Quarter): string =>
  q.nil ? "a nil return" : `${formatCount(q.policyConnect)} names`;

export const finding = ({ plateau, arrival }: Register): string =>
  `For ${inWords(plateau.quarters)} quarters from ${formatQuarter(arrival.at.quarter)}, Policy Connect alone made ${formatPercentWhole(plateau.low)} to ${formatPercentWhole(plateau.high)} of client declarations`;

export const DECK =
  "Client declarations on the returns the data still holds, by quarter since 2015, Policy Connect's apart from every other firm's; a declaration is one client name on one firm's return for one quarter.";

export const NOTE = `Policy Connect seems to list the paying members of the parliamentary groups it runs: an inference from the names. Early quarters are undercounted and Policy Connect's share overstated, as ${SURVIVORSHIP_POINTER}.`;

/** Above the table: what the rows count and which quarters the title means. */
export function words({ quarters, arrival, plateau }: Register): string[] {
  /** The quarter that ends the title's run, where the data has one. */
  const ended = quarters.find((q) => q.quarter === plateau.to + 1 && !q.missing);
  return [
    `A declaration is one client name on one firm's return for one quarter. The ${inWords(plateau.quarters)} quarters of the title are the unbroken run from ${formatQuarter(arrival.at.quarter)} in which Policy Connect's share is over ${formatPercentWhole(plateau.over)}${ended === undefined ? "" : `; for ${formatQuarter(ended.quarter)} it is ${formatPercent(ended.share)}`}.`,
  ];
}
