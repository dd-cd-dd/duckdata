import { ink, plotly } from "../../../palette";
import { GOVERNMENT, PRIVATE, loadAnnual, pearson, type AnnualRow } from "../data";
import { formatDollars, formatHours, formatJobs, formatPercent, formatChange } from "../format";

/** The pre-pandemic year every growth figure is measured from. */
export const BASE_YEAR = 2019;

/** One industry (or total private) in the latest annual year, with its base-year jobs and real pay. */
export interface Industry {
  readonly code: string;
  readonly name: string;
  readonly sectorCode: string;
  readonly sector: string;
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

export interface Profiles {
  readonly year: number;
  /** The private partition's industries that publish hours and earnings in both years. */
  readonly industries: readonly Industry[];
  readonly total: Industry;
  /** Jobs in partition industries with no published pay (private education, a few small ones). */
  readonly unpaidJobs: number;
  /** The latest year's real earnings average 11 months (October 2025 was never collected). */
  readonly omitOctober: boolean;
}

/** The private partition and total private, in the base year and the latest. */
export async function loadProfiles(): Promise<Profiles> {
  const rows = (await loadAnnual()).filter(
    (r) => r.code === PRIVATE || (r.partition && r.supersectorCode !== GOVERNMENT),
  );
  const year = Math.max(...rows.map((r) => r.year));
  const base = new Map(rows.filter((r) => r.year === BASE_YEAR).map((r) => [r.code, r]));
  const latest = rows.filter((r) => r.year === year);
  const profile = (n: AnnualRow): Industry[] => {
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
            sectorCode: n.supersectorCode,
            sector: n.supersector,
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
  const totalRow = latest.find((r) => r.code === PRIVATE);
  const total = totalRow === undefined ? undefined : profile(totalRow)[0];
  if (totalRow === undefined || total === undefined)
    throw new Error("annual has no total private row with pay for the latest year");
  const parts = latest.filter((r) => r !== totalRow);
  return {
    year,
    industries: parts.flatMap(profile),
    total,
    unpaidJobs: parts.filter((r) => r.hourly === null).reduce((s, r) => s + r.jobs, 0),
    omitOctober: totalRow.omitOctober,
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
  readonly value: (i: Industry) => number | null;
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
    axis: "Production and nonsupervisory workers' share of jobs",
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
    ticks: [1e4, 2e4, 5e4, 1e5, 2e5, 5e5, 1e6, 2e6, 5e6, 1e7, 2e7],
    tick: formatJobs,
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
    ticks: [10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 100, 120],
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

/** An industry placed on the current pair of measures. */
export interface Point {
  readonly industry: Industry;
  readonly x: number;
  readonly y: number;
}

export interface Pair {
  readonly x: Measure;
  readonly y: Measure;
  /** Pearson's r over the industries with both values, each weighted by its jobs. */
  readonly r: number;
  /** The same counting every industry once. */
  readonly rEach: number;
  readonly n: number;
}

export const pairKey = (p: { readonly x: Measure; readonly y: Measure }): string => `${p.x}|${p.y}`;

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
        rEach: pearson(both.map(([vx, vy]) => [vx, vy, 1] as const)),
        n: both.length,
      };
    }),
  ).toSorted((p, q) => Math.abs(q.r) - Math.abs(p.r));
}

/** Supersectors in code order, each with its fixed categorical colour. */
export interface Sector {
  readonly code: string;
  readonly name: string;
  readonly colour: string;
}

export function sectorsOf(industries: readonly Industry[]): Sector[] {
  const names = new Map(industries.map((i) => [i.sectorCode, i.sector]));
  return [...names.keys()].toSorted().map((code, k) => ({
    code,
    name: names.get(code) ?? code,
    colour: plotly.categorical[k % plotly.categorical.length] ?? ink.mixed,
  }));
}

/**
 * Labels short enough for the plot, by industry code: a name of up to 36 characters whole, else
 * the part before its first comma, and the next part too when that alone is shared (the two
 * "Merchant wholesalers"); cut at a word near 34 characters.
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
      return [i.code, cut(i.name.length <= 36 ? i.name : shared ? `${head}, ${next}` : head)];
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

export const FONT_SIZE = 11;
const CHAR_WIDTH = 6.1;

/**
 * Labels for the bubbles that matter, placed greedily in priority order beside, then above or below
 * their bubble: never over another label or off the plot, and over as few other bubbles as can be.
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
  blocked: readonly {
    readonly x: number;
    readonly y: number;
    readonly w: number;
    readonly h: number;
  }[],
): Placed[] {
  const boxes = [...blocked];
  const placed: Placed[] = [];
  const hit = (a: (typeof boxes)[number], b: (typeof boxes)[number]) =>
    a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  for (const key of order) {
    const c = circles.find((c) => c.key === key);
    if (c === undefined) continue;
    const w = c.text.length * CHAR_WIDTH;
    const h = FONT_SIZE + 2;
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
    const scored = options
      .filter(
        (o) =>
          o.box.x >= 0 &&
          o.box.x + o.box.w <= width &&
          o.box.y >= 0 &&
          o.box.y + o.box.h <= height &&
          !boxes.some((b) => hit(b, o.box)),
      )
      .map((o) => ({
        o,
        over: circles.filter(
          (d) =>
            d.key !== key &&
            hit({ x: d.x - d.r * 0.7, y: d.y - d.r * 0.7, w: d.r * 1.4, h: d.r * 1.4 }, o.box),
        ).length,
      }))
      .toSorted((a, b) => a.over - b.over);
    const best = scored[0];
    if (best === undefined || best.over > 2) continue;
    boxes.push(best.o.box);
    placed.push({ key, x: best.o.x, y: best.o.y, anchor: best.o.anchor, text: c.text });
  }
  return placed;
}
