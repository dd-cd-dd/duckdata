import { FAMILIES, familyOf, loadOccupations, type Family, type Occupation } from "../data";
import { formatK, sentenceCase } from "../format";

/** Bands are $5K wide; every median at or above the tail falls in one last band. */
const BAND = 5_000;
const TAIL = 200_000;

/** A detailed occupation as a block: its label and its family. */
export interface Block extends Occupation {
  /** A short form for the big ones, else the title up to its first comma, in sentence case. */
  readonly short: string;
  readonly family: Family;
}

/** One pay band: the occupations whose median falls in it, by family then by size. */
export interface Band {
  /** Its lowest median. */
  readonly lo: number;
  /** "$35K–40K", "$200K and over". */
  readonly label: string;
  readonly occupations: readonly Block[];
  readonly jobs: number;
}

export interface Pay {
  readonly all: Occupation;
  /** Highest first; the first is open-ended. */
  readonly bands: readonly Band[];
  /** Every placed occupation, highest median first. */
  readonly occupations: readonly Block[];
}

/** For the blocks long enough to carry a name. */
const SHORT: ReadonlyMap<string, string> = new Map([
  ["11-1021", "General managers"],
  ["31-1120", "Home care aides"],
  ["35-2014", "Cooks"],
  ["35-3023", "Fast food workers"],
  ["35-3031", "Waiters"],
  ["37-2011", "Janitors"],
  ["43-4051", "Customer service"],
  ["43-6014", "Secretaries"],
  ["43-9061", "Office clerks"],
  ["53-3032", "Truck drivers"],
  ["53-7062", "Laborers, movers"],
  ["53-7065", "Stockers"],
]);

/**
 * The detailed occupations placed in bands by their annual median. The hourly-only ones (actors,
 * musicians) have no annual median, and hourly x 2,080 would overstate what part-year performers
 * earn, so they are left out.
 */
export async function loadPay(): Promise<Pay> {
  const { all, detailed } = await loadOccupations();
  const occupations = detailed
    .map((o): Block => ({
      ...o,
      short: SHORT.get(o.code) ?? sentenceCase(o.name.split(",")[0] ?? o.name),
      family: familyOf(o.code),
    }))
    .toSorted((a, b) => b.median - a.median);

  const floor = Math.floor(Math.min(...occupations.map((o) => o.median)) / BAND) * BAND;
  const bands = Array.from({ length: (TAIL - floor) / BAND + 1 }, (_, i): Band => {
    const lo = TAIL - i * BAND;
    const inside = occupations
      .filter((o) => o.median >= lo && (i === 0 || o.median < lo + BAND))
      .toSorted(
        (a, b) => FAMILIES.indexOf(a.family) - FAMILIES.indexOf(b.family) || b.jobs - a.jobs,
      );
    return {
      lo,
      label: `${formatK(lo)}${i === 0 ? " and over" : `–${formatK(lo + BAND).slice(1)}`}`,
      occupations: inside,
      jobs: inside.reduce((sum, o) => sum + o.jobs, 0),
    };
  });
  return { all, bands, occupations };
}
