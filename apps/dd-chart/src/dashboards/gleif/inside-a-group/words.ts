import { countryName } from "../data";
import { formatCount } from "../format";
import type { Entity, Group } from "./load";

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
/** "three", "nine", "12". */
export const inWords = (n: number): string => NUMBERS[n] ?? formatCount(n);

/** "the United Kingdom", "Germany": a country inside a sentence. */
export const inSentence = (code: string): string =>
  ["GB", "US", "NL", "PH", "AE", "KY", "VG", "BS", "MH"].includes(code)
    ? `the ${countryName(code)}`
    : countryName(code);

/** The country whose law an entity was formed under, in words. */
export const countryOf = (entity: Entity): string =>
  entity.country === "" ? "Country not stated" : countryName(entity.country);

/** What the picked group is, in a sentence or two over its drawing. */
export function reading(group: Group): string {
  const { label, head, entities, levels, countries, count, managed, atDeepest } = group;
  const name = label.split(",")[0] ?? label;
  const all = `${name}: ${formatCount(entities.length)} entities under the head, in ${inWords(countries)} countries and territories, on ${inWords(levels)} levels`;
  const rest = entities.length - count.fund;
  const most =
    count.fund > rest
      ? `${formatCount(count.fund)} are funds`
      : `${formatCount(count.abroad)}${count.fund === 0 ? "" : ` of the ${formatCount(rest)} that are not funds`} are outside ${inSentence(head.country)}`;
  // A manager with nothing in its accounts. Not all the funds are its own to run: some sub-funds of
  // an umbrella it manages name another manager, or none.
  const manager = head.children.every((c) => c.above?.tie !== "D");
  return `${all}; ${most}. ${
    manager
      ? `${formatCount(managed)} name it as their manager, and none as a parent.`
      : atDeepest === 1
        ? "The heavy line is the longest way down."
        : `The heavy line leads to one of the ${inWords(atDeepest)} furthest down.`
  }`;
}
