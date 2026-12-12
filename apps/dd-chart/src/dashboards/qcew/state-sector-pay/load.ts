import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { SECTORS, loadNational, quantile, stateOf, type State } from "../data";

/** A state's cell is too thin to plot below this many private jobs in the sector. */
export const MIN_JOBS = 1000;
/** A year counts as complete when under this share of its state x sector pay cells is withheld. */
const COMPLETE = 0.01;

/** One state on one row: its pay over the national figure for the same row. */
export interface Cell {
  readonly state: State;
  readonly ratio: number;
  /** Average annual pay per job in the state; for the mix row, what its mix would pay at national rates. */
  readonly pay: number;
  /** Private jobs in the state's cell (all private jobs on the summary rows). */
  readonly jobs: number;
}

type Kind = "total" | "within" | "mix" | "sector";

export interface Row {
  readonly kind: Kind;
  /** NAICS sector code, or the kind for the summary rows. */
  readonly code: string;
  readonly label: string;
  /** Full NAICS title, or what the summary row measures. */
  readonly title: string;
  /** National average annual pay per private job for the row (the all-private figure on summary rows). */
  readonly national: number;
  /** States lowest ratio first. */
  readonly cells: readonly Cell[];
  /** Ratios at the 10th and 90th percentile of states: the middle 80% band. */
  readonly p10: number;
  readonly p90: number;
}

export interface Withheld {
  readonly state: State;
  readonly sector: string;
}

export interface Spread {
  readonly year: number;
  readonly preliminary: boolean;
  /** All private pay, then its within-sector and industry-mix parts. */
  readonly summary: readonly [total: Row, within: Row, mix: Row];
  /** Private sectors, widest middle-80% spread first. */
  readonly sectors: readonly Row[];
  readonly states: readonly State[];
  /** State x sector cells with pay withheld in the year, left out. */
  readonly withheld: readonly Withheld[];
  /** Published cells under MIN_JOBS jobs, left out. */
  readonly thin: number;
  /** Why the year was chosen: cells withheld in each later year considered. */
  readonly skipped: readonly {
    readonly year: number;
    readonly withheld: number;
    readonly cells: number;
  }[];
}

function row(
  kind: Kind,
  code: string,
  label: string,
  title: string,
  national: number,
  cells: Cell[],
): Row {
  const sorted = cells.toSorted((a, b) => a.ratio - b.ratio);
  const ratios = sorted.map((c) => c.ratio);
  return {
    kind,
    code,
    label,
    title,
    national,
    cells: sorted,
    p10: quantile(ratios, 0.1),
    p90: quantile(ratios, 0.9),
  };
}

/**
 * state_annual's private sector and private total rows for the last three years (three files, two
 * measure columns, about 5 MB), each over the shared national read's pay for the same row. The
 * latest year with under 1% of state x sector pay withheld is drawn; later years are in `skipped`.
 */
export async function loadSpread(): Promise<Spread> {
  const { latest, rows: national } = await loadNational();
  const rows = await query<{
    year: Int32;
    preliminary: Bool;
    fips: Utf8;
    sector: Bool;
    code: Utf8;
    name: Utf8;
    withheld: Bool;
    jobs: Float64;
    pay: Float64;
  }>(`select year::int as year, preliminary, state_fips as fips, aggregation_level = 'sector' as sector,
  industry_code as code, industry_name as name,
  avg_employment is null or avg_annual_pay is null as withheld,
  coalesce(avg_employment, 0)::double as jobs, coalesce(avg_annual_pay, 0)::double as pay
from lake.data.bls.qcew.state_annual
where year in (${[latest - 2, latest - 1, latest].join(", ")}) and ownership = 'private'
  and aggregation_level in ('sector', 'ownership_total') and in_us_total and industry_code <> '99'`);

  const years = [...new Set(rows.map((r) => r.year))].toSorted((a, b) => b - a);
  const counts = years.map((year) => {
    const cells = rows.filter((r) => r.year === year && r.sector);
    return { year, cells: cells.length, withheld: cells.filter((r) => r.withheld).length };
  });
  const chosen =
    counts.find((c) => c.withheld < COMPLETE * c.cells) ??
    counts.toSorted((a, b) => a.withheld / a.cells - b.withheld / b.cells)[0];
  if (chosen === undefined) throw new Error("state_annual has no private sector rows");
  const year = chosen.year;
  const here = rows.filter((r) => r.year === year);
  const nationalPay = new Map(
    national
      .filter((r) => r.year === year && (r.level === "sector" || r.level === "ownership_total"))
      .map((r) => [r.code, r.pay]),
  );

  const withheld: Withheld[] = [];
  let thin = 0;
  const bySector = new Map<string, { name: string; national: number; cells: Cell[] }>();
  // Per state: all private (own row), and its published sector jobs priced at national sector pay.
  const totals = new Map<string, { jobs: number; pay: number }>();
  const mixes = new Map<string, { jobs: number; priced: number }>();
  const nationalTotal = nationalPay.get("10");
  if (nationalTotal === undefined)
    throw new Error(`national_annual has no private total for ${String(year)}`);
  for (const r of here) {
    const s = stateOf(r.fips);
    if (!r.sector) {
      if (!r.withheld) totals.set(r.fips, { jobs: r.jobs, pay: r.pay });
      continue;
    }
    const national = nationalPay.get(r.code);
    if (national === undefined)
      throw new Error(`national_annual has no ${r.code} pay in ${String(year)}`);
    const sector = bySector.get(r.code) ?? { name: r.name, national, cells: [] };
    bySector.set(r.code, sector);
    if (r.withheld) {
      withheld.push({ state: s, sector: SECTORS[r.code] ?? r.name });
      continue;
    }
    const mix = mixes.get(r.fips) ?? { jobs: 0, priced: 0 };
    mixes.set(r.fips, { jobs: mix.jobs + r.jobs, priced: mix.priced + r.jobs * national });
    if (r.jobs < MIN_JOBS) {
      thin += 1;
      continue;
    }
    sector.cells.push({ state: s, ratio: r.pay / national, pay: r.pay, jobs: r.jobs });
  }

  const total: Cell[] = [];
  const within: Cell[] = [];
  const mix: Cell[] = [];
  for (const [fips, t] of totals) {
    const m = mixes.get(fips);
    if (m === undefined || m.jobs <= 0) continue;
    const s = stateOf(fips);
    const mixPay = m.priced / m.jobs;
    total.push({ state: s, ratio: t.pay / nationalTotal, pay: t.pay, jobs: t.jobs });
    mix.push({ state: s, ratio: mixPay / nationalTotal, pay: mixPay, jobs: t.jobs });
    within.push({ state: s, ratio: t.pay / mixPay, pay: t.pay, jobs: t.jobs });
  }

  return {
    year,
    preliminary: here.some((r) => r.preliminary),
    summary: [
      row("total", "total", "All private pay", "All private pay", nationalTotal, total),
      row(
        "within",
        "within",
        "from pay in sectors",
        "Pay within its sectors",
        nationalTotal,
        within,
      ),
      row("mix", "mix", "from sector mix", "Its mix of sectors", nationalTotal, mix),
    ],
    sectors: [...bySector]
      .map(([code, s]) => row("sector", code, SECTORS[code] ?? s.name, s.name, s.national, s.cells))
      .toSorted((a, b) => b.p90 / b.p10 - a.p90 / a.p10),
    states: [...new Map(here.map((r) => [r.fips, stateOf(r.fips)])).values()].toSorted((a, b) =>
      a.name.localeCompare(b.name),
    ),
    withheld,
    thin,
    skipped: counts.filter((c) => c.year > year),
  };
}
