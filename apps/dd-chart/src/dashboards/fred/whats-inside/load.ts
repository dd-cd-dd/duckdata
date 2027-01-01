import type { Float64, Utf8 } from "apache-arrow";
import { palette } from "../../../palette";
import { formatShare, shortRelease } from "../format";
import { OTHERS } from "../neutral";
import { scan } from "../scan";

/** FRED's popularity score (0 to 100) from which a series counts as popular. */
const POPULAR = 10;

/** How many releases the bars name: those that hold a tenth or more of some count today. */
const NAMED = 5;

type Measure = "series" | "values" | "versions" | "popular";
/** The four ways to count the dataset, in the order the bars stack them; `note` follows the total. */
export const MEASURES: readonly {
  readonly id: Measure;
  readonly label: string;
  readonly note: string;
}[] = [
  { id: "series", label: "Series", note: "" },
  { id: "values", label: "Values today", note: "" },
  { id: "versions", label: "Stored versions", note: "counting every revision" },
  {
    id: "popular",
    label: "Popular series",
    note: `with FRED popularity ${String(POPULAR)}+ of 100`,
  },
];

type Counts = Readonly<Record<Measure, number>>;

/** One current FRED release, what it holds under each count, and its most popular series. */
type Release = Counts & { readonly name: string; readonly detail: string };

/** A band of the bars: one named release, or every other release folded together. */
type Band = Release & { readonly short: string; readonly color: string };

export interface Inside {
  /** Named releases by number of series, then the folded rest. */
  readonly bands: readonly Band[];
  readonly totals: Counts;
  /** Every release, by number of series; the table view. */
  readonly releases: readonly Release[];
}

export async function loadInside(): Promise<Inside> {
  // `observations` is by far the largest table, and is read for `series_id` alone.
  const releases = await scan<{
    name: Utf8;
    series: Float64;
    values: Float64;
    versions: Float64;
    popular: Float64;
    detail: Utf8;
  }>(`with stored as (
  select series_id, count(*) as versions from lake.data.fred.series.observations group by series_id
)
select release_name as name,
  count(*)::double as series,
  sum(latest_values)::double as "values",
  sum(versions)::double as versions,
  count(*) filter (where popularity >= ${String(POPULAR)})::double as popular,
  arg_max(format('Most popular: {} ({} of 100), {}.', series_id, popularity, title), popularity) as detail
from lake.data.fred.series.series
join lake.data.fred.series._releases using (series_id)
join stored using (series_id)
where current
group by release_name
order by series desc, versions desc`);

  const add = (list: readonly Release[]): Counts => {
    const sum = (m: Measure): number => list.reduce((acc, r) => acc + r[m], 0);
    return {
      series: sum("series"),
      values: sum("values"),
      versions: sum("versions"),
      popular: sum("popular"),
    };
  };
  const totals = add(releases);
  /** The largest share of any one count that a release holds. */
  const peak = (r: Release): number => Math.max(...MEASURES.map((m) => r[m.id] / totals[m.id]));
  const named = new Set(releases.toSorted((a, b) => peak(b) - peak(a)).slice(0, NAMED));
  const rest = releases.filter((r) => !named.has(r));
  const others = `${String(rest.length)} other releases`;
  const bands = [
    ...releases
      .filter((r) => named.has(r))
      .map((r, i) => ({
        ...r,
        short: shortRelease(r.name),
        color: palette.categorical[i] ?? OTHERS,
      })),
    {
      ...add(rest),
      name: others,
      short: others,
      detail: `None holds more than ${formatShare(Math.max(...rest.map(peak)), 1)} of any count; the table view lists them.`,
      color: OTHERS,
    },
  ];
  return { bands, totals, releases };
}
