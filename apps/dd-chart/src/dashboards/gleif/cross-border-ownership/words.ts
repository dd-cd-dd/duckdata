import { countryName } from "../data";

// How this chart says a country: as a people's groups, after "in", and on a phone's row label.

/** "US", "German": what goes before "groups". A country not here goes by its name. */
const ADJECTIVES: ReadonlyMap<string, string> = new Map([
  ["AT", "Austrian"],
  ["AU", "Australian"],
  ["BE", "Belgian"],
  ["CA", "Canadian"],
  ["CH", "Swiss"],
  ["CN", "Chinese"],
  ["CZ", "Czech"],
  ["DE", "German"],
  ["DK", "Danish"],
  ["ES", "Spanish"],
  ["FR", "French"],
  ["GB", "UK"],
  ["IE", "Irish"],
  ["IN", "Indian"],
  ["IT", "Italian"],
  ["JP", "Japanese"],
  ["NL", "Dutch"],
  ["NO", "Norwegian"],
  ["PL", "Polish"],
  ["SE", "Swedish"],
  ["US", "US"],
]);
/** Names that are shorter, or take "the", in a sentence. */
const PLACES: ReadonlyMap<string, string> = new Map([
  ["GB", "the UK"],
  ["KY", "the Cayman Islands"],
  ["NL", "the Netherlands"],
  ["US", "the US"],
]);
/** Row labels for a phone, where the shared name is too long. */
const PHONE: ReadonlyMap<string, string> = new Map([
  ["GB", "UK"],
  ["KY", "Cayman Is."],
  ["US", "US"],
]);

/** "German", "Bermuda". */
export const adjective = (code: string): string => ADJECTIVES.get(code) ?? countryName(code);
/** "German groups", "Bermuda groups". */
export const groupsOf = (code: string): string => `${adjective(code)} groups`;
/** "the US", "India": after "in". */
export const place = (code: string): string => PLACES.get(code) ?? countryName(code);
/** A row label, as short as a phone needs it. */
export const phoneName = (code: string): string => PHONE.get(code) ?? countryName(code);
/** A column's code on a phone: ISO's, but the UK as its row has it. */
export const phoneCode = (code: string): string => (code === "GB" ? "UK" : code);
/** "a, b and c". */
export const listed = (parts: readonly string[]): string =>
  parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1) ?? ""}`;
