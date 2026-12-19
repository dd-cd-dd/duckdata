import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { HOME_BUYERS } from "./home-buyers";

/** The place in `palette.colors` a category takes. */
type Slot = 0 | 1 | 2 | 3 | 4;

// Near-normal across metros (skew under 0.45), each with its own centre and spread; lowest paid first.
const OCCUPATIONS = [
  { code: "41-2031", name: "Retail salespeople", slot: 0 },
  { code: "21-1093", name: "Social service assistants", slot: 1 },
  { code: "47-2061", name: "Construction laborers", slot: 2 },
  { code: "21-1018", name: "Mental health counselors", slot: 3 },
  { code: "11-9151", name: "Social service managers", slot: 4 },
] as const;

export interface Occupation {
  readonly name: string;
  readonly slot: Slot;
  /** The mean annual wage of each metro that publishes one, ascending, in dollars. */
  readonly wages: readonly number[];
}

export async function loadOccupations(): Promise<Occupation[]> {
  const rows = await query<{ code: Utf8; wage: Float64 }>(`
select occupation_code as code, annual_mean_wage::double as wage
from lake.data.bls.oews.metro
where year = 2025 and annual_mean_wage is not null
  and occupation_code in (${OCCUPATIONS.map((o) => `'${o.code}'`).join(", ")})
order by wage`);
  return OCCUPATIONS.map(({ code, name, slot }) => {
    const wages = rows.filter((r) => r.code === code).map((r) => r.wage);
    if (wages.length === 0) throw new Error(`no metro publishes pay for ${name}`);
    return { name, slot, wages };
  });
}

// Bottom of the stack first.
export const SECTORS = [
  { code: "30000000", name: "Manufacturing", slot: 0 },
  { code: "40000000", name: "Trade, transport, utilities", slot: 1 },
  { code: "60000000", name: "Professional and business", slot: 2 },
  { code: "65000000", name: "Education and health", slot: 3 },
  { code: "70000000", name: "Leisure and hospitality", slot: 4 },
] as const;

export interface Sector {
  readonly name: string;
  readonly slot: Slot;
  /** Its band of the stack, one per year in year order; y1 - y0 is its jobs. */
  readonly band: readonly { readonly year: number; readonly y0: number; readonly y1: number }[];
}

export async function loadSectors(): Promise<Sector[]> {
  const rows = await query<{ year: Int32; code: Utf8; jobs: Float64 }>(`
select year::int as year, industry_code as code, employment::double as jobs
from lake.data.bls.ces.annual
where industry_code in (${SECTORS.map((s) => `'${s.code}'`).join(", ")})
order by year`);
  if (rows.length === 0) throw new Error("lake.data.bls.ces.annual returned no rows");
  const top = new Map<number, number>();
  return SECTORS.map(({ code, name, slot }) => ({
    name,
    slot,
    band: rows
      .filter((r) => r.code === code)
      .map(({ year, jobs }) => {
        const y0 = top.get(year) ?? 0;
        top.set(year, y0 + jobs);
        return { year, y0, y1: y0 + jobs };
      }),
  }));
}

export const SEXES = [
  { name: "Women", slot: 0 },
  { name: "Men", slot: 1 },
] as const;

export interface Buyers {
  readonly state: string;
  readonly sex: (typeof SEXES)[number]["name"];
  readonly slot: (typeof SEXES)[number]["slot"];
  readonly loans: number;
  /** Medians, in dollars. */
  readonly income: number;
  readonly value: number;
}

/** Most loans first, so small bubbles are drawn over large ones. */
export const buyers: readonly Buyers[] = HOME_BUYERS.flatMap(
  ([state, womenLoans, womenIncome, womenValue, menLoans, menIncome, menValue]): Buyers[] => [
    { state, sex: "Women", slot: 0, loans: womenLoans, income: womenIncome, value: womenValue },
    { state, sex: "Men", slot: 1, loans: menLoans, income: menIncome, value: menValue },
  ],
).toSorted((a, b) => b.loans - a.loans);
