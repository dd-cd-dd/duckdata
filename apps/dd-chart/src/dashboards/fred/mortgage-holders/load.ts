import type { Float64, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { palette } from "../../../palette";
import { OTHERS } from "../neutral";

/** Each holder's share of the total, or its dollars. */
export type Measure = "share" | "dollars";

/** A band of the stack: one big holder, or the small ones folded together. */
export interface Band {
  readonly label: string;
  /** What the band holds, shown on hovering the key and the table's header. */
  readonly gloss: string;
  readonly fill: string;
  /** The Z.1 series it sums. */
  readonly ids: readonly string[];
}

/** One quarter-end, in millions of dollars. */
export interface Quarter {
  /** Fractional year of the quarter's end: Q1 1952 is 1952.25, so a year's Q4 sits on the next tick. */
  readonly t: number;
  readonly label: string;
  /** One per band in BANDS order. */
  readonly bands: readonly number[];
  /** By series id. */
  readonly holders: ReadonlyMap<string, number>;
  readonly total: number;
}

const ALL_SECTORS = "ASHMA";

/** The holders in the "Others" band, by series id. */
export const SMALL: ReadonlyMap<string, string> = new Map([
  ["BOGZ1FL613065105Q", "Finance companies"],
  ["BOGZ1FL643065173Q", "Mortgage REITs"],
  ["BOGZ1FL213065103Q", "State and local governments"],
  ["BOGZ1FL313065105Q", "Federal government"],
  ["BOGZ1FL143065105Q", "Nonfinancial business"],
  ["BOGZ1FL573065103Q", "Private pension funds"],
  ["BOGZ1FL223065143Q", "State and local pensions"],
]);

/** The stack, top to bottom: today's biggest holders hang from the ceiling, the banks sit on the floor. */
export const BANDS: readonly Band[] = [
  {
    label: "Fannie, Freddie and agency pools",
    gloss:
      "GSEs and agency- and GSE-backed pools: Fannie Mae, Freddie Mac, the Home Loan Banks, Ginnie Mae pools",
    fill: palette.categorical[2],
    // GSEs and pools together: apart, they show a false cliff in 2010, when new accounting rules
    // moved $4.3tn of pools onto the GSEs' balance sheets.
    ids: ["BOGZ1FL423065105Q"],
  },
  {
    label: "Private-label securities",
    gloss: "Issuers of asset-backed securities: pools with no government or GSE guarantee",
    fill: palette.categorical[4],
    ids: ["BOGZ1FL673065105Q"],
  },
  {
    label: "Others",
    gloss: [...SMALL.values()].join(", "),
    fill: OTHERS,
    ids: [...SMALL.keys()],
  },
  {
    label: "Households",
    gloss: "Households and nonprofits: mostly sellers who financed the buyer themselves",
    fill: palette.categorical[1],
    ids: ["BOGZ1FL153065103Q"],
  },
  {
    label: "Life insurers",
    gloss: "Life insurance companies",
    fill: palette.categorical[3],
    ids: ["BOGZ1FL543065105Q"],
  },
  {
    label: "Banks and thrifts",
    gloss: "Private depository institutions: commercial banks, savings institutions, credit unions",
    fill: palette.categorical[0],
    ids: ["BOGZ1FL703065105Q"],
  },
];

/**
 * Every quarter-end, oldest first; Z.1 has only year-ends before 1952. The twelve holders are the
 * sectors that sum exactly to All Sectors: its other series are aggregates or parts of these.
 */
export async function loadQuarters(): Promise<readonly Quarter[]> {
  const ids = [ALL_SECTORS, ...BANDS.flatMap((b) => b.ids)];
  const rows = await query<{ id: Utf8; label: Utf8; t: Float64; value: Float64 }>(
    `select series_id as id, 'Q' || quarter(date) || ' ' || year(date) as label, year(date) + quarter(date) / 4 as t, value
from lake.data.fred.series.observations
where latest and value is not null and units like 'Millions%' and series_id in ('${ids.join("', '")}')
order by date`,
  );
  const quarters = new Map<string, { readonly t: number; readonly holders: Map<string, number> }>();
  for (const { id, label, t, value } of rows) {
    const quarter = quarters.get(label) ?? { t, holders: new Map<string, number>() };
    quarter.holders.set(id, value);
    quarters.set(label, quarter);
  }
  return [...quarters].map(([label, { t, holders }]) => {
    const [total = 0, ...values] = ids.map((id) => {
      const value = holders.get(id);
      if (value === undefined) throw new Error(`${label} has no value in millions for ${id}`);
      return value;
    });
    const sum = values.reduce((a, b) => a + b, 0);
    if (Math.abs(sum - total) > total * 1e-3)
      throw new Error(
        `${label}: the holders sum to ${String(sum)}, not the All Sectors ${String(total)}`,
      );
    const bands = BANDS.map((b) => b.ids.reduce((s, id) => s + (holders.get(id) ?? 0), 0));
    return { t, label, bands, holders, total };
  });
}

/** "$15tn", "$541bn", "$80.2bn", "$0": three significant figures from millions. */
export function formatDollars(millions: number): string {
  if (millions === 0) return "$0";
  const [value, unit] =
    millions >= 1e6
      ? [millions / 1e6, "tn"]
      : millions >= 1e3
        ? [millions / 1e3, "bn"]
        : [millions, "m"];
  return `$${String(Number(value.toPrecision(3)))}${unit}`;
}
