import type { Occupation, Occupations } from "../data";
import { formatTimes } from "../format";

/** Which occupations the chart shows as rows. */
export type Selection = "fields" | "common" | "paid";

/** Rows per selection that are not one per field. */
export const TOP = 40;

/**
 * Names too long for a row label, by SOC code. The rest only lose an ", Except …" clause and a
 * "First-Line" prefix and a ", General" or ", All Other" tail; a label still too long is cut by
 * CSS, and the row's title and tooltip give the full name.
 */
const SHORT: ReadonlyMap<string, string> = new Map([
  ["41-3091", "Sales Representatives of Services"],
  ["41-4012", "Wholesale Sales Representatives"],
  ["43-6014", "Secretaries and Admin Assistants"],
  ["43-6013", "Medical Secretaries"],
  ["43-1011", "Supervisors of Office Workers"],
  ["43-3031", "Bookkeeping Clerks"],
  ["35-1012", "Supervisors of Food Serving Workers"],
  ["21-1018", "Mental Health Counselors"],
  ["45-2092", "Farmworkers, Crop and Nursery"],
  ["53-7062", "Laborers and Material Movers"],
  ["51-2090", "Assemblers and Fabricators"],
  ["37-3011", "Landscaping Workers"],
  ["13-1161", "Market Research Analysts"],
  ["13-1199", "Business Operations Specialists"],
  ["53-3032", "Heavy Truck Drivers"],
  ["53-2011", "Airline Pilots"],
  ["23-1023", "Judges and Magistrates"],
  ["19-3032", "Industrial Psychologists"],
  ["11-3021", "Computer and IT Managers"],
  ["11-9041", "Engineering Managers"],
]);

/** The name as a row label: "Supervisors of Retail Sales Workers". */
export const shorten = (o: Occupation): string =>
  o.code === "00-0000"
    ? "All occupations"
    : (SHORT.get(o.code) ??
      o.name
        .replace(/,? Except .*$/, "")
        .replace(/^First-Line Supervisors of /, "Supervisors of ")
        .replace(/, All Other$/, ", other")
        .replace(/, General$/, ""));

/**
 * The rows of a selection, highest median first: the largest occupation in each major group, the
 * TOP with the most jobs, or the TOP with the highest median.
 */
export function select(occupations: Occupations, selection: Selection): Occupation[] {
  const ranked = occupations.detailed.toSorted((a, b) =>
    selection === "paid" ? b.median - a.median : b.jobs - a.jobs,
  );
  const picked =
    selection === "fields"
      ? ranked.filter(
          (o, i) => ranked.findIndex((p) => p.code.slice(0, 2) === o.code.slice(0, 2)) === i,
        )
      : ranked.slice(0, TOP);
  return picked.toSorted((a, b) => b.median - a.median);
}

/** p90 ÷ p10 as a multiple: "2.3×". */
export const spread = (o: Occupation): string => formatTimes(o.p90 / o.p10);
