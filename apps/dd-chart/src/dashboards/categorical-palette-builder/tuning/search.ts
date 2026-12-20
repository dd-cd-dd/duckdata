import { ciede2000, type Lab } from "../../palette/colour";

// The best choice of one background and one colour from each set. With the background settled the
// objective falls apart: each colour then has a cost of its own, its squared distance to it, and only
// the distance between colours ties them together. So every background is taken in turn, those that
// could do best first, and its colours are chosen by branch and bound:
//
//   relax    each colour takes its cheapest candidate, whatever the others take
//   branch   where two of them are too close, one is tried at every candidate it might have
//   bound    a branch that cannot end below the best choice known is left
//
// Nothing is left out but what is shown to be no better, so a search that ends has the best of all.

/** Distances must be over their limits by this, so that rounding in the last digits decides nothing. */
const EPSILON = 1e-9;
export const exceeds = (distance: number, limit: number): boolean => distance > limit + EPSILON;

export interface Limits {
  /** Every colour is further than this from the background, in CIEDE2000. */
  readonly fromPage: number;
  /** And every two colours are further than this from each other. */
  readonly apart: number;
}

/** Places in the lists searched: of the background, and of each colour in its own set. */
export interface Choice {
  readonly page: number;
  readonly picks: readonly number[];
  /** The squared distances to the background added up. */
  readonly cost: number;
}

export interface Searched {
  /** The best choice that costs less than `below`, if there is any. */
  readonly choice: Choice | undefined;
  /** Every choice was tried or ruled out. If not, the time ran out. */
  readonly finished: boolean;
}

/** The most pairs to remember, one byte each. */
const ROOM = 2 ** 27;

/** A colour's candidates on one background, the cheapest first: each its place in the set. */
interface Priced {
  readonly from: readonly number[];
  readonly costs: readonly number[];
}

export function search(
  pages: readonly Lab[],
  sets: readonly (readonly Lab[])[],
  { fromPage, apart }: Limits,
  below: number,
  deadline: number,
): Searched {
  const count = sets.length;
  let best: Choice | undefined;
  let least = below;
  let late = false;
  const isLate = (): boolean => (late ||= performance.now() > deadline);
  let checks = 0;
  /** What is known of the pairs of two sets, 1 for too close: the same on every background. */
  const known = new Map<number, Uint8Array>();
  let room = ROOM;
  /** Two colours by their sets and their places in them. */
  const tooClose = (
    i: number,
    a: number | undefined,
    j: number,
    b: number | undefined,
  ): boolean => {
    if (a === undefined || b === undefined) return true;
    if (i < j) return tooClose(j, b, i, a);
    if ((++checks & 1023) === 0) isLate();
    const [set, other] = [sets[i] ?? [], sets[j] ?? []];
    let pairs = known.get(i * count + j);
    if (pairs === undefined) {
      const size = set.length * other.length;
      pairs = new Uint8Array(size > room ? 0 : size);
      room -= pairs.length;
      known.set(i * count + j, pairs);
    }
    const at = a * other.length + b;
    const seen = pairs[at];
    if (seen === 1 || seen === 2) return seen === 1;
    const [one, two] = [set[a], other[b]];
    const close = one === undefined || two === undefined || !exceeds(ciede2000(one, two), apart);
    // Past the end of an array without room this does nothing.
    pairs[at] = close ? 1 : 2;
    return close;
  };

  // What each background would cost if the colours did not mind each other. No colour costs less than
  // the limit itself, so many backgrounds are out before the largest sets are gone through.
  const bySize = sets.toSorted((a, b) => a.length - b.length);
  const open: { readonly page: Lab; readonly at: number; readonly floor: number }[] = [];
  for (const [at, page] of pages.entries()) {
    let floor = count * fromPage ** 2;
    for (const set of bySize) {
      if (floor >= least) break;
      if (isLate()) return { choice: undefined, finished: false };
      let nearest = Infinity;
      for (const colour of set) {
        const distance = ciede2000(colour, page);
        if (distance < nearest && exceeds(distance, fromPage)) nearest = distance;
      }
      floor += nearest ** 2 - fromPage ** 2;
    }
    if (floor < least) open.push({ page, at, floor });
  }
  open.sort((a, b) => a.floor - b.floor);

  for (const { page, at, floor } of open) {
    if (floor >= least) break;
    if (isLate()) return { choice: best, finished: false };
    const priced = sets.map((set): Priced => {
      const all = set.flatMap((lab, from) => {
        const distance = ciede2000(lab, page);
        return exceeds(distance, fromPage) ? [{ from, cost: distance ** 2 }] : [];
      });
      const cheapest = all.reduce((min, { cost }) => Math.min(min, cost), Infinity);
      const worth = all
        .filter(({ cost }) => cost < cheapest + least - floor)
        .toSorted((a, b) => a.cost - b.cost);
      return { from: worth.map((x) => x.from), costs: worth.map(({ cost }) => cost) };
    });
    /** Whether two colours are too close at these places. */
    const clash = (i: number, x: number, j: number, y: number): boolean =>
      tooClose(i, priced[i]?.from[x], j, priced[j]?.from[y]);
    /** Infinity past the last candidate, so that a colour without one is never worth a branch. */
    const costAt = (i: number, place: number) => priced[i]?.costs[place] ?? Infinity;

    // The least that two colours cost together, for those whose cheapest are too close. Pairs that
    // share no colour can be added up, which is a far better floor than the cheapest alone.
    const pairs = sets
      .flatMap((_, i) => sets.slice(0, i).map((_, j) => ({ i, j })))
      .filter(({ i, j }) => clash(i, 0, j, 0))
      .map(({ i, j }) => {
        const start = costAt(i, 0) + costAt(j, 0);
        let together = start + least - floor;
        for (let x = 0; costAt(i, x) + costAt(j, 0) < together; x++)
          for (let y = 0; costAt(i, x) + costAt(j, y) < together && !late; y++)
            if (!clash(i, x, j, y)) together = costAt(i, x) + costAt(j, y);
        return { i, j, together: isLate() ? start : together, extra: together - start };
      })
      .toSorted((a, b) => b.extra - a.extra);
    const disjoint: typeof pairs = [];
    for (const pair of pairs)
      if (!disjoint.some(({ i, j }) => [i, j].some((x) => x === pair.i || x === pair.j)))
        disjoint.push(pair);
    const bound = (places: readonly number[]): number =>
      disjoint.reduce(
        (sum, { i, j, together }) =>
          sum + Math.max(0, together - costAt(i, places[i] ?? 0) - costAt(j, places[j] ?? 0)),
        places.reduce((sum, place, i) => sum + costAt(i, place), 0),
      );

    /** `places` are the cheapest candidates that keep clear of every colour settled. */
    const branch = (places: readonly number[], settled: readonly boolean[]): void => {
      if (bound(places) >= least || late) return;
      const clashes = places.map(() => 0);
      for (let i = 0; i < count; i++)
        for (let j = 0; j < i; j++)
          if (!(settled[i] && settled[j]) && clash(i, places[i] ?? 0, j, places[j] ?? 0)) {
            clashes[i] = (clashes[i] ?? 0) + 1;
            clashes[j] = (clashes[j] ?? 0) + 1;
          }
      const most = Math.max(...clashes);
      if (most === 0) {
        least = places.reduce((sum, place, i) => sum + costAt(i, place), 0);
        best = {
          page: at,
          picks: places.map((place, i) => priced[i]?.from[place] ?? 0),
          cost: least,
        };
        return;
      }
      const one = clashes.reduce(
        (chosen, n, i) =>
          n === most &&
          (chosen < 0 || (priced[i]?.from.length ?? 0) < (priced[chosen]?.from.length ?? 0))
            ? i
            : chosen,
        -1,
      );
      for (
        let place = places[one] ?? 0;
        bound(places.with(one, place)) < least && !isLate();
        place++
      ) {
        if (settled.some((is, j) => is && clash(one, place, j, places[j] ?? 0))) continue;
        const next = places.with(one, place);
        for (let j = 0; j < count; j++) {
          if (j === one || settled[j]) continue;
          let to = next[j] ?? 0;
          const clear = () =>
            !clash(one, place, j, to) &&
            !settled.some((is, k) => is && clash(j, to, k, next[k] ?? 0));
          while (costAt(j, to) < Infinity && !clear()) to += 1;
          next[j] = to;
          if (bound(next) >= least) break;
        }
        branch(next, settled.with(one, true));
      }
    };
    branch(
      sets.map(() => 0),
      sets.map(() => false),
    );
    if (isLate()) return { choice: best, finished: false };
  }
  return { choice: best, finished: true };
}
