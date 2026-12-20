import { LIMIT, type Axis, type Space } from "../../palette/space";
import { deltaE, type Hex } from "../../palette/colour";
import {
  degrees,
  GREY,
  hueBetween,
  hueOf,
  neighbours,
  sampled,
  sampleAround,
  sampleSolid,
  unit,
  type Hue,
  type Sampled,
} from "./candidates";
import type { Outcome, SparseProgram, Status } from "./highs";

// One missing colour as a program HiGHS can solve. CIEDE2000 is neither linear nor convex, so it
// cannot be a formula in one: the colours are sampled, their distances are worked out beforehand,
// and the program only chooses. Each sample is a column x that is 1 if it is the colour and 0 if
// not, and the rows are:
//
//   chosen                       the x of all samples add up to 1
//   one per restriction          the x of the samples that break it add up to 0
//
// The objective adds up x times the sample's cost. Written as "the distance of the chosen colour is
// at least 15", a restriction would also admit half of a colour too near and half of one far away,
// which HiGHS then has to branch on; as a sum over the samples that break it, there is no such
// half and the first relaxation already has the answer.

/** What the solver is asked for. Distances are CIEDE2000, hues degrees. */
export interface Parameters {
  /** The limits of the builder: hue, chroma and lightness. */
  readonly space: Space;
  /** The hue to stay closest to: unless changed, that of the colour taken out. */
  readonly hue: Hue;
  /** The furthest the colour may be from that hue; 180 allows every hue, and greys. */
  readonly hueWithin: number;
  /** Whether the average distance to the other colours should be the least there is or the greatest. */
  readonly average: "least" | "greatest";
  /**
   * How much each of the other colours counts in that average, in their order: at 2 twice as much as
   * at 1. One at 0 is left out, of `apart` too. If all are at 0 they count the same.
   */
  readonly weights: readonly number[];
  /**
   * How closeness in hue and average distance make one order.
   *
   * "distance only": the hue plays no part but for `hueWithin`.
   *
   * "hue first": a colour closer in hue always wins, and the average distance decides between equals.
   * Hardly two colours have exactly the same hue, so equal means within the same `step` of degrees,
   * at least 1: at 5, colours 0 to 5 degrees away tie, then those 5 to 10 away.
   *
   * "weighed": each degree away from the hue is worth `perDegree` of average distance.
   */
  readonly priority:
    | { readonly kind: "distance only" }
    | { readonly kind: "hue first"; readonly step: number }
    | { readonly kind: "weighed"; readonly perDegree: number };
  /** The least distance to each of the other colours. */
  readonly apart: number;
  /** The least distance to the figure background and to the ink. */
  readonly fromPage: number;
  readonly fromInk: number;
  /** The least distance between any two of the colours it offers to choose from. */
  readonly between: number;
}

/** Down to a tenth, the finest step of the distances asked for. */
const tenths = (value: number): number => Math.floor(value * 10) / 10;

/**
 * What the solver opens with: the greatest average distance to the others, whatever the hue. The rest
 * are restrictions that leave a palette no worse than it was. For one of its colours:
 *
 * - As far from each of the others as they are from one another or as the one taken out was,
 *   whichever is more, up to 25: two near copies among the others do not allow a third.
 * - As much chroma as the dullest of the others, but 30 to 50, or half of the most the space allows.
 * - 15 from the background and the ink, so that none of the colours to choose from is too faint.
 *
 * For the background, which may be any colour at all:
 *
 * - 15 from each colour drawn on it.
 * - As far from the ink as it was, up to 40, about where black text on a grey reaches a contrast of
 *   4.5: 15 would do for a mark, but not for text.
 */
export function startingParameters(
  space: Space,
  missing: Missing,
  removed: Hex,
  others: readonly Hex[],
  ink: Hex,
): Parameters {
  const shared = {
    hue: hueOf(sampled(removed)),
    hueWithin: 180,
    average: "greatest",
    weights: others.map(() => 1),
    priority: { kind: "distance only" },
    between: 10,
  } as const;
  if (missing === "background")
    return {
      ...shared,
      space: { h: [0, LIMIT.h], c: [0, LIMIT.c], l: [0, LIMIT.l] },
      apart: 15,
      fromPage: 0,
      fromInk: tenths(Math.min(40, Math.max(15, deltaE(removed, ink)))),
    };
  const closest = Math.min(
    ...others.flatMap((a, i) => others.slice(i + 1).map((b) => deltaE(a, b))),
  );
  const own = Math.min(...others.map((other) => deltaE(removed, other)));
  const dullest = Math.min(...others.map((other) => sampled(other).c));
  const [least, most] = space.c;
  const chroma = Math.floor(Math.min(50, Math.max(30, dullest), most / 2));
  return {
    ...shared,
    space: { ...space, c: [Math.max(least, chroma), most] },
    apart: tenths(Math.min(25, Math.max(closest, own))),
    fromPage: 15,
    fromInk: 15,
  };
}

/** What is taken out: one of the seven colours, or the figure background behind them all. */
export type Missing = "colour" | "background";
/** The same as the window names it: a swatch by its id. */
export type Slot = number | "background";

export interface Problem {
  readonly missing: Missing;
  /** The colours that stay: six, or all seven around a missing background. */
  readonly others: readonly Hex[];
  /** The figure background. Where that is missing, the one taken out, and `fromPage` is 0. */
  readonly page: Hex;
  readonly ink: Hex;
  readonly parameters: Parameters;
}

export interface Candidate extends Sampled {
  /** To each of the other colours, in their order. */
  readonly distances: readonly number[];
  /** Each counted by its weight. */
  readonly averageDistance: number;
  /** To the nearest of those that count. */
  readonly leastDistance: number;
  readonly fromPage: number;
  readonly fromInk: number;
  /** Degrees from the hue asked for; 180 for a grey, unless a grey was asked for. */
  readonly hueAway: number;
  /** What the solver makes the least of. */
  readonly cost: number;
  /**
   * The restrictions it breaks, each with about how far it is from keeping to it in CIEDE2000
   * units, so that degrees and lightness compare. The solver may only choose one that breaks none.
   */
  readonly breaks: ReadonlyMap<Restriction, number>;
}

/** The parameters that rule colours out. */
export type Restriction = Axis | "hueWithin" | "apart" | "fromPage" | "fromInk";
const RESTRICTIONS = ["h", "c", "l", "hueWithin", "apart", "fromPage", "fromInk"] as const;
/** What the panel calls each, at its control and where it is in the way. */
export const NAMES: Readonly<Record<Restriction, string>> = {
  h: "Hue",
  c: "Chroma",
  l: "Lightness",
  hueWithin: "At most this far from the hue",
  apart: "At least this far from each colour",
  fromPage: "At least this far from the background",
  fromInk: "At least this far from font & marker",
};

export interface Model {
  readonly problem: Problem;
  /** In the order of the program's columns. */
  readonly candidates: readonly Candidate[];
  readonly program: SparseProgram;
  /** CIEDE2000 units between neighbours where the sampling is finest, about. */
  readonly spacing: number;
}

/** Whether it matters how far a colour is from the hue. */
export const countsHue = ({ priority, hueWithin }: Parameters): boolean =>
  priority.kind !== "distance only" || hueWithin < 180;

/** A colour against another in words, such as "3° further from the hue, average 0.5 ΔE larger". */
export function compared(parameters: Parameters, x: Candidate, to: Candidate): string {
  const than = (value: number, unit: string, words: readonly [string, string, string]): string => {
    const text = Math.abs(value).toFixed(unit === "°" ? 0 : 1);
    const [more, less, same] = words;
    return Number(text) === 0 ? same : `${text}${unit} ${value > 0 ? more : less}`;
  };
  const { hue, priority } = parameters;
  const worse =
    cost(parameters, x.averageDistance, x.hueAway) -
    cost(parameters, to.averageDistance, to.hueAway);
  return [
    ...(hue === "none" || !countsHue(parameters)
      ? []
      : hueOf(x) === "none"
        ? ["a grey"]
        : [
            than(x.hueAway - to.hueAway, "°", [
              "further from the hue",
              "closer to the hue",
              "as close to the hue",
            ]),
          ]),
    `average ${than(x.averageDistance - to.averageDistance, " ΔE", ["larger", "smaller", "the same"])}`,
    // Only here are the two one number.
    ...(priority.kind === "weighed" && priority.perDegree > 0
      ? [than(worse, "", ["worse in all", "better in all", "as good in all"])]
      : []),
  ].join(", ");
}

/** More than any two colours of a screen are apart: the furthest, a green and a blue, are 119.5. */
const FURTHEST = 120;

/** The average distance and the hue in one number: the less the better. */
export function cost(
  { average, priority }: Parameters,
  averageDistance: number,
  hueAway: number,
): number {
  const distance = average === "least" ? averageDistance : FURTHEST - averageDistance;
  if (priority.kind === "distance only") return distance;
  // One whole step of hue outweighs any average distance.
  return priority.kind === "weighed"
    ? distance + priority.perDegree * hueAway
    : distance + FURTHEST * Math.floor(hueAway / Math.max(1, priority.step));
}

/** Each weight as its share of them all, which add up to 1. */
export function shares(weights: readonly number[]): readonly number[] {
  const total = weights.reduce((sum, weight) => sum + weight, 0);
  return weights.map((weight) => (total > 0 ? weight / total : 1 / weights.length));
}

export function measured({ others, page, ink, parameters }: Problem, colour: Sampled): Candidate {
  const { space, hueWithin, apart } = parameters;
  const counted = shares(parameters.weights);
  const distances = others.map((other) => deltaE(colour.hex, other));
  const averageDistance = distances.reduce((sum, d, i) => sum + d * (counted[i] ?? 0), 0);
  const leastDistance = Math.min(...distances.filter((_, i) => (counted[i] ?? 0) > 0));
  const fromPage = deltaE(colour.hex, page);
  const fromInk = deltaE(colour.hex, ink);
  const hueAway = hueBetween(hueOf(colour), parameters.hue);
  const breaks = new Map<Restriction, number>();
  const [from, to] = space.h;
  if (from < to ? colour.h < from || colour.h > to : colour.h < from && colour.h > to)
    breaks.set(
      "h",
      Math.min(hueBetween(colour.h, from), hueBetween(colour.h, to)) / degrees(1, colour.c),
    );
  for (const axis of ["c", "l"] as const) {
    const outside = Math.max(space[axis][0] - colour[axis], colour[axis] - space[axis][1]);
    if (outside > 0) breaks.set(axis, outside / unit[axis](colour[axis]));
  }
  if (hueAway > hueWithin) breaks.set("hueWithin", (hueAway - hueWithin) / degrees(1, colour.c));
  if (leastDistance < apart) breaks.set("apart", apart - leastDistance);
  if (fromPage < parameters.fromPage) breaks.set("fromPage", parameters.fromPage - fromPage);
  if (fromInk < parameters.fromInk) breaks.set("fromInk", parameters.fromInk - fromInk);
  return {
    ...colour,
    distances,
    averageDistance,
    leastDistance,
    fromPage,
    fromInk,
    hueAway,
    cost: cost(parameters, averageDistance, hueAway),
    breaks,
  };
}

function modelled(problem: Problem, candidates: readonly Candidate[], spacing: number): Model {
  const rows = [
    candidates.map((_, i) => i),
    ...RESTRICTIONS.map((r) => candidates.flatMap(({ breaks }, i) => (breaks.has(r) ? [i] : []))),
  ];
  const starts = [0];
  for (const row of rows) starts.push((starts.at(-1) ?? 0) + row.length);
  const numCols = candidates.length;
  const sums = Float64Array.from(rows, (_, i) => (i === 0 ? 1 : 0));
  return {
    problem,
    candidates,
    spacing,
    program: {
      numCols,
      numRows: rows.length,
      sense: "minimise",
      colCost: Float64Array.from(candidates, (x) => x.cost),
      colLower: new Float64Array(numCols),
      colUpper: new Float64Array(numCols).fill(1),
      rowLower: sums,
      rowUpper: sums,
      matrix: {
        format: "csr",
        numRows: rows.length,
        numCols,
        starts: Int32Array.from(starts),
        indices: Int32Array.from(rows.flat()),
        values: new Float64Array(starts.at(-1) ?? 0).fill(1),
      },
      integrality: new Int32Array(numCols).fill(1),
    },
  };
}

/** The program over samples of every colour a screen shows, about `spacing` CIEDE2000 units apart. */
export const build = (problem: Problem, spacing: number): Model =>
  modelled(
    problem,
    sampleSolid(problem.parameters.space, problem.parameters.hue, spacing).map((colour) =>
      measured(problem, colour),
    ),
    spacing,
  );

/** One parameter that is in the way, as it is and as it would have to be: distances in tenths, the rest whole. */
export type Change =
  | {
      readonly restriction: Exclude<Restriction, Axis>;
      readonly from: number;
      readonly to: number;
    }
  | {
      readonly restriction: Axis;
      readonly from: Space[Axis];
      readonly to: Space[Axis];
    };

/** Changes that together, and no fewer of them, let a colour in. */
export interface WayOut {
  readonly changes: readonly Change[];
  /** The parameters with the changes made, ready to solve again. */
  readonly parameters: Parameters;
  /** A colour they let in. */
  readonly colour: Candidate;
}

export type Answer =
  /** `best` is false if the time ran out first: the colour keeps to every restriction all the same. */
  | { readonly kind: "found"; readonly colour: Candidate; readonly best: boolean }
  /** No colour keeps to every restriction: each way out alone is enough, the smallest change first. */
  | { readonly kind: "none"; readonly waysOut: readonly WayOut[] }
  /** HiGHS ended without saying either. */
  | { readonly kind: "unfinished"; readonly status: Status };

export const misses = ({ breaks }: Candidate): number =>
  [...breaks.values()].reduce((sum, d) => sum + d, 0);

/** What has to change for this colour, which breaks something, to be allowed. */
function wayOut(parameters: Parameters, colour: Candidate): WayOut {
  let next = parameters;
  const changes = [...colour.breaks.keys()].map((restriction): Change => {
    if (restriction === "h" || restriction === "c" || restriction === "l") {
      const from = parameters.space[restriction];
      const value = colour[restriction];
      const below = restriction === "h" ? hueBetween(value, from[0]) : from[0] - value;
      const above = restriction === "h" ? hueBetween(value, from[1]) : value - from[1];
      const down = restriction === "h" ? below <= above : below > 0;
      let to: Space[Axis] = down ? [Math.floor(value), from[1]] : [from[0], Math.ceil(value)];
      // Rounded, the ends of a hue range that leaves out under a degree meet or pass: every hue.
      if (restriction === "h" && Math.max(below, above) < 1) to = [0, 360];
      next = { ...next, space: { ...next.space, [restriction]: to } };
      return { restriction, from, to };
    }
    const value = { ...colour, apart: colour.leastDistance, hueWithin: colour.hueAway }[
      restriction
    ];
    const to = restriction === "hueWithin" ? Math.ceil(value) : tenths(value);
    next = { ...next, [restriction]: to };
    return { restriction, from: parameters[restriction], to };
  });
  return { changes, parameters: next, colour };
}

/** What the nearest colours left out break: the fewest restrictions first, then the least change. */
function waysOut({ problem: { parameters }, candidates }: Model): readonly WayOut[] {
  const fewest = candidates.reduce((least, { breaks }) => Math.min(least, breaks.size), Infinity);
  const nearest = new Map<string, Candidate>();
  for (const colour of candidates) {
    if (colour.breaks.size !== fewest) continue;
    const key = [...colour.breaks.keys()].join();
    const other = nearest.get(key);
    if (other === undefined || misses(colour) < misses(other)) nearest.set(key, colour);
  }
  return [...nearest.values()]
    .toSorted((a, b) => misses(a) - misses(b))
    .map((colour) => wayOut(parameters, colour));
}

/** HiGHS's outcome for the model's program, back as a colour or as what stands in its way. */
export function read(model: Model, outcome: Outcome): Answer {
  if (!outcome.solved)
    return outcome.status === "infeasible" || outcome.status === "unbounded or infeasible"
      ? { kind: "none", waysOut: waysOut(model) }
      : { kind: "unfinished", status: outcome.status };
  const colour = model.candidates[outcome.values.findIndex((x) => x > 0.5)];
  if (colour === undefined) throw new Error("HiGHS chose no colour");
  return { kind: "found", colour, best: outcome.status === "optimal" };
}

/**
 * The most samples a program is refined around: the time grows with it, the answer hardly. Half as
 * many save a tenth of the time, but now and then settle on a hue one step further away.
 */
const MOST = 200;
/** Samples closer together than this are refined by the screen's next colours, and only this many. */
const FINE = { spacing: 0.5, most: 40 } as const;
/** Where nothing fits, the samples refined around for each restriction, then as finely as above. */
const PER_RESTRICTION = { most: 40, fine: 8 } as const;

/** The least cost a colour may have that is no further than `reach` from this one, about. */
function bound(parameters: Parameters, x: Candidate, reach: number): number {
  // Near grey a small move may turn the hue to any other.
  const nearGrey = x.c - reach * unit.c(x.c) < GREY;
  const hueAway = nearGrey ? 0 : Math.max(0, x.hueAway - degrees(reach, x.c));
  // The average moves about half as far as the colour, which nears only some of the others. The more
  // one of them outweighs the rest, the more it moves as the distance to that one does: all the way.
  const even = 1 / parameters.weights.length;
  const uneven = (Math.max(...shares(parameters.weights)) - even) / Math.max(1 - even, 1e-9);
  const moves = (reach * (1 + uneven)) / 2;
  const closer = parameters.average === "least" ? -moves : moves;
  return cost(parameters, x.averageDistance + closer, hueAway);
}

/**
 * The same program with more samples, a third of the spacing apart, wherever a better colour than
 * the answer may have slipped between two of them: around the samples that a move of 0.8 of the
 * spacing might make both allowed and better, as only one colour in a thousand is further from its
 * nearest sample. Once the samples are about as close as the screen's own colours, the next colours
 * of the screen are taken instead; around the answer they always are. The other samples that the
 * answer beats are left out. Without an answer every sample stays, with more around those nearest to
 * being allowed, around the colours of the ways out, and for each restriction around those that it
 * alone keeps out, or nearly: so that every one that is enough by itself is found, and how little.
 */
export function refine({ problem, candidates, spacing }: Model, answer: Answer): Model {
  const found = answer.kind === "found" ? answer.colour : undefined;
  const reach = 0.8 * spacing;
  const promising = candidates
    .filter(({ breaks }) => [...breaks.values()].every((by) => by <= reach))
    .map((x) => ({ x, bound: found === undefined ? 0 : bound(problem.parameters, x, reach) }))
    .filter(({ bound }) => found === undefined || bound < found.cost)
    .toSorted((a, b) => a.bound + misses(a.x) - b.bound - misses(b.x))
    .slice(0, MOST)
    .map(({ x }) => x);
  const kept =
    found === undefined ? candidates : [found, ...promising.filter((colour) => colour !== found)];
  const fine = spacing < FINE.spacing;
  const ways =
    answer.kind === "none"
      ? [
          ...answer.waysOut.map(({ colour }) => colour),
          ...RESTRICTIONS.flatMap((one) =>
            candidates
              .filter(({ breaks }) => [...breaks].every(([r, by]) => r === one || by <= reach))
              .toSorted((a, b) => misses(a) - misses(b))
              .slice(0, fine ? PER_RESTRICTION.fine : PER_RESTRICTION.most),
          ),
        ]
      : [];
  const centres = [...new Set([...promising.slice(0, fine ? FINE.most : MOST), ...ways])];
  const finer = fine
    ? centres.flatMap((colour) => neighbours(colour, 1))
    : sampleAround(centres, spacing);
  const around = found === undefined ? [] : neighbours(found, 4);
  const added = new Map([...finer, ...around].map((colour) => [colour.hex, colour]));
  for (const { hex } of kept) added.delete(hex);
  return modelled(
    problem,
    [...kept, ...[...added.values()].map((colour) => measured(problem, colour))],
    spacing / 3,
  );
}

/**
 * The spacing of the first program, and how often it is refined: 1.5, 0.5, 0.17, then to the last
 * step. Of 54 problems, uneven weights among them, this finds the best of all 16.7 million colours in
 * every one, in about a second. A spacing of 2 to 4 misses 1 or 2 of them by up to 0.7, and one of 1
 * takes five times as long and is no better. Refining around more samples changes nothing.
 */
const SPACING = 1.5;
const REFINED = 3;
/**
 * That of the samples `explore` and `costs` start from. They refine down to single colours too, but go
 * through all samples many times over: from 1.5 they held the page for up to 4 seconds.
 */
export const COARSE = 4;
/** The programs `fill` has solved, unless the time runs out. */
export const PASSES = 1 + REFINED;

/**
 * Fills the missing colour: builds the program, has it solved, and refines and solves it again.
 * `solve` is highs.ts's, or anything that takes a program and gives HiGHS's outcome. The first
 * program is `wide`, over the whole solid.
 */
export async function fill(
  problem: Problem,
  solve: (program: SparseProgram) => Promise<Outcome>,
  wide = build(problem, SPACING),
): Promise<Answer> {
  let model = wide;
  let answer = read(model, await solve(model.program));
  for (let i = 0; i < REFINED; i++) {
    const finer = refine(model, answer);
    const next = read(finer, await solve(finer.program));
    // An answer that could not be improved on in time still stands.
    if (next.kind === "unfinished") break;
    [model, answer] = [finer, next];
  }
  return answer;
}

/**
 * What each restriction costs: for every one that stands in the way of a better colour than `best`,
 * the best without it and how far it would have to give, the dearest first. Each is the program of
 * `fill` again without that restriction's row, on the samples of `wide`, then refined.
 */
export async function costs(
  { problem, candidates, spacing }: Model,
  best: Candidate,
  solve: (program: SparseProgram) => Promise<Outcome>,
): Promise<readonly WayOut[]> {
  const { parameters } = problem;
  const { space } = parameters;
  const lifted: Readonly<Record<Restriction, Partial<Parameters>>> = {
    h: { space: { ...space, h: [0, 360] } },
    c: { space: { ...space, c: [0, LIMIT.c] } },
    l: { space: { ...space, l: [0, LIMIT.l] } },
    hueWithin: { hueWithin: 180 },
    apart: { apart: 0 },
    fromPage: { fromPage: 0 },
    fromInk: { fromInk: 0 },
  };
  const reach = 0.8 * spacing;
  const out: WayOut[] = [];
  for (const one of RESTRICTIONS) {
    // Most restrictions keep out nothing that could be better, which needs no solving.
    const matters = candidates.some(
      (x) =>
        x.breaks.has(one) &&
        [...x.breaks].every(([r, by]) => r === one || by <= reach) &&
        bound(parameters, x, reach) < best.cost,
    );
    if (!matters) continue;
    const without = { ...problem, parameters: { ...parameters, ...lifted[one] } };
    const answer = await fill(
      without,
      solve,
      modelled(
        without,
        candidates.map((x) =>
          x.breaks.has(one)
            ? { ...x, breaks: new Map([...x.breaks].filter(([r]) => r !== one)) }
            : x,
        ),
        spacing,
      ),
    );
    if (answer.kind !== "found") continue;
    const colour = measured(problem, answer.colour);
    // Less than the figures show is no cost, and nor is what finer samples alone would find.
    if (colour.breaks.size > 0 && best.cost - colour.cost >= 0.05)
      out.push(wayOut(parameters, colour));
  }
  return out.toSorted((a, b) => a.colour.cost - b.colour.cost);
}
