import { countryName } from "../data";
import { formatDay } from "../format";
import { shorten, type Statement } from "./branches";

// The objects of statements as people say them.

/** The predicates whose objects are a day, or an instant that is shown as its day. */
const DATES = new Set([
  "gleif-base:hasEntityCreationDate",
  "gleif-base:hasInitialRegistrationDate",
  "gleif-base:hasLastUpdateDate",
  "gleif-base:hasNextRenewalDate",
  "gleif-base:hasEffectiveDate",
  "gleif-base:hasRecordedDate",
]);
/** What the ontology puts before the name of a code. */
const STEM =
  /^gleif-(?:base|L1|L2|repex):(?:EntityStatus|RegistrationStatus|RelationshipStatus|ValidationSourceKind|ValidationDocumentsKind|LegalEntityEventKind|LegalEntityEventStatus|ExceptionReasonKind)?/;

/** The names of regions, legal forms and registers, by shortened IRI: read with the first entity. */
export const CODES = new Map<string, string>();

/** "Germany", "Delaware, United States", "Société anonyme (QVPB)", "Fully corroborated", "3 December 1920"; text as it is. */
export function say({ p, o }: Pick<Statement, "p" | "o">): string {
  if (DATES.has(p)) return formatDay(o);
  const term = shorten(o);
  if (term === o) return p === "dd:conformityFlag" ? sentence(o.toLowerCase()) : o;
  const code = term.slice(term.indexOf(":") + 1);
  if (term.startsWith("country:")) return countryName(code);
  const known = CODES.get(term);
  if (term.startsWith("region:")) {
    const country = countryName(code.slice(0, 2));
    // The list has "Delaware (United States of America)".
    return known === undefined ? `${country} (${code})` : known.replace(/ \(.*/, `, ${country}`);
  }
  if (known !== undefined) return `${known} (${code})`;
  if (!STEM.test(term)) return code;
  const name = term.replace(STEM, "");
  if (name === "Null") return "Not applicable";
  // "ChangeHQAddress" in words: capitals together stay so.
  return sentence(
    name
      .replaceAll(/([a-z])([A-Z])|([A-Z])([A-Z][a-z])/g, "$1$3 $2$4")
      .split(" ")
      .map((word) => (/^[A-Z]{2,}$/.test(word) ? word : word.toLowerCase()))
      .join(" "),
  );
}
/** "Not applicable", "Non-conforming": of a code's words in lower case. */
const sentence = (words: string): string => {
  const text = words.replaceAll("_", " ").replace(/^non /, "non-");
  return text.charAt(0).toUpperCase() + text.slice(1);
};

/** The statuses of a registration that is current: issued, or on its way to another issuer. */
export const CURRENT = /RegistrationStatus(?:Issued|Pending.*)$/;
/** "LEI current", "LEI lapsed": of the status of an LEI's registration. */
export const standing = (registration: string): string =>
  `LEI ${registration.endsWith("Issued") ? "current" : say({ p: "gleif-base:hasRegistrationStatus", o: registration }).toLowerCase()}`;
/** Where an entity was formed, by its jurisdiction. */
export const placeOf = (jurisdiction: string): string =>
  jurisdiction === ""
    ? "Country not stated"
    : say({ p: "gleif-base:hasLegalJurisdiction", o: jurisdiction });

/** What a reason for naming no parent means, by its IRI's last word; the rest speak for themselves. */
export const REASONS: ReadonlyMap<string, string> = new Map([
  ["NaturalPersons", "people control it, not a company"],
  ["NonConsolidating", "those who control it draw up no accounts that include it"],
  ["NoKnownPerson", "no one is known to control it, as with widely held shares"],
  ["NoLEI", "its parent does not consent to have an LEI"],
  ["NonPublic", "something prevents naming its parent"],
]);

/** The object of the first of `statements` with predicate `p`, "" where there is none. */
export const objectOf = (statements: readonly Statement[], p: string): string =>
  statements.find((s) => s.p === p)?.o ?? "";
