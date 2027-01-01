import { countryName } from "../data";
import { formatCount } from "../format";
import type { Group } from "./load";

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
/** "three", "nine", "12". */
export const inWords = (n: number): string => NUMBERS[n] ?? formatCount(n);

/** The country of a head inside a sentence: "the United Kingdom", "Germany". */
export const inSentence = (code: string): string =>
  `${["GB", "US"].includes(code) ? "the " : ""}${countryName(code)}`;

/** What the picked group is, in a sentence or two over its drawing. */
export function reading({ head, entities, levels, managed }: Group): string {
  const countries = new Set([head, ...entities].map((e) => e.country)).size;
  const funds = entities.filter((e) => e.place === "fund").length;
  const abroad = entities.filter((e) => e.place === "abroad").length;
  const deepest = entities.filter((e) => e.level === levels).length;
  const rest = entities.length - funds;
  const most =
    funds > rest
      ? `${formatCount(funds)} are funds`
      : `${formatCount(abroad)}${funds === 0 ? "" : ` of the ${formatCount(rest)} that are not funds`} are outside ${inSentence(head.country)}`;
  // A manager with nothing in its accounts. Not all the funds are its own to run: some sub-funds of
  // an umbrella it manages name another manager, or none.
  const last = head.children.every((c) => c.above?.tie !== "D")
    ? `${formatCount(managed)} name it as their manager, and none as a parent.`
    : deepest === 1
      ? "The heavy line is the longest way down."
      : `The heavy line leads to one of the ${inWords(deepest)} furthest down.`;
  return `In ${inWords(countries)} countries and territories; ${most}. ${last}`;
}
