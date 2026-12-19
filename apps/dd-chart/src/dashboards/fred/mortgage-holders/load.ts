import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { ink, palette } from "../../../palette";

/** Each holder's share of the total, or its dollars. */
export type Measure = "share" | "dollars";

/** One Z.1 sector that holds one-to-four-family mortgages: a true leaf of the All Sectors total. */
interface Holder {
  readonly id: string;
  /** Z.1's sector name, as the series title gives it. */
  readonly name: string;
}

/** A band of the stack: one big holder, or the small ones folded together. */
export interface Band {
  readonly key: "banks" | "insurers" | "households" | "other" | "private" | "gses";
  readonly label: string;
  /** The label as it sits inside the band, one string a line. */
  readonly lines: readonly string[];
  /** What the band holds, for the tooltip and the table's header. */
  readonly gloss: string;
  readonly fill: string;
  readonly holders: readonly Holder[];
}

/** One quarter-end: every band's and every holder's millions of dollars, and their sum. */
export interface Quarter {
  /** Fractional year of the quarter's end: Q1 1952 is 1952.25, so a year's Q4 sits on the next tick. */
  readonly t: number;
  readonly label: string;
  /** Millions of dollars, one per band in BANDS order. */
  readonly bands: readonly number[];
  /** Millions of dollars by holder series id. */
  readonly holders: ReadonlyMap<string, number>;
  /** All Sectors (ASHMA), which the twelve leaves sum to. */
  readonly total: number;
}

const ALL_SECTORS = "ASHMA";

/**
 * The stack, bottom to top: the banks that held most mortgages to the 1980s sit on the floor, the
 * GSEs that hold most today hang from the ceiling, and between them the early holders (insurers,
 * households), the small ones and private-label securitisation. Plotly's categorical hues in a
 * fixed order; the small holders are grey. Validated on white: every adjacent pair clears ΔE 15
 * for normal vision and 8 under CVD except green to orange (7.9, protan), which the 2 px gaps and
 * direct labels carry, and orange sits just above the light band (L 0.79).
 *
 * GSEs and pools is sector 42, not 40 and 41 apart: in 2010 accounting rules moved about $3.5tn of
 * pools onto the GSEs' balance sheets, which split in two would draw a false cliff.
 */
export const BANDS: readonly Band[] = [
  {
    key: "banks",
    label: "Banks and thrifts",
    lines: ["Banks and thrifts"],
    gloss: "Private depository institutions: commercial banks, savings institutions, credit unions",
    fill: palette.categorical[0],
    holders: [{ id: "BOGZ1FL703065105Q", name: "Private depository institutions" }],
  },
  {
    key: "insurers",
    label: "Life insurers",
    lines: ["Life insurers"],
    gloss: "Life insurance companies",
    fill: palette.categorical[3],
    holders: [{ id: "BOGZ1FL543065105Q", name: "Life insurance companies" }],
  },
  {
    key: "households",
    label: "Households",
    lines: ["Households"],
    gloss: "Households and nonprofits: mostly sellers who financed the buyer themselves",
    fill: palette.categorical[1],
    holders: [{ id: "BOGZ1FL153065103Q", name: "Households and nonprofits" }],
  },
  {
    key: "other",
    label: "Others",
    lines: ["Others"],
    gloss: "Seven small holders, none ever above about 5%",
    fill: ink.axis,
    holders: [
      { id: "BOGZ1FL613065105Q", name: "Finance companies" },
      { id: "BOGZ1FL643065173Q", name: "Mortgage REITs" },
      { id: "BOGZ1FL213065103Q", name: "State and local governments" },
      { id: "BOGZ1FL313065105Q", name: "Federal government" },
      { id: "BOGZ1FL143065105Q", name: "Nonfinancial business" },
      { id: "BOGZ1FL573065103Q", name: "Private pension funds" },
      { id: "BOGZ1FL223065143Q", name: "State and local pensions" },
    ],
  },
  {
    key: "private",
    label: "Private-label securities",
    lines: ["Private-label"],
    gloss: "Issuers of asset-backed securities: pools with no government or GSE guarantee",
    fill: palette.categorical[4],
    holders: [{ id: "BOGZ1FL673065105Q", name: "Issuers of asset-backed securities" }],
  },
  {
    key: "gses",
    label: "Fannie, Freddie and agency pools",
    lines: ["Fannie, Freddie", "and agency pools"],
    gloss:
      "GSEs and agency- and GSE-backed pools: Fannie Mae, Freddie Mac, the Home Loan Banks, Ginnie Mae pools",
    fill: palette.categorical[2],
    holders: [{ id: "BOGZ1FL423065105Q", name: "GSEs and agency pools" }],
  },
];

export interface Holdings {
  /** Every quarter-end with values, oldest first: year-ends to 1951, then every quarter. */
  readonly quarters: readonly Quarter[];
  /** The first quarter the GSEs and pools held more than the banks. */
  readonly crossover: Quarter;
  /**
   * Each spell of the total below its running peak, deepest first: the peak, the lowest quarter,
   * and the first quarter back above the peak, unset while it has not got back.
   */
  readonly slumps: readonly {
    readonly peak: Quarter;
    readonly trough: Quarter;
    readonly regained: Quarter | undefined;
  }[];
}

/**
 * The twelve leaf holders of one-to-four-family mortgages and their All Sectors total, today's
 * values only. These are the only Z.1 sectors that sum exactly to ASHMA; the other 77 level series
 * for this instrument are aggregates or sub-items that would double count, so the sum is checked
 * every quarter. Z.1 has year-ends only before 1952: FRED fills the other quarters with nulls,
 * which are dropped. Values are in millions; the read is about 2 MB of one observations file.
 */
export async function loadHoldings(): Promise<Holdings> {
  const ids = [ALL_SECTORS, ...BANDS.flatMap((b) => b.holders.map((h) => h.id))];
  const rows = await query<{
    id: Utf8;
    year: Int32;
    quarter: Int32;
    value: Float64;
    millions: Bool;
  }>(
    `select series_id as id, year(date)::int as year, quarter(date)::int as quarter, value, units like 'Millions%' as millions
from lake.data.fred.series.observations
where latest and value is not null and series_id in (${ids.map((id) => `'${id}'`).join(", ")})`,
  );
  const byQuarter = new Map<number, Map<string, number>>();
  for (const row of rows) {
    if (!row.millions) throw new Error(`${row.id} has a latest value not in millions`);
    const key = row.year * 4 + row.quarter - 1;
    const values = byQuarter.get(key) ?? new Map<string, number>();
    values.set(row.id, row.value);
    byQuarter.set(key, values);
  }
  const quarters = [...byQuarter]
    .toSorted(([a], [b]) => a - b)
    .map(([key, values]): Quarter => {
      const year = Math.floor(key / 4);
      const label = `Q${String((key % 4) + 1)} ${String(year)}`;
      const total = values.get(ALL_SECTORS);
      const missing = ids.filter((id) => !values.has(id));
      if (total === undefined || missing.length > 0)
        throw new Error(`${label} has no value for ${missing.join(", ")}`);
      const bands = BANDS.map((b) =>
        b.holders.reduce((sum, h) => sum + (values.get(h.id) ?? 0), 0),
      );
      const sum = bands.reduce((a, b) => a + b, 0);
      if (Math.abs(sum - total) > total * 1e-3)
        throw new Error(
          `${label}: the twelve holders sum to ${String(sum)}, not the All Sectors ${String(total)}`,
        );
      return { t: (key + 1) / 4, label, bands, holders: values, total };
    });
  const [banks, gses] = [indexOf("banks"), indexOf("gses")];
  const crossover = quarters.find((q) => (q.bands[gses] ?? 0) > (q.bands[banks] ?? 0));
  if (crossover === undefined) throw new Error("The GSEs never held more than the banks");
  const slumps: { peak: Quarter; trough: Quarter; regained: Quarter | undefined }[] = [];
  let top: Quarter | undefined;
  for (const q of quarters) {
    const open = slumps.at(-1);
    if (top === undefined || q.total >= top.total) {
      if (open && open.peak === top && open.regained === undefined) open.regained = q;
      top = q;
    } else if (open?.peak === top && open.regained === undefined) {
      if (q.total < open.trough.total) open.trough = q;
    } else slumps.push({ peak: top, trough: q, regained: undefined });
  }
  slumps.sort((a, b) => a.trough.total / a.peak.total - b.trough.total / b.peak.total);
  return { quarters, crossover, slumps };
}

/** A band's place in BANDS. */
export function indexOf(key: Band["key"]): number {
  return BANDS.findIndex((b) => b.key === key);
}

/** "$15tn", "$541bn", "$80.2bn", "$6.3bn", "$0": three significant figures from millions. */
export function formatDollars(millions: number): string {
  if (millions === 0) return "$0";
  const [value, unit] =
    millions >= 1e6
      ? [millions / 1e6, "tn"]
      : millions >= 1e3
        ? [millions / 1e3, "bn"]
        : [millions, "m"];
  return `$${value.toPrecision(3).replace(/\.0+$|(\.\d*[1-9])0+$/, "$1")}${unit}`;
}
