import { POLICY_CONNECT, quarterYear } from "../data";
import { formatCount, formatDay, formatPercent, formatQuarter, plural } from "../format";
import type { Register, Step } from "./load";

// The section's sentences, written from what the chart draws: a return is rewritten in place, so a
// figure typed in here could come to disagree with the bands at the next crawl. Each takes no
// register while the data loads and then says only what needs no figure.

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
const YEAR = String(quarterYear(POLICY_CONNECT.from));

/** What Policy Connect's return said the quarter before: "a nil return", "no clients" or a count. */
export const was = (step: Step): string =>
  step.before.policyConnectNil
    ? "a nil return"
    : step.before.policyConnect === 0
      ? "no clients"
      : formatCount(step.before.policyConnect);

/** A run of quarters, in years where it comes to whole or half years: "two and a half years". */
const lasting = (quarters: number): string =>
  quarters >= 8 && quarters % 2 === 0
    ? `${NUMBERS[Math.floor(quarters / 4)] ?? formatCount(Math.floor(quarters / 4))}${quarters % 4 === 0 ? "" : " and a half"} years`
    : plural(quarters, "quarter");

export const DECK =
  "Client rows on the quarterly returns of the Register of Consultant Lobbyists by quarter since 2015, Policy Connect's apart from all other firms': a row is one client named by one firm for one quarter, whatever was done for it, so neither band measures lobbying or money.";

export function title(register: Register | undefined): string {
  const [who, whose] = ["One firm, Policy Connect,", "the client rows the register still shows"];
  if (register === undefined)
    return `${who} began to name hundreds of clients in one quarter of ${YEAR}, and for years nearly half ${whose} were its own`;
  const { arrival, plateau } = register;
  // "Nearly half" of all the rows of those quarters, or the figure where it is not that.
  const part =
    plateau.share > 0.45 && plateau.share <= 0.5
      ? "nearly half"
      : `${formatPercent(plateau.share, 0)} of`;
  return `${who} went from ${was(arrival)} to ${formatCount(arrival.at.policyConnect)} clients in one quarter of ${YEAR}, and for ${lasting(plateau.to - arrival.at.quarter + 1)} ${part} ${whose} were its own`;
}

export function note(register: Register | undefined): string {
  const skewed =
    "so the grey band is too low in the early years and rises too steeply, which is not the growth of lobbying, and Policy Connect's share of the rows is too high";
  const inferred =
    "That its clients are the paying members of the parliamentary groups it runs, and that a ruling by the Registrar in 2017 made it list them, are inferences from the timing";
  if (register === undefined)
    return `Firms that left the register in its first years are gone from it with all their returns, ${skewed}. ${inferred}.`;
  const { arrival, fall, election, official, names } = register;
  const most = Math.max(
    ...register.quarters.filter((q) => q.quarter < arrival.at.quarter).map((q) => q.policyConnect),
  );
  return [
    `Firms that left the register before ${formatDay(register.earliestCeased)} are gone from it with all their returns, ${skewed}: ${plural(official.here, "firm")} have a return here for ${formatQuarter(official.quarter)}, against an official ${formatCount(official.registrants)} on the register at ${formatDay(official.day)}.`,
    `Before ${formatQuarter(arrival.at.quarter)} Policy Connect named at most ${plural(most, "client")} a quarter.`,
    `${inferred}; why its list fell from ${formatQuarter(fall.at.quarter)} is not in the data.`,
    `${formatCount(names.shared)} of its ${formatCount(names.all)} client names are also named by another firm, so leaving the firm out does not leave those organisations out.`,
    `A general election was called in ${formatQuarter(election.at.quarter)}, a date typed in, not read from the register: ${plural(election.at.filed, "firm")} filed a return for that quarter against ${formatCount(election.before.filed)} for the one before, ${formatCount(election.at.nil)} of them nil against ${formatCount(election.before.nil)}.`,
  ].join(" ");
}
