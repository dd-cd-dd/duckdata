import { palette } from "../../../palette";
import { loadNational } from "../data";

/**
 * Four families of private NAICS sectors, by the two-digit sector an industry code starts with
 * (manufacturing is 31-33, retail 44-45, transportation 48-49): each holds 26M to 37M jobs. Listed
 * from the lowest paid family to the highest, the order the legend reads along the pay axis. Four
 * of plotly's hues, not its first four: its purple and blue are one colour to a protanope.
 */
export const FAMILIES = [
  {
    id: "consumer",
    label: "Shops, restaurants, leisure and personal services",
    sectors: ["44", "45", "71", "72", "81"],
    color: palette.categorical[1],
    /** In-circle label ink: black, which clears 5:1 on all four. */
    text: palette.marker_color,
  },
  {
    id: "care",
    label: "Health care, social assistance and education",
    sectors: ["61", "62"],
    color: palette.categorical[2],
    text: palette.marker_color,
  },
  {
    id: "goods",
    label: "Making, building and moving goods",
    sectors: ["11", "21", "22", "23", "31", "32", "33", "42", "48", "49"],
    color: palette.categorical[3],
    text: palette.marker_color,
  },
  {
    id: "office",
    label: "Information, finance, professional and business services",
    sectors: ["51", "52", "53", "54", "55", "56"],
    color: palette.categorical[0],
    text: palette.marker_color,
  },
] as const;
type Family = (typeof FAMILIES)[number];

/** "High pay": at least this much a job. */
export const HIGH = 150_000;

export interface Industry {
  /** Four-digit NAICS code. */
  readonly code: string;
  readonly name: string;
  /** A label: a short form for the big and the famous, else the title up to its first comma. */
  readonly short: string;
  readonly family: Family;
  /** Annual average of the monthly job counts. */
  readonly jobs: number;
  /** Total wages over annual average jobs: pay per job, full- and part-time alike. */
  readonly pay: number;
  readonly establishments: number;
}

const SHORT: ReadonlyMap<string, string> = new Map([
  ["7225", "Restaurants"],
  ["7224", "Bars"],
  ["6221", "Hospitals"],
  ["6241", "Family services"],
  ["5613", "Staffing agencies"],
  ["6211", "Doctors' offices"],
  ["4451", "Grocery stores"],
  ["5511", "Head offices"],
  ["2382", "Building trades"],
  ["5415", "Computer systems design"],
  ["4552", "Supercenters"],
  ["5617", "Building services"],
  ["4931", "Warehousing"],
  ["5416", "Consulting"],
  ["7211", "Hotels"],
  ["6216", "Home health care"],
  ["5221", "Banks"],
  ["5413", "Architects, engineers"],
  ["6231", "Nursing homes"],
  ["7139", "Amusement and recreation"],
  ["5162", "Streaming and social networks"],
  ["5231", "Securities brokerage"],
  ["5192", "Web search portals"],
  ["5239", "Investment managers"],
  ["5132", "Software publishers"],
  ["3341", "Computer manufacturing"],
  ["2111", "Oil and gas extraction"],
  ["3344", "Semiconductors"],
  ["5182", "Data centers and hosting"],
]);

export interface Ladder {
  readonly year: number;
  readonly preliminary: boolean;
  /** Every private NAICS4 industry but 9999 Unclassified, lowest paid first. */
  readonly industries: readonly Industry[];
  /** All private jobs and their pay, from the private ownership-total row itself. */
  readonly jobs: number;
  readonly pay: number;
  /** Jobs in 9999 Unclassified, left out. */
  readonly unclassified: number;
}

/** The latest year's private total and private NAICS4 rows of the shared national read. */
export async function loadLadder(): Promise<Ladder> {
  const { latest, rows } = await loadNational();
  const here = rows.filter((r) => r.year === latest);
  const total = here.find((r) => r.level === "ownership_total");
  if (total === undefined)
    throw new Error("national_annual has no private total for its latest year");
  const industries = here
    .filter((r) => r.level === "naics4" && r.code !== "9999")
    .map((r): Industry => {
      const family = FAMILIES.find((f) => f.sectors.some((s) => r.code.startsWith(s)));
      if (family === undefined) throw new Error(`No supersector family for NAICS ${r.code}`);
      return {
        code: r.code,
        name: r.name,
        short: SHORT.get(r.code) ?? r.name.split(/ \(|,/)[0] ?? r.name,
        family,
        jobs: r.jobs,
        pay: r.pay,
        establishments: r.establishments,
      };
    })
    .toSorted((a, b) => a.pay - b.pay);
  if (industries.length === 0) throw new Error("national_annual has no private NAICS4 pay");
  return {
    year: latest,
    preliminary: total.preliminary,
    industries,
    jobs: total.jobs,
    pay: total.pay,
    unclassified: here.find((r) => r.level === "naics4" && r.code === "9999")?.jobs ?? 0,
  };
}
