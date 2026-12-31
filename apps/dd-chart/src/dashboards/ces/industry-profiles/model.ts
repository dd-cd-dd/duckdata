import { GOVERNMENT, loadAnnual, sectorGroup, type AnnualRow, type SectorGroup } from "../data";
import { TEXT } from "../../../font";
import { formatDollars, formatHours, formatJobs, formatPercent, formatChange } from "../format";

/** The pre-pandemic year every growth figure is measured from. */
export const BASE_YEAR = 2019;

/** One industry in the latest annual year, with its base-year jobs and real pay. */
export interface Figures {
  readonly code: string;
  readonly name: string;
  readonly jobs: number;
  readonly jobsBase: number;
  /** Women's and production workers' shares of jobs; null where BLS publishes no count. */
  readonly women: number | null;
  readonly production: number | null;
  readonly hours: number;
  readonly pay: number;
  readonly weekly: number;
  readonly realPay: number;
  readonly realPayBase: number;
}

export interface Industry extends Figures {
  /** BLS's name for its supersector. */
  readonly sector: string;
  /** The supersectors it shares its colour with. */
  readonly group: SectorGroup;
}

export interface Profiles {
  readonly year: number;
  /** The private partition's industries that publish hours and earnings in both years. */
  readonly industries: readonly Industry[];
}

/** The private partition, in the base year and the latest. */
export async function loadProfiles(): Promise<Profiles> {
  const rows = (await loadAnnual()).filter((r) => r.partition && r.supersectorCode !== GOVERNMENT);
  const year = Math.max(...rows.map((r) => r.year));
  const base = new Map(rows.filter((r) => r.year === BASE_YEAR).map((r) => [r.code, r]));
  const latest = rows.filter((r) => r.year === year);
  const profile = (n: AnnualRow): Figures[] => {
    const b = base.get(n.code);
    return b === undefined ||
      b.realHourly === null ||
      n.hourly === null ||
      n.hours === null ||
      n.weekly === null ||
      n.realHourly === null
      ? []
      : [
          {
            code: n.code,
            name: n.name,
            jobs: n.jobs,
            jobsBase: b.jobs,
            women: n.women === null ? null : n.women / n.jobs,
            production: n.production === null ? null : n.production / n.jobs,
            hours: n.hours,
            pay: n.hourly,
            weekly: n.weekly,
            realPay: n.realHourly,
            realPayBase: b.realHourly,
          },
        ];
  };
  return {
    year,
    industries: latest.flatMap((r) =>
      profile(r).map((figures) => ({
        ...figures,
        sector: r.supersector,
        group: sectorGroup(r.supersectorCode),
      })),
    ),
  };
}

/** The seven things compared, in axis order: of any pair, the earlier one goes across. */
const MEASURE_KEYS = [
  "hours",
  "women",
  "production",
  "jobs",
  "jobGrowth",
  "pay",
  "realPayGrowth",
] as const;
export type Measure = (typeof MEASURE_KEYS)[number];

export const formatR = (r: number): string =>
  `${r > 0 ? "+" : r < 0 ? "−" : ""}${Math.abs(r).toFixed(2)}`;

interface MeasureSpec {
  /** For the readout: "hourly pay". */
  readonly name: string;
  /** For the ladder's rows: "production". */
  readonly short: string;
  readonly axis: string;
  readonly log: boolean;
  /** Log axes take their ticks from this list; linear ones from d3. */
  readonly ticks: readonly number[];
  readonly tick: (v: number) => string;
  readonly format: (v: number) => string;
  /** The value, or null where BLS publishes no number for the industry. */
  readonly value: (i: Figures) => number | null;
}

export const MEASURES: Readonly<Record<Measure, MeasureSpec>> = {
  hours: {
    name: "weekly hours",
    short: "hours",
    axis: "Average weekly hours",
    log: false,
    ticks: [],
    tick: String,
    format: formatHours,
    value: (i) => i.hours,
  },
  women: {
    name: "women's share",
    short: "women",
    axis: "Women's share of jobs",
    log: false,
    ticks: [],
    tick: (v) => formatPercent(v, 0),
    format: (v) => formatPercent(v, 0),
    value: (i) => i.women,
  },
  production: {
    name: "production workers' share",
    short: "production",
    axis: "Production workers' share of jobs",
    log: false,
    ticks: [],
    tick: (v) => formatPercent(v, 0),
    format: (v) => formatPercent(v, 0),
    value: (i) => i.production,
  },
  jobs: {
    name: "jobs",
    short: "jobs",
    axis: "Jobs (log scale)",
    log: true,
    ticks: [1e4, 1e5, 1e6, 1e7],
    tick: (v) => formatJobs(v).replace(/\.0+(?=[KM])/, ""),
    format: formatJobs,
    value: (i) => i.jobs,
  },
  jobGrowth: {
    name: "job growth",
    short: "job growth",
    axis: `Job growth since ${String(BASE_YEAR)}`,
    log: false,
    ticks: [],
    tick: (v) => formatChange(v, 0),
    format: formatChange,
    value: (i) => i.jobs / i.jobsBase - 1,
  },
  pay: {
    name: "hourly pay",
    short: "hourly pay",
    axis: "Average hourly earnings (log scale)",
    log: true,
    ticks: [10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
    tick: (v) => formatDollars(v, false),
    format: formatDollars,
    value: (i) => i.pay,
  },
  realPayGrowth: {
    name: "real pay growth",
    short: "real pay growth",
    axis: `Real hourly pay growth since ${String(BASE_YEAR)}`,
    log: false,
    ticks: [],
    tick: (v) => formatChange(v, 0),
    format: formatChange,
    value: (i) => i.realPay / i.realPayBase - 1,
  },
};

/** A place on the current pair of measures. */
export interface Place {
  readonly x: number;
  readonly y: number;
}

export interface Point extends Place {
  readonly industry: Industry;
}

export interface Pair {
  readonly x: Measure;
  readonly y: Measure;
  /** Pearson's r over the industries with both values, each weighted by its jobs. */
  readonly r: number;
}

export const pairKey = (p: { readonly x: Measure; readonly y: Measure }): string => `${p.x}|${p.y}`;

/** Pearson's r of [x, y, weight] triples; 0 when either side has no spread. */
function pearson(points: readonly (readonly [number, number, number])[]): number {
  const w = points.reduce((s, [, , wi]) => s + wi, 0);
  const mx = points.reduce((s, [x, , wi]) => s + wi * x, 0) / w;
  const my = points.reduce((s, [, y, wi]) => s + wi * y, 0) / w;
  let [sxy, sxx, syy] = [0, 0, 0];
  for (const [x, y, wi] of points) {
    sxy += wi * (x - mx) * (y - my);
    sxx += wi * (x - mx) ** 2;
    syy += wi * (y - my) ** 2;
  }
  return sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : 0;
}

/**
 * Every pair of measures with its correlation, strongest (by the jobs-weighted r) first. Pay and
 * jobs are correlated on their logs, as plotted.
 */
export function correlate(industries: readonly Industry[]): Pair[] {
  const plotted = (m: Measure, i: Industry) => {
    const v = MEASURES[m].value(i);
    return v === null ? null : MEASURES[m].log ? Math.log(v) : v;
  };
  return MEASURE_KEYS.flatMap((x, a) =>
    MEASURE_KEYS.slice(a + 1).map((y): Pair => {
      const both = industries.flatMap((i) => {
        const [vx, vy] = [plotted(x, i), plotted(y, i)];
        return vx === null || vy === null ? [] : [[vx, vy, i.jobs] as const];
      });
      return {
        x,
        y,
        r: pearson(both),
      };
    }),
  ).toSorted((p, q) => Math.abs(q.r) - Math.abs(p.r));
}

/**
 * Labels short enough for the plot, by industry code: a name of up to 36 characters whole, else
 * the part before its first comma, and the next part too when that alone is shared (the two
 * "Merchant wholesalers"); cut at a word near 34 characters. The largest employer, food services and
 * drinking places, goes by its first half, which has room beside its bubble.
 */
export function labelsOf(industries: readonly Industry[]): Map<string, string> {
  const parts = (name: string) => name.split(", ");
  const heads = industries.map((i) => parts(i.name)[0] ?? i.name);
  const cut = (text: string) => {
    if (text.length <= 36) return text;
    const head = text.slice(0, 32);
    return `${head.slice(0, Math.max(head.lastIndexOf(" "), 16)).replace(/,? (and|of|for|the)$/, "")}…`;
  };
  return new Map(
    industries.map((i, k) => {
      const [head = i.name, next = ""] = parts(i.name);
      const shared = heads.filter((h) => h === heads[k]).length > 1;
      return [
        i.code,
        i.name === "Food services and drinking places"
          ? "Food services"
          : cut(i.name.length <= 36 ? i.name : shared ? `${head}, ${next}` : head),
      ];
    }),
  );
}

interface Placed {
  readonly key: string;
  readonly x: number;
  readonly y: number;
  readonly anchor: "start" | "middle" | "end";
  readonly text: string;
}

const CHAR_WIDTH = 5.7;

/**
 * Labels for the bubbles that matter, placed greedily in priority order beside, then above or below
 * their bubble: never over another label or bubble, or off the plot.
 */
export function placeLabels(
  circles: readonly {
    readonly key: string;
    readonly x: number;
    readonly y: number;
    readonly r: number;
    readonly text: string;
  }[],
  order: readonly string[],
  width: number,
  height: number,
): Placed[] {
  const boxes: { x: number; y: number; w: number; h: number }[] = [];
  const placed: Placed[] = [];
  const hit = (a: (typeof boxes)[number], b: (typeof boxes)[number]) =>
    a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  for (const key of order) {
    const c = circles.find((c) => c.key === key);
    if (c === undefined) continue;
    const w = c.text.length * CHAR_WIDTH;
    const h = TEXT.markLabel + 2;
    const options = [
      {
        anchor: "start",
        x: c.x + c.r + 3,
        y: c.y,
        box: { x: c.x + c.r + 3, y: c.y - h / 2, w, h },
      },
      {
        anchor: "end",
        x: c.x - c.r - 3,
        y: c.y,
        box: { x: c.x - c.r - 3 - w, y: c.y - h / 2, w, h },
      },
      {
        anchor: "middle",
        x: c.x,
        y: c.y - c.r - h / 2 - 1,
        box: { x: c.x - w / 2, y: c.y - c.r - h - 1, w, h },
      },
      {
        anchor: "middle",
        x: c.x,
        y: c.y + c.r + h / 2 + 1,
        box: { x: c.x - w / 2, y: c.y + c.r + 1, w, h },
      },
    ] as const;
    const best = options.find(
      (o) =>
        o.box.x >= 0 &&
        o.box.x + o.box.w <= width &&
        o.box.y >= 0 &&
        o.box.y + o.box.h <= height &&
        !boxes.some((b) => hit(b, o.box)) &&
        !circles.some(
          (d) =>
            d.key !== key &&
            hit({ x: d.x - d.r * 0.9, y: d.y - d.r * 0.9, w: d.r * 1.8, h: d.r * 1.8 }, o.box),
        ),
    );
    if (best === undefined) continue;
    boxes.push(best.box);
    placed.push({ key, x: best.x, y: best.y, anchor: best.anchor, text: c.text });
  }
  return placed;
}
