import type { Float64, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { TOTAL, loadDiffusion, type Month } from "../data";
import { fit, type Fit } from "../stats";

/** One U.S. metro: its seasonally adjusted total nonfarm jobs, and their changes as fractions. */
export interface Metro {
  readonly code: string;
  /** BLS's name, "Elkhart-Goshen, IN". */
  readonly name: string;
  /** Jobs in February 2020. */
  readonly jobs: number;
  /** February to April 2020. */
  readonly fall: number;
  /** February 2020 to the latest month: where it stands now. */
  readonly since: number;
  /** February 2015 to February 2020. */
  readonly before: number;
}

/** What `since` is set against: the fall in spring 2020, or the five years before it. */
export type Against = "fall" | "before";

export interface Shock {
  /** Largest first, so the small ones draw on top. */
  readonly metros: readonly Metro[];
  readonly latest: Month;
  /** Least-squares lines of `since` on each x measure. */
  readonly fits: Readonly<Record<Against, Fit>>;
  /** The metros named on the plot, largest first. */
  readonly named: readonly Metro[];
}

/**
 * The latest month comes from the small diffusion_index, computed by BLS from the same series, so
 * metro_monthly, sorted by date then area, is read at four months known beforehand.
 */
export async function loadShock(): Promise<Shock> {
  const latest = (await loadDiffusion()).at(-1);
  if (latest === undefined) throw new Error("lake.data.bls.sae.diffusion_index has no months");
  const now = `${String(latest.year)}-${String(latest.month).padStart(2, "0")}-01`;
  const at = (date: string) =>
    `any_value(employment_seasonally_adjusted) filter (date = '${date}')`;
  // Puerto Rico's metros are left out: BLS keeps them outside its U.S. metros, and their jobs follow
  // the island's own crisis and hurricanes rather than the mainland's cycle.
  const metros = await query<{
    code: Utf8;
    name: Utf8;
    jobs: Float64;
    fall: Float64;
    since: Float64;
    before: Float64;
  }>(`select metro_code as code, any_value(metro_name) as name,
  ${at("2020-02-01")}::double as jobs,
  ${at("2020-04-01")} / jobs - 1 as fall,
  ${at(now)} / jobs - 1 as since,
  jobs / ${at("2015-02-01")} - 1 as before
from lake.data.bls.sae.metro_monthly
where industry_code = '${TOTAL}'
  and date in ('2015-02-01', '2020-02-01', '2020-04-01', '${now}')
  and metro_name not like '%, PR'
group by metro_code
having count(employment_seasonally_adjusted) = 4
order by jobs desc, code`);
  if (metros.length === 0)
    throw new Error(`lake.data.bls.sae.metro_monthly has no metro jobs for ${now}`);

  const against = (x: Against): Fit => fit(metros.map((m) => [m[x], m.since]));
  const fits = { fall: against("fall"), before: against("before") };
  const { slope, intercept } = fits.before;
  const top = (key: (m: Metro) => number, among: readonly Metro[] = metros): Metro =>
    among.reduce((a, b) => (key(b) > key(a) ? b : a));
  // The same few are named in both panels, so the eye can follow each from one to the other.
  const picks = [
    top((m) => m.jobs),
    top((m) => m.since),
    top((m) => -m.since),
    // Of the 20 largest, the one furthest below the line fitted on growth before.
    top((m) => intercept + slope * m.before - m.since, metros.slice(0, 20)),
  ];
  return { metros, latest, fits, named: metros.filter((m) => picks.includes(m)) };
}
