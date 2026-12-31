import type { Float64, List, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { shortName } from "../areas";
import { TOTAL, loadDiffusion } from "../data";
import { ward } from "../stats";
import { diverging, type Ends } from "../ui";

/** One metro's typical year. */
export interface Metro {
  readonly code: string;
  readonly name: string;
  /** "Barnstable Town, MA": the first city and first state of the MSA's name. */
  readonly short: string;
  /** Twelve seasonal factors less one, January first: 0.031 is 3.1% above the adjusted level. */
  readonly months: readonly number[];
  /** Highest month less lowest month, as a share of adjusted jobs. */
  readonly swing: number;
  /** Indexes into `months` of the highest and lowest. */
  readonly peak: number;
  readonly trough: number;
}

export interface Seasons {
  /** The years averaged, both included. */
  readonly firstYear: number;
  readonly lastYear: number;
  /** Blocks of metros whose years look alike, top to bottom, each with its biggest swing first. */
  readonly shapes: readonly (readonly Metro[])[];
}

/** Months are clipped here to group the metros, and colour is clearest here. */
const CLAMP = 0.03;
/**
 * Colour goes on darkening to ±END, so the resorts' and college towns' months differ too, and stops
 * there: the ordinary metro moves about 1.5% either side of its adjusted level, so its months keep
 * distinct shades while Cape Cod's +17% takes the end colour.
 */
export const TAILS: Ends = [-1.5, 1.5];
export const END = CLAMP * TAILS[1];
export const fill = diverging(CLAMP, TAILS);
/** How many years are averaged, and how many shapes the dendrogram is cut into. */
const YEARS = 5;
const SHAPES = 6;

/**
 * Every metro's average seasonal factor for each calendar month, unadjusted total nonfarm jobs over
 * BLS's adjusted figure, in the last five complete years. The small diffusion_index gives the latest
 * month, so metro_monthly, sorted by date, is read at dates known beforehand (about 2 MB).
 *
 * The metros are grouped by Ward clustering of their months, clipped to ±CLAMP so the few resort
 * towns do not form shapes of their own and it sees the shape of the year rather than its size.
 * Shapes run from summer-heavy to summer-light, by their average July less January.
 */
export async function loadSeasons(): Promise<Seasons> {
  const latest = (await loadDiffusion()).at(-1);
  if (latest === undefined) throw new Error("lake.data.bls.sae.diffusion_index has no months");
  const lastYear = latest.month === 12 ? latest.year : latest.year - 1;
  const firstYear = lastYear - YEARS + 1;
  const rows = await query<{ code: Utf8; name: Utf8; factors: List<Float64> }>(
    `select code, any_value(name) as name, list(factor order by month) as factors
from (
  select metro_code as code, any_value(metro_name) as name, month(date) as month,
    avg(employment_not_seasonally_adjusted / employment_seasonally_adjusted) - 1 as factor
  from lake.data.bls.sae.metro_monthly
  where date between '${String(firstYear)}-01-01' and '${String(lastYear)}-12-01'
    and industry_code = '${TOTAL}' and employment_seasonally_adjusted > 0
  group by metro_code, month(date)
  having count(*) = ${String(YEARS)}
)
group by code
having count(*) = 12
order by code`,
  );
  if (rows.length < SHAPES) throw new Error("Too few metros have all twelve months");

  const metros = rows.map(({ code, name, factors }): Metro => {
    const months = [...factors.toArray()];
    const [high, low] = [Math.max(...months), Math.min(...months)];
    const [peak, trough] = [months.indexOf(high), months.indexOf(low)];
    return { code, name, short: shortName(name), months, swing: high - low, peak, trough };
  });
  const clipped = metros.map((m) => m.months.map((v) => Math.max(-CLAMP, Math.min(CLAMP, v))));
  const { group } = ward(
    metros.length,
    (i, j) => (clipped[i] ?? []).reduce((s, v, k) => s + (v - (clipped[j]?.[k] ?? 0)) ** 2, 0),
    SHAPES,
  );
  const lean = (shape: readonly Metro[]) =>
    shape.reduce((s, m) => s + (m.months[6] ?? 0) - (m.months[0] ?? 0), 0) / shape.length;
  const shapes = Array.from({ length: SHAPES }, (_, g) =>
    metros.filter((_, i) => group[i] === g).toSorted((a, b) => b.swing - a.swing),
  ).toSorted((a, b) => lean(b) - lean(a));
  return { firstYear, lastYear, shapes };
}
