import type { Float64, Utf8 } from "apache-arrow";
import { ink, labelInk, plotly } from "../../../palette";
import { shortRelease } from "../format";
import { scan } from "../scan";

/** FRED's popularity score (0 to 100) from which a series counts as one that people look at. */
export const POPULAR = 10;

/** The four ways to count the dataset, in the order the bars stack them. */
export type Measure = "series" | "values" | "versions" | "popular";
export const MEASURES: readonly {
  readonly id: Measure;
  readonly label: string;
  /** What one unit of the count is, after its total: "4,904 series". */
  readonly unit: string;
}[] = [
  { id: "series", label: "Series", unit: "series" },
  { id: "values", label: "Values today", unit: "current values" },
  { id: "versions", label: "Stored versions", unit: "rows, every published version of a value" },
  {
    id: "popular",
    label: "Most-viewed series",
    unit: `series with popularity ${String(POPULAR)}+`,
  },
];

export type Counts = Readonly<Record<Measure, number>>;

/** One current FRED release and what it holds under each count. */
export interface Release {
  readonly name: string;
  readonly counts: Counts;
  /** Its series with the highest popularity. */
  readonly top: { readonly id: string; readonly title: string; readonly popularity: number };
}

/** A band of the bars: one named release, or every other release folded together. */
export interface Band {
  readonly key: string;
  readonly name: string;
  /** The name as a label inside a segment. */
  readonly short: string;
  readonly releases: readonly Release[];
  readonly counts: Counts;
  readonly color: string;
  /** Label ink on `color`: white or near-black, whichever contrasts more. */
  readonly text: string;
  /** The largest share of any one count held by any one of its releases. */
  readonly peak: number;
}

export interface Inside {
  /** Named releases by number of series, then the folded rest. */
  readonly bands: readonly Band[];
  readonly totals: Counts;
  /** Every release, by stored versions; the table view. */
  readonly releases: readonly Release[];
}

/**
 * Every current release with its series, today's values, stored versions and most-viewed series.
 * The versions are counted from `observations` reading `series_id` alone (about 0.2 MB of its
 * 56 MB); the rest is the 0.4 MB `series` table and the small `_releases`, filtered on `current`
 * for one release per series.
 */
export async function loadInside(): Promise<Inside> {
  const rows = await scan<{
    name: Utf8;
    series: Float64;
    values: Float64;
    versions: Float64;
    popular: Float64;
    top_id: Utf8;
    top_title: Utf8;
    top_popularity: Float64;
  }>(`with versions as (
  select series_id, count(*) as versions from lake.data.fred.series.observations group by series_id
)
select r.release_name as name,
  count(*)::double as series,
  sum(s.latest_values)::double as "values",
  sum(coalesce(v.versions, 0))::double as versions,
  count(*) filter (where s.popularity >= ${String(POPULAR)})::double as popular,
  arg_max(s.series_id, s.popularity) as top_id,
  arg_max(s.title, s.popularity) as top_title,
  max(s.popularity)::double as top_popularity
from lake.data.fred.series.series s
join lake.data.fred.series._releases r on r.series_id = s.series_id and r.current
left join versions v on v.series_id = s.series_id
group by r.release_name`);
  if (rows.length === 0) throw new Error("No current releases in lake.data.fred.series._releases");

  const releases = rows
    .map((r): Release => ({
      name: r.name,
      counts: { series: r.series, values: r.values, versions: r.versions, popular: r.popular },
      top: { id: r.top_id, title: r.top_title, popularity: r.top_popularity },
    }))
    .toSorted((a, b) => b.counts.versions - a.counts.versions);
  const add = (list: readonly Release[]): Counts => {
    const sum = (m: Measure): number => list.reduce((acc, r) => acc + r.counts[m], 0);
    return {
      series: sum("series"),
      values: sum("values"),
      versions: sum("versions"),
      popular: sum("popular"),
    };
  };
  const totals = add(releases);
  const peak = (r: Release): number =>
    Math.max(...MEASURES.map((m) => (totals[m.id] > 0 ? r.counts[m.id] / totals[m.id] : 0)));

  // As many releases by name as there are colours, those with the largest share of any one count;
  // the rest are one grey band. Named bands run by number of series, so the first bar reads sorted.
  const ranked = releases.toSorted((a, b) => peak(b) - peak(a));
  const named = ranked
    .slice(0, plotly.categorical.length)
    .toSorted((a, b) => b.counts.series - a.counts.series || b.counts.versions - a.counts.versions);
  const rest = ranked.slice(plotly.categorical.length);
  const bands: Band[] = named.map((r, i) => {
    const color = plotly.categorical[i] ?? ink.mixed;
    return {
      key: r.name,
      name: r.name,
      short: shortRelease(r.name),
      releases: [r],
      counts: r.counts,
      color,
      text: labelInk(color),
      peak: peak(r),
    };
  });
  if (rest.length > 0)
    bands.push({
      key: "",
      name: `${String(rest.length)} other ${rest.length === 1 ? "release" : "releases"}`,
      short: `${String(rest.length)} other releases`,
      releases: rest,
      counts: add(rest),
      color: ink.axis,
      text: ink.primary,
      peak: Math.max(...rest.map(peak)),
    });
  return { bands, totals, releases };
}
