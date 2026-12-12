import type { Float64, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { shortName } from "../areas";
import { TOTAL, loadDiffusion, type Month } from "../data";
import { fit, type Fit } from "../stats";

/** One U.S. metro: its seasonally adjusted total nonfarm jobs, as changes between months. */
export interface Metro {
  readonly code: string;
  /** BLS's name, "Elkhart-Goshen, IN". */
  readonly name: string;
  /** The first city and first state, "Elkhart, IN", for labels on the plot. */
  readonly label: string;
  /** Jobs in February 2020. */
  readonly jobs: number;
  /** Change from February to April 2020, as a fraction: the fall. */
  readonly fall: number;
  /** Change from February 2020 to the latest month: where it stands now. */
  readonly since: number;
  /** Change from February 2015 to February 2020: the five years before. */
  readonly before: number;
}

/** What the y value is set against: the fall in spring 2020, or the five years before it. */
export type Against = "fall" | "before";

/**
 * Why a metro is named: the deepest fall; the one in the deepest-falling tenth now furthest ahead;
 * furthest ahead and furthest behind now; fastest growth before; the largest; and of the 20 largest,
 * the one furthest below the line fitted on growth before.
 */
export type Role =
  | "deepest"
  | "rebounded"
  | "ahead"
  | "behind"
  | "fastest"
  | "largest"
  | "offTrend";

export interface Shock {
  /** The 387 U.S. metros, largest first (so the small ones draw on top). */
  readonly metros: readonly Metro[];
  /** The latest month of the release, the diffusion index's. */
  readonly latest: Month;
  /** Least-squares lines of `since` on each x measure. */
  readonly fits: Readonly<Record<Against, Fit>>;
  /** Metros named on the plot and in the caption, one for each role. */
  readonly named: Readonly<Record<Role, Metro>>;
}

/**
 * The latest month comes from diffusion_index (one 20 KB file, computed by BLS from the same metro
 * series), so metro_monthly is read at four named months only: total nonfarm for every metro at
 * each is about 0.5 MB of its 14.7 MB, since the files are sorted by date then area.
 */
export async function loadShock(): Promise<Shock> {
  const head = (await loadDiffusion()).at(-1);
  if (head === undefined) throw new Error("lake.data.bls.sae.diffusion_index has no months");
  const latest = `${String(head.year)}-${String(head.month).padStart(2, "0")}-01`;

  const rows = await query<{
    code: Utf8;
    name: Utf8;
    y2015: Float64;
    feb: Float64;
    apr: Float64;
    now: Float64;
  }>(
    // The six Puerto Rico metros are left out: BLS keeps them outside its U.S. metro universe, and
    // their jobs follow the island's own crisis and hurricanes rather than the mainland's cycle.
    `select code, name, y2015, feb, apr, now
from (
  select metro_code as code, any_value(metro_name) as name,
    any_value(employment_seasonally_adjusted) filter (date = '2015-02-01')::double as y2015,
    any_value(employment_seasonally_adjusted) filter (date = '2020-02-01')::double as feb,
    any_value(employment_seasonally_adjusted) filter (date = '2020-04-01')::double as apr,
    any_value(employment_seasonally_adjusted) filter (date = '${latest}')::double as now
  from lake.data.bls.sae.metro_monthly
  where industry_code = '${TOTAL}'
    and date in ('2015-02-01', '2020-02-01', '2020-04-01', '${latest}')
    and metro_name not like '%, PR'
  group by metro_code
)
where y2015 > 0 and feb > 0 and apr is not null and now is not null
order by feb desc, code`,
  );
  if (rows.length === 0)
    throw new Error(`lake.data.bls.sae.metro_monthly has no metro jobs for ${latest}`);

  const metros = rows.map(({ code, name, y2015, feb, apr, now }): Metro => ({
    code,
    name,
    label: shortName(name),
    jobs: feb,
    fall: apr / feb - 1,
    since: now / feb - 1,
    before: feb / y2015 - 1,
  }));
  const against = (x: (m: Metro) => number): Fit => fit(metros.map((m) => [x(m), m.since]));
  const fits = { fall: against((m) => m.fall), before: against((m) => m.before) };

  // The same few metros are named in both panels, so the eye can follow each from one to the other.
  // `metros` is not empty, so neither is any slice of it and reduce always has a first element.
  const top = (key: (m: Metro) => number, among: readonly Metro[] = metros): Metro =>
    among.reduce((a, b) => (key(b) > key(a) ? b : a));
  const deep = metros.toSorted((a, b) => a.fall - b.fall).slice(0, Math.ceil(metros.length / 10));
  const { slope, intercept } = fits.before;
  const named: Readonly<Record<Role, Metro>> = {
    deepest: top((m) => -m.fall),
    rebounded: top((m) => m.since, deep),
    ahead: top((m) => m.since),
    behind: top((m) => -m.since),
    fastest: top((m) => m.before),
    largest: top((m) => m.jobs),
    offTrend: top((m) => intercept + slope * m.before - m.since, metros.slice(0, 20)),
  };
  return { metros, latest: head, fits, named };
}
