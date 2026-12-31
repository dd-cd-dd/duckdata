import { scaleLinear, scaleLog, type ScaleContinuousNumeric } from "d3-scale";
import { TEXT } from "../../../font";
import { GOVERNMENT, loadAnnual, sectorGroup, type SectorGroup } from "../data";
import { formatChange, formatDollars, formatJobs, formatPercent } from "../format";

/** The pre-pandemic year every growth figure is measured from. */
export const BASE_YEAR = 2019;

/** The seven things compared, in axis order: of any pair, the earlier one goes across. */
export const MEASURE_KEYS = [
  "jobs",
  "hours",
  "women",
  "production",
  "jobGrowth",
  "pay",
  "realPayGrowth",
] as const;
export type Measure = (typeof MEASURE_KEYS)[number];

interface MeasureSpec {
  readonly label: string;
  readonly axis: string;
  /** Given for a log axis alone; a linear one takes its ticks from d3. */
  readonly logTicks?: readonly number[];
  readonly format: (v: number) => string;
  /** For axis ticks, where they are written shorter than in the tooltip. */
  readonly tick?: (v: number) => string;
}

export const MEASURES: Readonly<Record<Measure, MeasureSpec>> = {
  jobs: {
    label: "Jobs",
    axis: "Jobs (log scale)",
    logTicks: [1e4, 1e5, 1e6, 1e7],
    format: formatJobs,
    tick: (v) => formatJobs(v).replace(/\.0+(?=[KM])/, ""),
  },
  hours: {
    label: "Weekly hours",
    axis: "Average weekly hours",
    format: (v) => v.toFixed(1),
    tick: String,
  },
  women: {
    label: "Women",
    axis: "Women's share of jobs",
    format: (v) => formatPercent(v, 0),
  },
  production: {
    label: "Production workers",
    axis: "Production workers' share of jobs",
    format: (v) => formatPercent(v, 0),
  },
  jobGrowth: {
    label: "Job growth",
    axis: `Job growth since ${String(BASE_YEAR)}`,
    format: formatChange,
    tick: (v) => formatChange(v, 0),
  },
  pay: {
    label: "Hourly pay",
    axis: "Average hourly earnings (log scale)",
    logTicks: [10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
    format: formatDollars,
    tick: (v) => formatDollars(v, false),
  },
  realPayGrowth: {
    label: "Real pay growth",
    axis: `Real hourly pay growth since ${String(BASE_YEAR)}`,
    format: formatChange,
    tick: (v) => formatChange(v, 0),
  },
};

/** A figure written out, or `none` where BLS publishes no number. */
export const written = (v: number | null, format: (v: number) => string, none: string): string =>
  v === null ? none : format(v);

/** One industry in the latest annual year. */
export interface Industry {
  readonly code: string;
  readonly name: string;
  /** BLS's name for its supersector. */
  readonly sector: string;
  /** The supersectors it shares its colour with. */
  readonly group: SectorGroup;
  readonly jobs: number;
  readonly weekly: number | null;
  readonly values: Readonly<Record<Measure, number | null>>;
}

export interface Profiles {
  readonly year: number;
  /** The private partition, largest first. */
  readonly industries: readonly Industry[];
}

export async function loadProfiles(): Promise<Profiles> {
  const rows = (await loadAnnual()).filter((r) => r.partition && r.supersectorCode !== GOVERNMENT);
  const year = Math.max(...rows.map((r) => r.year));
  const base = new Map(rows.filter((r) => r.year === BASE_YEAR).map((r) => [r.code, r]));
  const share = (part: number | null, whole: number) => (part === null ? null : part / whole);
  const growth = (to: number | null, from: number | null = null) =>
    to === null || from === null ? null : to / from - 1;
  const industries = rows
    .filter((r) => r.year === year)
    .toSorted((a, b) => b.jobs - a.jobs)
    .map((r) => ({
      code: r.code,
      name: r.name,
      sector: r.supersector,
      group: sectorGroup(r.supersectorCode),
      jobs: r.jobs,
      weekly: r.weekly,
      values: {
        jobs: r.jobs,
        hours: r.hours,
        women: share(r.women, r.jobs),
        production: share(r.production, r.jobs),
        jobGrowth: growth(r.jobs, base.get(r.code)?.jobs),
        pay: r.hourly,
        realPayGrowth: growth(r.realHourly, base.get(r.code)?.realHourly),
      },
    }));
  return { year, industries };
}

/** An industry's place on a pair of measures. */
export interface Point {
  readonly industry: Industry;
  readonly x: number;
  readonly y: number;
}

export interface Pair {
  readonly key: `${Measure}|${Measure}`;
  readonly x: Measure;
  readonly y: Measure;
  /** The industries with both values, largest first. */
  readonly points: readonly Point[];
  /** Pearson's r over the points, each weighted by its jobs. */
  readonly r: number;
}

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

/** Every pair of measures, strongest correlation first; pay and jobs count by their logs, as plotted. */
export function correlate(industries: readonly Industry[]): Pair[] {
  const plotted = (m: Measure, v: number) => (MEASURES[m].logTicks ? Math.log(v) : v);
  return MEASURE_KEYS.flatMap((x, a) =>
    MEASURE_KEYS.slice(a + 1).map((y): Pair => {
      const points = industries.flatMap((industry) => {
        const { [x]: vx, [y]: vy } = industry.values;
        return vx === null || vy === null ? [] : [{ industry, x: vx, y: vy }];
      });
      const r = pearson(
        points.map((p) => [plotted(x, p.x), plotted(y, p.y), p.industry.jobs] as const),
      );
      return { key: `${x}|${y}`, x, y, points, r };
    }),
  ).toSorted((p, q) => Math.abs(q.r) - Math.abs(p.r));
}

/** A measure's scale over `values`, with 6% of the axis spare at each end for a bubble at the edge. */
export function scaleOf(
  m: Measure,
  values: readonly number[],
): ScaleContinuousNumeric<number, number> {
  const scale: ScaleContinuousNumeric<number, number> = MEASURES[m].logTicks
    ? scaleLog()
    : scaleLinear();
  scale.domain([Math.min(...values), Math.max(...values)]).range([0.06, 0.94]);
  return scale.domain([scale.invert(0), scale.invert(1)]);
}

export interface Circle {
  readonly point: Point;
  readonly x: number;
  readonly y: number;
  readonly r: number;
}

const CHAR_WIDTH = 5.7;

/**
 * Labels for the bubbles that matter: the two largest, the extremes on each axis and diagonal, then
 * the next largest. Each goes beside, above or below its bubble, never over another label or bubble
 * or off the plot, its name cut at a word near 28 characters or, where only that fits, near 16; one with
 * no such place is left out. `circles` come largest first.
 */
export function placeLabels(circles: readonly Circle[], width: number, height: number) {
  const scores: readonly ((c: Circle) => number)[] = [
    (c) => c.y,
    (c) => -c.y,
    (c) => -c.x,
    (c) => c.x,
    (c) => c.y / height - c.x / width,
    (c) => c.x / width - c.y / height,
  ];
  const extremes = scores.flatMap((f) => circles.toSorted((a, b) => f(a) - f(b)).slice(0, 1));
  const order = [...new Set([...circles.slice(0, 2), ...extremes, ...circles])];
  const h = TEXT.markLabel + 2;
  const boxes: { x: number; y: number; w: number; h: number }[] = [];
  const hit = (a: (typeof boxes)[number], b: (typeof boxes)[number]) =>
    a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  return order.slice(0, width < 500 ? 5 : 10).flatMap((circle) => {
    const { x, y, r } = circle;
    const { name } = circle.point.industry;
    const places = [28, 16].flatMap((most) => {
      const text =
        name.length <= most
          ? name
          : `${name.slice(0, most).replace(/,?( and| of| for| the)? \S*$/, "")}…`;
      const w = text.length * CHAR_WIDTH;
      return [
        { text, w, anchor: "start", x: x + r + 3, y, left: x + r + 3 },
        { text, w, anchor: "end", x: x - r - 3, y, left: x - r - 3 - w },
        { text, w, anchor: "middle", x, y: y - r - h / 2 - 1, left: x - w / 2 },
        { text, w, anchor: "middle", x, y: y + r + h / 2 + 1, left: x - w / 2 },
      ] as const;
    });
    const best = places.find((p) => {
      const box = { x: p.left, y: p.y - h / 2, w: p.w, h };
      const free =
        box.x >= 0 &&
        box.x + p.w <= width &&
        box.y >= 0 &&
        box.y + h <= height &&
        !boxes.some((b) => hit(b, box)) &&
        !circles.some(
          (d) =>
            d !== circle &&
            hit({ x: d.x - d.r * 0.9, y: d.y - d.r * 0.9, w: d.r * 1.8, h: d.r * 1.8 }, box),
        );
      if (free) boxes.push(box);
      return free;
    });
    return best === undefined ? [] : [{ circle, ...best }];
  });
}
