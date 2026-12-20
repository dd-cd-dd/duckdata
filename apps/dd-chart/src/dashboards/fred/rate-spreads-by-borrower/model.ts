import { ink, palette } from "../../../palette";
import { formatSigned } from "../format";
import { BENCHMARK, type QuarterRow } from "./load";

/** A quarter on the shared x axis; `base` is the benchmark's mean rate in it. */
export interface Quarter {
  readonly year: number;
  readonly quarter: number;
  readonly base: number;
}

/** One index's quarter: absent from `values` where it did not price alongside the benchmark. */
interface Value {
  readonly rate: number;
  readonly spread: number;
}

/** How a line is drawn: a quiet line underneath, a lead line on top, a thinner black reference. */
export type Role = "lead" | "quiet" | "reference";

interface Line {
  readonly id: string;
  readonly label: string;
  readonly colour: string;
  readonly role: Role;
  /** Indexed like Spreads.quarters. */
  readonly values: readonly (Value | undefined)[];
  /** Mean spread by calendar year, weighted by days priced. */
  readonly years: ReadonlyMap<number, number>;
}

export interface Panel {
  readonly title: string;
  /** Its lines are an order, in steps of the sequential ramp, so they sit on a black field. */
  readonly ordered: boolean;
  readonly lines: readonly Line[];
  /** Lowest and highest quarter mean spread of its lines, widened to include 0, in bp. */
  readonly extent: readonly [number, number];
}

export interface Spreads {
  readonly quarters: readonly Quarter[];
  readonly years: readonly number[];
  readonly panels: readonly Panel[];
  /** Lowest and highest quarter mean spread over every line, in bp. */
  readonly extent: readonly [number, number];
}

// Credit score buckets darkest (worst score) to lightest (best).
const SCORES = [
  { code: "FLT680", label: "under 680", colour: palette.sequential.continuous(3.6) },
  { code: "FB680A699", label: "680–699", colour: palette.sequential.continuous(5.2) },
  { code: "FB700A719", label: "700–719", colour: palette.sequential.continuous(6.8) },
  { code: "FB720A739", label: "720–739", colour: palette.sequential.continuous(8.4) },
  { code: "FGE740", label: "740+", colour: palette.sequential.continuous(10) },
] as const;

/** The three panels and their lines, top of the legend first; ids are FRED's Optimal Blue ids. */
const PANELS: readonly {
  readonly title: string;
  readonly ordered: boolean;
  readonly lines: readonly {
    readonly id: string;
    readonly label: string;
    readonly colour: string;
    readonly role: Role;
  }[];
}[] = [
  {
    title: "By credit score, 20% or more down",
    ordered: true,
    lines: SCORES.map((s) => ({ ...s, id: `OBMMIC30YFLVLE80${s.code}`, role: "lead" })),
  },
  {
    title: "By credit score, less than 20% down",
    ordered: true,
    lines: SCORES.map((s) => ({ ...s, id: `OBMMIC30YFLVGT80${s.code}`, role: "lead" })),
  },
  {
    title: "By loan type",
    ordered: false,
    lines: [
      { id: "OBMMIJUMBO30YF", label: "Jumbo", colour: palette.categorical[0], role: "lead" },
      { id: "OBMMIFHA30YF", label: "FHA", colour: palette.categorical[1], role: "lead" },
      { id: "OBMMIVA30YF", label: "VA", colour: palette.categorical[2], role: "quiet" },
      { id: "OBMMIUSDA30YF", label: "USDA", colour: palette.categorical[3], role: "quiet" },
      { id: "OBMMIC30YF", label: "Conforming", colour: ink.primary, role: "reference" },
    ],
  },
];

const CONFORMING = "OBMMIC30YF";

export function buildSpreads(rows: readonly QuarterRow[]): Spreads {
  const key = (year: number, quarter: number) => year * 4 + quarter - 1;
  const benchmark = rows.filter((r) => r.id === BENCHMARK);
  const first = benchmark[0];
  const last = benchmark.at(-1);
  if (first === undefined || last === undefined) throw new Error("No benchmark quarters");
  const start = key(first.year, first.quarter);
  const base = new Map(benchmark.map((r) => [key(r.year, r.quarter), r.base]));
  const quarters: Quarter[] = [];
  for (let k = start; k <= key(last.year, last.quarter); k++) {
    const b = base.get(k);
    if (b === undefined) throw new Error("A gap in the benchmark's quarters");
    quarters.push({ year: Math.floor(k / 4), quarter: (k % 4) + 1, base: b });
  }
  const byId = new Map<string, QuarterRow[]>();
  for (const r of rows) {
    const own = byId.get(r.id);
    if (own === undefined) byId.set(r.id, [r]);
    else own.push(r);
  }
  const panels = PANELS.map((p): Panel => {
    let [lo, hi] = [0, 0];
    const lines = p.lines.flatMap((def): Line[] => {
      const own = byId.get(def.id);
      if (own === undefined) return [];
      const values: (Value | undefined)[] = quarters.map(() => undefined);
      const sums = new Map<number, { spread: number; days: number }>();
      for (const r of own) {
        values[key(r.year, r.quarter) - start] = { rate: r.rate, spread: r.spread };
        const s = sums.get(r.year) ?? { spread: 0, days: 0 };
        sums.set(r.year, { spread: s.spread + r.spread * r.days, days: s.days + r.days });
        [lo, hi] = [Math.min(lo, r.spread), Math.max(hi, r.spread)];
      }
      const years = new Map([...sums].map(([y, s]) => [y, s.spread / s.days]));
      return [{ ...def, values, years }];
    });
    return { title: p.title, ordered: p.ordered, lines, extent: [lo, hi] };
  });
  const years = [...new Set(quarters.map((p) => p.year))];
  const extent: readonly [number, number] = [
    Math.min(...panels.map((p) => p.extent[0])),
    Math.max(...panels.map((p) => p.extent[1])),
  ];
  return { quarters, years, panels, extent };
}

const line = (spreads: Spreads, id: string): Line | undefined =>
  spreads.panels.flatMap((p) => p.lines).find((l) => l.id === id);

/** The year a line's yearly spread (less `against`'s, if given) is highest or lowest. */
function extreme(
  of: Line,
  against: Line | undefined,
  pick: "max" | "min",
): { year: number; spread: number } | undefined {
  let best: { year: number; spread: number } | undefined;
  for (const [year, s] of of.years) {
    const spread = s - (against?.years.get(year) ?? 0);
    if (best === undefined || (pick === "max" ? spread > best.spread : spread < best.spread))
      best = { year, spread };
  }
  return best;
}

/** "+32 bp". */
export const formatBp = (bp: number): string => `${formatSigned(bp)} bp`;
/** "Q3 2024". */
export const formatQuarter = (p: Quarter): string => `Q${String(p.quarter)} ${String(p.year)}`;

/**
 * The finding, from yearly means: the worst credit bucket's premium at its peak year against the
 * last four quarters, then FHA and jumbo against the average conforming loan, each from its earlier
 * extreme year to its later one.
 */
export function takeaway(spreads: Spreads): string {
  const sentences: string[] = [];
  const worst = line(spreads, "OBMMIC30YFLVGT80FLT680");
  const peak = worst && extreme(worst, undefined, "max");
  const recent = worst?.values.slice(-4).filter((v) => v !== undefined) ?? [];
  if (peak !== undefined && recent.length > 0) {
    const now = recent.reduce((sum, v) => sum + v.spread, 0) / recent.length;
    sentences.push(
      `A credit score under 680 with less than 20% down cost ${String(Math.round(peak.spread))} bp more than the best-priced borrower in ${String(peak.year)}, and ${String(Math.round(now))} bp more over the last four quarters.`,
    );
  }
  const conforming = line(spreads, CONFORMING);
  const side = (bp: number) =>
    `${String(Math.abs(Math.round(bp)))} bp ${bp >= 0 ? "above" : "below"}`;
  const swings = ["OBMMIFHA30YF", "OBMMIJUMBO30YF"].flatMap((id) => {
    const l = line(spreads, id);
    const [hi, lo] = [l && extreme(l, conforming, "max"), l && extreme(l, conforming, "min")];
    if (l === undefined || hi === undefined || lo === undefined) return [];
    const [a, b] = hi.year < lo.year ? [hi, lo] : [lo, hi];
    return [{ label: l.label, a, b }];
  });
  const [fha, jumbo] = swings;
  if (fha !== undefined && jumbo !== undefined)
    sentences.push(
      `FHA loans went from ${side(fha.a.spread)} the average conforming rate in ${String(fha.a.year)} to ${side(fha.b.spread)} in ${String(fha.b.year)}; jumbo loans from ${side(jumbo.a.spread)} in ${String(jumbo.a.year)} to ${side(jumbo.b.spread)} in ${String(jumbo.b.year)}.`,
    );
  return sentences.join(" ");
}
