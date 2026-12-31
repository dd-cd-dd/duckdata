import type { Occupation, Occupations } from "../data";

/** Which occupations the chart shows as rows. */
export type Selection = "fields" | "common" | "paid";

/** Rows per selection that are not one per major group. */
export const TOP = 40;

/** Row labels, by SOC code, for names that `shorten` leaves too long for a wide screen. */
const SHORT: ReadonlyMap<string, string> = new Map([
  ["00-0000", "All occupations"],
  ["11-3021", "Computer and IT Managers"],
  ["13-1161", "Market Research Analysts"],
  ["21-1018", "Mental Health Counselors"],
  ["35-1012", "Supervisors of Food Serving Workers"],
  ["41-4012", "Wholesale Sales Representatives"],
  ["43-1011", "Supervisors of Office Workers"],
  ["43-3031", "Bookkeeping Clerks"],
  ["43-6013", "Medical Secretaries"],
  ["45-2092", "Farmworkers, Crop and Nursery"],
  ["53-2011", "Airline Pilots"],
  ["53-7062", "Laborers and Material Movers"],
]);

/** The name as a row label: "Supervisors of Retail Sales Workers". The tooltip has it in full. */
export const shorten = (o: Occupation): string =>
  SHORT.get(o.code) ??
  o.name
    .replace(/,? Except .*$/, "")
    .replace(/^First-Line /, "")
    .replace(/, All Other$/, ", other")
    .replace(/, General$/, "");

/** The largest occupation in each major group, or the TOP by jobs or by median pay. */
export function select({ detailed }: Occupations, selection: Selection): Occupation[] {
  const ranked = detailed.toSorted((a, b) =>
    selection === "paid" ? b.median - a.median : b.jobs - a.jobs,
  );
  if (selection !== "fields") return ranked.slice(0, TOP);
  const group = (o: Occupation) => o.code.slice(0, 2);
  return ranked.filter((o, i) => ranked.findIndex((p) => group(p) === group(o)) === i);
}
