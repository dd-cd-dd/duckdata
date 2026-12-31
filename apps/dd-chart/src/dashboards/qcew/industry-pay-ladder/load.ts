import { palette } from "../../../palette";
import { loadNational, type YearRow } from "../data";

/**
 * Four families of private NAICS sectors, by the two digits an industry code starts with, listed
 * from the lowest paid to the highest: the order the legend reads along the pay axis.
 */
export const FAMILIES = [
  {
    label: "Shops, restaurants, leisure and personal services",
    sectors: ["44", "45", "71", "72", "81"],
    color: palette.categorical[1],
  },
  {
    label: "Health care, social assistance and education",
    sectors: ["61", "62"],
    color: palette.categorical[2],
  },
  {
    label: "Making, building and moving goods",
    sectors: ["11", "21", "22", "23", "31", "32", "33", "42", "48", "49"],
    color: palette.categorical[3],
  },
  {
    label: "Information, finance, professional and business services",
    sectors: ["51", "52", "53", "54", "55", "56"],
    color: palette.categorical[0],
  },
] as const;

export type Industry = YearRow & { readonly family: (typeof FAMILIES)[number] };

export interface Ladder {
  /** Every private job, from the private total's own row. */
  readonly total: YearRow;
  /** Every private four-digit industry, lowest paid first. */
  readonly industries: readonly Industry[];
}

/** The latest year's private total and industries. */
export async function loadLadder(): Promise<Ladder> {
  const { latest, rows } = await loadNational();
  const here = rows.filter((r) => r.year === latest);
  const total = here.find((r) => r.level === "ownership_total");
  if (total === undefined)
    throw new Error("national_annual has no private total for its latest year");
  const industries = here
    .filter((r) => r.level === "naics4")
    .map((r): Industry => {
      const family = FAMILIES.find((f) => f.sectors.some((s) => r.code.startsWith(s)));
      if (family === undefined) throw new Error(`No family for NAICS ${r.code}`);
      return { ...r, family };
    })
    .toSorted((a, b) => a.pay - b.pay);
  return { total, industries };
}
