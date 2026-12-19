import { deltaE } from "../../palette/colour";
import { hueBetween, hueOf, neighbours, sampleAround, type Sampled } from "./candidates";
import type { Options, Outcome, SparseProgram } from "./highs";
import { cost, measured, misses, type Candidate, type Model } from "./model";

// Other colours for the slot, to compare with the best one. They keep to every restriction too, and
// any two of them, the best one included, are visibly different. There are two kinds:
//
//   near    about the hue of the best colour, by the cost asked for: lighter, darker, more vivid
//   others  each from its own part of the hue circle, where only the average distance counts
//
// The best colour alone could be found by going through the samples. These cannot: each one taken
// rules out those around it, so taking the next best every time can end with fewer colours, or
// worse ones, than there are to have. The program takes them all at once. Each sample is a column x
// that is 1 if it is taken and 0 if not, and the rows are:
//
//   one per kind                 the x of its samples add up to at most the number wanted
//   one per stretch of hues      the x of the others within it add up to at most 1
//   one per group too alike      the x of samples that are all too near one another, at most 1
//
// The objective takes as many colours as there is room for, and of those sets the least cost.

/** The most colours of each kind. Near ones are easy to come by; a fourth other hue is there half the time. */
export const MOST = { near: 3, others: 4 } as const;
const KINDS = ["near", "others"] as const;
export type Kind = (typeof KINDS)[number];

/**
 * Degrees of hue: how far from the best colour "near" reaches, and how far apart the others are. At
 * 40 apart there were 0.2 fewer others on average, and 30 takes no longer.
 */
const NEAR = 30;
const APART = 30;

export interface Alternative extends Candidate {
  /** The `cost` is the problem's own for a near colour, and leaves out the hue for another. */
  readonly kind: Kind;
}

/** Two other hues of which a set holds at most one. */
const sameStretch = (a: Alternative, b: Alternative): boolean =>
  a.kind === "others" && b.kind === "others" && hueBetween(hueOf(a), hueOf(b)) < APART;
const tooAlike = (a: Alternative, b: Alternative, between: number): boolean =>
  // Lightness alone often settles it: no distance is less than its part, at least 1 unit in 1.75.
  Math.abs(a.l - b.l) < 1.75 * between && deltaE(a.hex, b.hex) < between;

const total = (colours: readonly Alternative[]) => colours.reduce((sum, x) => sum + x.cost, 0);

/** A set to beat, and the colours that a better one could be made of, the least cost first. */
interface Choice {
  readonly known: readonly Alternative[];
  readonly colours: readonly Alternative[];
}

function choice(
  from: readonly Alternative[],
  before: readonly Alternative[],
  between: number,
): Choice {
  const sorted = from.toSorted((a, b) => a.cost - b.cost);
  const taken: Alternative[] = [];
  for (const colour of sorted)
    if (
      taken.filter(({ kind }) => kind === colour.kind).length < MOST[colour.kind] &&
      !taken.some((x) => sameStretch(x, colour) || tooAlike(x, colour, between))
    )
      taken.push(colour);
  const better =
    taken.length > before.length ||
    (taken.length === before.length && total(taken) < total(before));
  const known = better ? taken : before;
  if (known.length < MOST.near + MOST.others) return { known, colours: sorted };
  // With every place filled, a better set costs less in all. The other places cost at least as much
  // as the cheapest colours there are, so what is left over is the most that any one may cost more.
  const cheapest = (kind: Kind) => sorted.filter((x) => x.kind === kind).slice(0, MOST[kind]);
  const spare = total(known) - KINDS.reduce((sum, kind) => sum + total(cheapest(kind)), 0);
  const most = {
    near: (cheapest("near").at(-1)?.cost ?? 0) + spare,
    others: (cheapest("others").at(-1)?.cost ?? 0) + spare,
  };
  return { known, colours: sorted.filter((x) => x.cost <= most[x.kind] + 1e-9) };
}

/** The stretches of the hue circle that hold at most one other: those not part of a longer one. */
function stretches(colours: readonly Alternative[]): readonly (readonly number[])[] {
  const round = colours
    .flatMap((x, i) => {
      const hue = hueOf(x);
      return x.kind === "others" && hue !== "none" ? [{ i, hue }] : [];
    })
    .toSorted((a, b) => a.hue - b.hue);
  const twice = [...round, ...round.map(({ i, hue }) => ({ i, hue: hue + 360 }))];
  let reached = 0;
  return round.flatMap(({ hue }, from) => {
    const past = twice.findIndex((x, at) => at > from && x.hue - hue >= APART);
    const to = past === -1 ? from + round.length : past;
    if (to <= reached) return [];
    reached = to;
    return [twice.slice(from, to).map(({ i }) => i)];
  });
}

/**
 * Groups of colours that are all too near one another, so that every two that are share one. A row
 * for each pair would say the same, but would let HiGHS take half of every colour to begin with.
 */
function groups(colours: readonly Alternative[], between: number): readonly (readonly number[])[] {
  const count = colours.length;
  const alike = new Uint8Array(count * count);
  // Two of one stretch have a row already, but may still fill up a group.
  const open = new Uint8Array(count * count);
  for (const [i, a] of colours.entries())
    for (const [j, b] of colours.entries()) {
      if (j <= i) continue;
      const covered = sameStretch(a, b);
      if (!covered && !tooAlike(a, b, between)) continue;
      alike[i * count + j] = alike[j * count + i] = 1;
      if (!covered) open[i * count + j] = 1;
    }
  const out: (readonly number[])[] = [];
  for (let i = 0; i < count; i++)
    for (let j = i + 1; j < count; j++) {
      if (open[i * count + j] !== 1) continue;
      const group = [i, j];
      for (let k = 0; k < count; k++)
        if (group.every((x) => alike[x * count + k] === 1)) group.push(k);
      for (const a of group) for (const b of group) open[a * count + b] = 0;
      out.push(group);
    }
  return out;
}

/** The program that takes the best set of these colours. */
export function setProgram(colours: readonly Alternative[], between: number): SparseProgram {
  const rows = [
    ...KINDS.map((kind) => colours.flatMap((x, i) => (x.kind === kind ? [i] : []))),
    ...stretches(colours),
    ...groups(colours, between),
  ];
  const starts = [0];
  for (const row of rows) starts.push((starts.at(-1) ?? 0) + row.length);
  const numCols = colours.length;
  const costs = colours.map((x) => x.cost);
  const least = Math.min(...costs);
  // One colour more is worth more than any whole set can cost above the least.
  const worth = (MOST.near + MOST.others) * (Math.max(...costs) - least) + 1;
  return {
    numCols,
    numRows: rows.length,
    sense: "minimise",
    colCost: Float64Array.from(costs, (x) => x - least - worth),
    colLower: new Float64Array(numCols),
    colUpper: new Float64Array(numCols).fill(1),
    rowLower: new Float64Array(rows.length),
    rowUpper: Float64Array.from(rows, (_, i) => {
      const kind = KINDS[i];
      return kind === undefined ? 1 : MOST[kind];
    }),
    matrix: {
      format: "csr",
      numRows: rows.length,
      numCols,
      starts: Int32Array.from(starts),
      indices: Int32Array.from(rows.flat()),
      values: new Float64Array(starts.at(-1) ?? 0).fill(1),
    },
    integrality: new Int32Array(numCols).fill(1),
  };
}

/** Seconds for one program, of which nearly all need a tenth. The set known by then is kept. */
const TIME = 1;
/** The samples of each kind that are refined around, besides the colours taken. */
const CENTRES = 80;
/** The most colours in a program. Of more, those nearest to a cheaper one are left out. */
const COLUMNS = 400;

/**
 * Finds the alternatives to `best` among the samples of `wide`, the first program of `fill`, then
 * on finer and finer samples, down to the next colours of the screen. The first refinement is also
 * around other cheap samples and those not quite allowed, as another set may turn out the best and
 * a tight space hold no sample at all; the later ones are around the colours taken alone.
 */
export async function explore(
  { problem, candidates, spacing }: Model,
  best: Candidate,
  solve: (program: SparseProgram, options: Options) => Promise<Outcome>,
): Promise<readonly Alternative[]> {
  const { parameters } = problem;
  const { between } = parameters;
  const average = { ...parameters, priority: { kind: "weighed", perDegree: 0 } } as const;
  /** Those that can be alternatives, the restrictions broken by no more than `reach`. */
  const alternatives = (colours: readonly Candidate[], reach: number): readonly Alternative[] =>
    colours.flatMap((colour): readonly Alternative[] => {
      if ([...colour.breaks.values()].some((by) => by > reach)) return [];
      const away = hueBetween(hueOf(colour), hueOf(best));
      if ((away > NEAR && away < APART) || deltaE(colour.hex, best.hex) < between) return [];
      return away <= NEAR
        ? [{ ...colour, kind: "near" }]
        : [{ ...colour, kind: "others", cost: cost(average, colour.averageDistance, 0) }];
    });
  // As in `refine`: a move of 0.8 of the spacing takes in nearly every colour between two samples.
  const promising = alternatives(candidates, 0.8 * spacing).toSorted(
    (a, b) => a.cost + misses(a) - b.cost - misses(b),
  );
  const centres = KINDS.flatMap((kind) =>
    promising.filter((x) => x.kind === kind).slice(0, CENTRES),
  );
  const finer: readonly ((known: readonly Sampled[]) => readonly Sampled[])[] = [
    (known) => sampleAround([...known, ...centres], spacing),
    (known) => sampleAround(known, spacing / 3),
    (known) => known.flatMap((colour) => neighbours(colour, 1)),
  ];

  /** Solves for the best set of these colours and the known ones. */
  async function taken(
    from: readonly Alternative[],
    before: readonly Alternative[],
  ): Promise<readonly Alternative[]> {
    const { known, colours } = choice(from, before, between);
    if (known.length === 0) return known;
    let columns = colours;
    for (let alike = 2; columns.length > COLUMNS; alike++) {
      const thinned = [...known];
      for (const colour of columns)
        if (!thinned.some((x) => x.kind === colour.kind && tooAlike(x, colour, alike)))
          thinned.push(colour);
      columns = thinned;
    }
    const outcome = await solve(setProgram(columns, between), { time_limit: TIME });
    if (!outcome.solved) return known;
    const { values } = outcome;
    return choice(
      columns.filter((_, i) => (values[i] ?? 0) > 0.5),
      known,
      between,
    ).known;
  }

  let from = alternatives(candidates, 0);
  let known = await taken(from, []);
  for (const sample of finer) {
    const samples = new Map([...from, ...known].map((colour) => [colour.hex, colour]));
    const added = sample(known).filter(({ hex }) => !samples.has(hex));
    from = [
      ...samples.values(),
      ...alternatives(
        added.map((colour) => measured(problem, colour)),
        0,
      ),
    ];
    known = await taken(from, known);
    // The next samples are finer than those that another set could be made of.
    from = known;
  }
  return known.toSorted((a, b) => KINDS.indexOf(a.kind) - KINDS.indexOf(b.kind) || a.cost - b.cost);
}
