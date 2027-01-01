import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { SECTORS, loadNational, quantile, stateOf, type State } from "../data";

/** A state's cell is too thin to plot below this many private jobs in the sector. */
const MIN_JOBS = 1000;
/** The share of a state's jobs its published sectors must hold for its pay to be split. */
const COVERED = 0.95;

/** One state on one row. */
export interface Cell {
  readonly state: State;
  /** Average annual pay per private job; on the mix row, what its sectors would pay at national rates. */
  readonly pay: number;
  /** What `pay` is measured against: the row's national pay, or on the within row the mix row's `pay`. */
  readonly base: number;
  readonly ratio: number;
  readonly jobs: number;
}

/** A sector or all private jobs ("pay"), and the two parts all private pay splits into. */
type Kind = "pay" | "within" | "mix";

export interface Row {
  readonly kind: Kind;
  readonly label: string;
  /** Full NAICS title, or what the summary row measures. */
  readonly title: string;
  /** States lowest ratio first. */
  readonly cells: readonly Cell[];
  /** Ratios at the 10th and 90th percentile of states: the middle 80% band. */
  readonly p10: number;
  readonly p90: number;
}

export interface Spread {
  readonly year: number;
  /** All private pay, then its within-sector and industry-mix parts. */
  readonly summary: readonly Row[];
  /** Private sectors, widest middle-80% spread first. */
  readonly sectors: readonly Row[];
}

/** The latest year; BLS withholds some states' sectors, so a state is split only where few jobs are hidden. */
export async function loadSpread(): Promise<Spread> {
  const { latest } = await loadNational();
  const read = await fetched<{
    fips: Utf8;
    code: Utf8;
    name: Utf8;
    jobs: Float64;
    pay: Float64;
    national: Float64;
    mix: Float64;
    covered: Float64;
  }>(
    `select state_fips as fips, industry_code as code, n.industry_name as name,
  s.avg_employment::double as jobs, s.avg_annual_pay::double as pay,
  n.avg_annual_pay::double as national, sum(jobs * national) filter (code <> '10') over state
    / sum(jobs) filter (code <> '10') over state as mix,
  sum(jobs) filter (code <> '10') over state / max(jobs) over state as covered
from lake.data.bls.qcew.state_annual s
join lake.data.bls.qcew.national_annual n using (year, ownership, industry_code)
where year = ${String(latest)} and ownership = 'private' and industry_code <> '99' and in_us_total
  and s.aggregation_level in ('sector', 'ownership_total') and s.avg_annual_pay is not null
window state as (partition by state_fips)`,
    { by: "year", values: [latest] },
  );

  const row = (kind: Kind, label: string, title: string, rows: typeof read): Row => {
    const cells = rows
      .map((r) => {
        const pay = kind === "mix" ? r.mix : r.pay;
        const base = kind === "within" ? r.mix : r.national;
        return { state: stateOf(r.fips), pay, base, ratio: pay / base, jobs: r.jobs };
      })
      .toSorted((a, b) => a.ratio - b.ratio);
    const ratios = cells.map((c) => c.ratio);
    return { kind, label, title, cells, p10: quantile(ratios, 0.1), p90: quantile(ratios, 0.9) };
  };
  const totals = read.filter((r) => r.code === "10");
  const split = totals.filter((r) => r.covered >= COVERED);
  const sectors = read.filter((r) => r.code !== "10" && r.jobs >= MIN_JOBS);
  return {
    year: latest,
    summary: [
      row("pay", "All private pay", "All private pay", totals),
      row("within", "from pay in sectors", "Pay within its sectors", split),
      row("mix", "from sector mix", "Its mix of sectors", split),
    ],
    sectors: [...new Map(sectors.map((r) => [r.code, r.name]))]
      .map(([code, name]) =>
        row(
          "pay",
          SECTORS[code] ?? name,
          name,
          sectors.filter((r) => r.code === code),
        ),
      )
      .toSorted((a, b) => b.p90 / b.p10 - a.p90 / a.p10),
  };
}
