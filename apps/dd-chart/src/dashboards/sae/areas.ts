import { ink, plotly } from "../../palette";

// What the charts need to know about the places in the data that the data does not say itself.

/** USPS codes by state FIPS code, for the 50 states, DC, Puerto Rico and the Virgin Islands. */
export const POSTAL: Readonly<Record<string, string>> = {
  ...{ "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT" },
  ...{ "10": "DE", "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL" },
  ...{ "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD" },
  ...{ "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE" },
  ...{ "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND" },
  ...{ "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD" },
  ...{ "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV" },
  ...{ "55": "WI", "56": "WY", "72": "PR", "78": "VI" },
};

/** The four Census regions, and Puerto Rico and the Virgin Islands, which are in none. */
export type Region = "Northeast" | "Midwest" | "South" | "West" | "Territory";

const MEMBERS: Readonly<Record<Region, readonly string[]>> = {
  Northeast: ["CT", "ME", "MA", "NH", "RI", "VT", "NJ", "NY", "PA"],
  Midwest: ["IL", "IN", "IA", "KS", "MI", "MN", "MO", "NE", "ND", "OH", "SD", "WI"],
  South: [
    ...["AL", "AR", "DC", "DE", "FL", "GA", "KY", "LA", "MD", "MS", "NC", "OK", "SC", "TN"],
    ...["TX", "VA", "WV"],
  ],
  West: ["AK", "AZ", "CA", "CO", "HI", "ID", "MT", "NM", "NV", "OR", "UT", "WA", "WY"],
  Territory: ["PR", "VI"],
};
const REGION = new Map(
  Object.entries(MEMBERS).flatMap(([region, codes]) =>
    codes.map((code): [string, string] => [code, region]),
  ),
);
/**
 * The regions' colours wherever colour means the region: cool hues for the old industrial regions,
 * warm for the Sun Belt, grey for the territories. Validated together on white (dataviz
 * validate_palette.js, all pairs): worst CVD ΔE 10.6, normal 16.3; the green and orange sit under
 * 3:1 against white, so every chart that uses them also has a table view.
 */
export const REGIONS: readonly {
  readonly id: Region;
  readonly label: string;
  readonly colour: string;
}[] = [
  { id: "Northeast", label: "Northeast", colour: plotly.categorical[0] },
  { id: "Midwest", label: "Midwest", colour: plotly.categorical[2] },
  { id: "South", label: "South", colour: plotly.categorical[1] },
  { id: "West", label: "West", colour: plotly.sequential[7] },
  { id: "Territory", label: "Puerto Rico and Virgin Islands", colour: ink.mixed },
];
/** A region's colour in REGIONS. */
export const regionColour = (region: Region): string =>
  REGIONS.find((r) => r.id === region)?.colour ?? ink.mixed;

const isRegion = (r: string | undefined): r is Region => r !== undefined && r in MEMBERS;

/** The Census region of a USPS code. */
export function regionOf(postal: string): Region {
  const region = REGION.get(postal);
  if (!isRegion(region)) throw new Error(`No Census region for '${postal}'`);
  return region;
}

/**
 * A metro's first city and first state, "Elkhart, IN" for "Elkhart-Goshen, IN": a hyphen or slash
 * joins a metro's cities, except in Winston-Salem.
 */
export function shortName(metro: string): string {
  const comma = metro.lastIndexOf(", ");
  if (comma < 0) return metro;
  const cities = metro.slice(0, comma).replace(/^Urban /, "");
  const city = cities.startsWith("Winston-Salem") ? "Winston-Salem" : cities.split(/[-/]/)[0];
  return `${city ?? cities}, ${firstState(metro)}`;
}

/** The first USPS code after a metro name's comma: "IN" for "Elkhart-Goshen, IN". */
export const firstState = (metro: string): string =>
  metro.slice(metro.lastIndexOf(", ") + 2).split("-")[0] ?? "";
