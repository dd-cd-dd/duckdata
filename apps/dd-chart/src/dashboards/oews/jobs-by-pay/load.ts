import { ink, plotly } from "../../../palette";
import { loadOccupations, type Occupation, type Occupations } from "../data";
import { formatK, sentenceCase } from "../format";

/** Bands are $5k wide; every median at or above this falls in one last band. */
export const BAND = 5_000;
export const TAIL = 200_000;

/**
 * Census's four summary groups of the 22 SOC major groups (natural resources, construction and
 * maintenance merged with production and transport), in the order the bars stack them.
 */
export const FAMILIES: readonly {
  readonly label: string;
  /** SOC major groups 11 to 53 by their first two digits. */
  readonly from: number;
  readonly to: number;
  readonly color: string;
  /** In-block label ink, by the fill's luminance. */
  readonly text: string;
}[] = [
  { label: "Service", from: 31, to: 39, color: plotly.categorical[3], text: ink.surface },
  { label: "Sales and office", from: 41, to: 43, color: plotly.categorical[2], text: ink.primary },
  {
    label: "Construction, production and transport",
    from: 45,
    to: 53,
    color: plotly.categorical[1],
    text: ink.surface,
  },
  {
    label: "Management and professional",
    from: 11,
    to: 29,
    color: plotly.categorical[0],
    text: ink.surface,
  },
];

/** A detailed occupation as a block: its label and its family. */
export interface Block extends Occupation {
  /** A short form for the big ones, else the title up to its first comma, in sentence case. */
  readonly short: string;
  readonly family: (typeof FAMILIES)[number];
}

/** One pay band: the occupations whose median falls in [lo, hi), by family then by size. */
export interface Band {
  readonly lo: number;
  /** Infinity for the last band. */
  readonly hi: number;
  readonly occupations: readonly Block[];
  readonly jobs: number;
}

export interface Pay {
  readonly all: Occupation;
  /** Highest band first. */
  readonly bands: readonly Band[];
  /** Every placed occupation, highest median first. */
  readonly occupations: readonly Block[];
  /** Detailed occupations with no annual median, left out. */
  readonly hourly: Occupations["hourly"];
}

const SHORT: ReadonlyMap<string, string> = new Map([
  ["11-1021", "General managers"],
  ["31-1120", "Home care aides"],
  ["35-3023", "Fast food workers"],
  ["53-7062", "Laborers, movers"],
  ["53-7065", "Stockers"],
  ["43-4051", "Customer service"],
  ["43-9061", "Office clerks"],
  ["35-3031", "Waiters"],
  ["37-2011", "Janitors"],
  ["53-3032", "Truck drivers"],
  ["43-6014", "Secretaries"],
  ["49-9071", "Maintenance workers"],
  ["13-2011", "Accountants"],
  ["43-1011", "Office supervisors"],
  ["25-9045", "Teaching assistants"],
  ["35-2014", "Cooks"],
  ["51-2090", "Assemblers"],
  ["25-2021", "Elementary teachers"],
  ["43-3031", "Bookkeepers"],
  ["41-3091", "Sales reps, services"],
  ["41-4012", "Sales reps, wholesale"],
  ["35-1012", "Food supervisors"],
  ["41-1011", "Retail supervisors"],
  ["13-1111", "Management analysts"],
  ["13-1082", "Project managers"],
  ["15-1299", "Computer, all other"],
  ["11-9111", "Health managers"],
  ["11-9199", "Managers, all other"],
  ["11-3031", "Financial managers"],
  ["11-3021", "IT managers"],
  ["29-1229", "Physicians, all other"],
]);

/**
 * The detailed occupations placed in bands by their annual median. The hourly-only ones (actors,
 * musicians) have no annual median, and hourly x 2,080 would overstate what part-year performers
 * earn, so they are listed as left out.
 */
export async function loadPay(): Promise<Pay> {
  const { all, detailed, hourly } = await loadOccupations();
  const occupations = detailed
    .flatMap((o): Block[] => {
      const major = Number(o.code.slice(0, 2));
      const family = FAMILIES.find((f) => major >= f.from && major <= f.to);
      if (family === undefined) return [];
      const short = SHORT.get(o.code) ?? sentenceCase(o.name.split(",")[0] ?? o.name);
      return [{ ...o, short, family }];
    })
    .toSorted((a, b) => b.median - a.median);

  const floor = Math.floor(Math.min(...occupations.map((o) => o.median)) / BAND) * BAND;
  const bands = Array.from({ length: (TAIL - floor) / BAND + 1 }, (_, i): Band => {
    const lo = floor + i * BAND;
    const hi = lo >= TAIL ? Infinity : lo + BAND;
    const inside = occupations
      .filter((o) => o.median >= lo && o.median < hi)
      .toSorted(
        (a, b) => FAMILIES.indexOf(a.family) - FAMILIES.indexOf(b.family) || b.jobs - a.jobs,
      );
    return { lo, hi, occupations: inside, jobs: inside.reduce((sum, o) => sum + o.jobs, 0) };
  }).toReversed();
  return { all, bands, occupations, hourly };
}

/** "$35k–40k", "$200k and over". */
export const bandLabel = (b: Band): string =>
  b.hi === Infinity ? `${formatK(b.lo)} and over` : `${formatK(b.lo)}–${formatK(b.hi).slice(1)}`;
