import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { ink, palette } from "../../../palette";

/** What every spread is over: conforming 30-year fixed, at least 20% down, score 740 or more. */
const BENCHMARK = "OBMMIC30YFLVLE80FGE740";

/** One of Optimal Blue's 30-year indices, by its FRED series id. */
interface Line {
  readonly id: string;
  readonly label: string;
  readonly colour: string;
}

export interface Panel {
  readonly title: string;
  /** On the white field, for lines in the sequential ramp; the paler categorical colours do without. */
  readonly field: boolean;
  readonly lines: readonly Line[];
}

export interface Quarter {
  /** "Q3 2024"; the last one says how far it runs: "Q4 2026, to 18 Dec". */
  readonly label: string;
  readonly year: number;
  /** 1 to 4. */
  readonly quarter: number;
  /** The benchmark's mean daily rate, in percent. */
  readonly base: number;
  /** Each index's mean daily rate less the benchmark's, in basis points, by series id. */
  readonly spreads: ReadonlyMap<string, number>;
}

/** The five credit scores of one down payment, lightest (worst score) to darkest (best). */
const byScore = (downPayment: "LE80" | "GT80"): Line[] =>
  [
    { code: "FLT680", label: "under 680", shade: 0.25 },
    { code: "FB680A699", label: "680–699", shade: 0.5 },
    { code: "FB700A719", label: "700–719", shade: 0.75 },
    { code: "FB720A739", label: "720–739", shade: 1 },
    { code: "FGE740", label: "740+", shade: 1.25 },
  ].map(({ code, label, shade }) => ({
    id: `OBMMIC30YFLV${downPayment}${code}`,
    label,
    colour: palette.sequential.continuous(shade),
  }));

export const PANELS: readonly Panel[] = [
  { title: "By credit score, 20% or more down", field: true, lines: byScore("LE80") },
  { title: "By credit score, less than 20% down", field: true, lines: byScore("GT80") },
  {
    title: "By loan type",
    field: false,
    lines: [
      { id: "OBMMIC30YF", label: "All conforming", colour: ink.primary },
      { id: "OBMMIJUMBO30YF", label: "Jumbo", colour: palette.categorical[0] },
      { id: "OBMMIFHA30YF", label: "FHA", colour: palette.categorical[1] },
      { id: "OBMMIVA30YF", label: "VA", colour: palette.categorical[2] },
      { id: "OBMMIUSDA30YF", label: "USDA", colour: palette.categorical[3] },
    ],
  },
];

/**
 * Every quarter, oldest first. The indices are all published for the same days, so the difference
 * of two quarterly means is the mean of the daily differences.
 */
export async function loadQuarters(): Promise<readonly Quarter[]> {
  const ids = PANELS.flatMap((p) => p.lines.map((l) => l.id));
  const rows = await query<{
    id: Utf8;
    year: Int32;
    quarter: Int32;
    until: Utf8;
    rate: Float64;
  }>(
    `select series_id as id, year(date)::int as year, quarter(date)::int as quarter,
  strftime(max(date), '%-d %b') as until, avg(value) as rate
from lake.data.fred.series.observations
where latest and value is not null and series_id in ('${ids.join("', '")}')
group by all
order by year, quarter`,
  );
  const benchmark = rows.filter((r) => r.id === BENCHMARK);
  if (benchmark.length === 0)
    throw new Error(`lake.data.fred.series.observations has no ${BENCHMARK} values`);
  return benchmark.map(({ year, quarter, until, rate: base }, i) => ({
    label: `Q${String(quarter)} ${String(year)}${i === benchmark.length - 1 ? `, to ${until}` : ""}`,
    year,
    quarter,
    base,
    spreads: new Map(
      rows
        .filter((r) => r.year === year && r.quarter === quarter)
        .map((r) => [r.id, (r.rate - base) * 100]),
    ),
  }));
}
