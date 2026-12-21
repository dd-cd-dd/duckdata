import { ciede2000, type Hex } from "../../palette/colour";
import { hexOf, near, thinned, within, type Candidates, type Ranges } from "./box";
import { exceeds, search, type Limits } from "./search";

// Small changes to a palette and its background that bring the colours closer to the background. It
// makes the mean of the squared CIEDE2000 distances to it the least there is, with every colour and
// the background inside its own box and every distance over its limit. A few colours of each box give
// a first answer, more of them a better one, and then all of them show whether that is the best.

/** How far each colour may move, and how far apart they must stay. */
export type Settings = Ranges & Limits;

/** A colour as it is. One not tuned stays so, but still counts in the mean and against the limits. */
export interface Member {
  readonly hex: Hex;
  readonly tuned: boolean;
}

export interface Question {
  readonly page: Member;
  readonly colours: readonly Member[];
  readonly settings: Settings;
}

export interface Tuned {
  readonly page: Hex;
  readonly colours: readonly Hex[];
  /** The mean squared distance to the background. */
  readonly mean: number;
}

/** Two that cannot get over their limit, whatever the rest do, and the furthest they get apart. */
export interface Stuck {
  readonly colour: number;
  readonly from: number | "page";
  readonly most: number;
}

/**
 * What one setting, a step looser, would bring. It is looked for in the stages short of all colours,
 * so there may be a little more to gain; `mean` is undefined if no better palette was found.
 */
export interface Looser {
  readonly setting: keyof Settings;
  readonly value: number;
  readonly mean: number | undefined;
}

export type Answer =
  | {
      readonly kind: "found";
      readonly tuned: Tuned;
      /** "best": every choice in the boxes was tried or ruled out. "unproven": there were too many. */
      readonly standing: "searching" | "best" | "unproven";
      readonly looser: readonly Looser[] | undefined;
    }
  | {
      readonly kind: "none";
      /** Every choice was ruled out. If not, the time ran out first. */
      readonly proven: boolean;
      readonly stuck: readonly Stuck[];
      /** Where no two are stuck: the places of the fewest colours found that cannot all fit, found last. */
      readonly crowd: readonly number[];
      readonly looser: readonly Looser[] | undefined;
    };

/** What the worker sends back. */
export type Reply = Answer | "done";

/** The most any setting can be loosened to, and by how much at a time. */
export const LOOSEST: Settings = { h: 10, c: 10, l: 10, fromPage: 0, apart: 0 };
const STEP: Settings = { h: 1, c: 1, l: 1, fromPage: -1, apart: -1 };
export const SETTINGS = ["h", "c", "l", "fromPage", "apart"] as const;

/** The most backgrounds and the most of each colour on the way to all of them. */
const STAGES = [
  { pages: 20, colours: 150 },
  { pages: 60, colours: 800 },
  { pages: 150, colours: 3000 },
] as const;
/** Channel steps around an answer in which a better one is looked for, until there is none. */
const AROUND = 3;
/**
 * Milliseconds to go through all colours, to find the reason where there is no answer, and for each
 * setting loosened. At the starting ranges all colours take about half a second.
 */
const TIME = { all: 6000, reason: 4000, looser: 600 } as const;

/** Boxes are the same from one question to the next but for the colours and ranges that changed. */
const boxes = new Map<string, Candidates>();
function boxOf({ hex, tuned }: Member, { h, c, l }: Ranges): Candidates {
  const ranges = tuned ? { h, c, l } : { h: 0, c: 0, l: 0 };
  const key = [hex, ranges.h, ranges.c, ranges.l].join();
  const made = boxes.get(key) ?? within(hex, ranges);
  if (boxes.size >= 40) boxes.clear();
  boxes.set(key, made);
  return made;
}

/** The least of one problem: the background and then the colours, each as its 0xrrggbb. */
interface Least {
  readonly channels: readonly number[];
  readonly cost: number;
}

/** Looks among these candidates, the background's first, for a choice better than the one known. */
function look(
  from: readonly Candidates[],
  limits: Limits,
  known: Least | undefined,
  deadline: number,
): { readonly least: Least | undefined; readonly finished: boolean } {
  const [pages, ...sets] = from;
  const { choice, finished } = search(
    pages?.labs ?? [],
    sets.map(({ labs }) => labs),
    limits,
    known?.cost ?? Infinity,
    deadline,
  );
  if (choice === undefined) return { least: known, finished };
  const places = [choice.page, ...choice.picks];
  const channels = from.flatMap((x, i) => x.channels[places[i] ?? 0] ?? []);
  return { least: { channels, cost: choice.cost }, finished };
}

/** The stages short of all colours, each starting from the answer before and ending around its own. */
function approach(
  all: readonly Candidates[],
  centres: readonly Hex[],
  limits: Limits,
  known: Least | undefined,
  deadline: number,
  told?: (least: Least) => void,
): Least | undefined {
  let least = known;
  for (const { pages, colours } of STAGES) {
    const before = least;
    let around = all.map((box, i) => thinned(box, centres[i], i === 0 ? pages : colours));
    for (;;) {
      const next = look(around, limits, least, deadline).least;
      if (next === undefined || next === least) break;
      least = next;
      around = all.map((box, i) => near(box, next.channels[i], AROUND));
    }
    if (least !== undefined && least !== before) told?.(least);
  }
  return least;
}

/** Every two that cannot get apart. One such pair is enough to show that there is no answer. */
function stuckIn(
  all: readonly Candidates[],
  centres: readonly Hex[],
  limits: Limits,
  deadline: number,
): readonly Stuck[] {
  const colours = centres.slice(1).map((_, i) => i);
  /** The furthest two get apart if that is not over the limit; undefined if it is, or may be. */
  const most = (a: number, b: number, limit: number): number | undefined => {
    let furthest = 0;
    // Nearly every two get apart, which a few candidates are enough to show.
    for (const size of [150, Infinity]) {
      const [ones, others] = [a, b].map((i) => {
        const box = all[i];
        return box === undefined ? [] : thinned(box, centres[i], size).labs;
      });
      for (const one of ones ?? []) {
        if (performance.now() > deadline) return undefined;
        for (const other of others ?? []) {
          const distance = ciede2000(one, other);
          if (exceeds(distance, limit)) return undefined;
          if (distance > furthest) furthest = distance;
        }
      }
    }
    return furthest;
  };
  return colours.flatMap((colour) => [
    ...[most(0, colour + 1, limits.fromPage)].flatMap((far): readonly Stuck[] =>
      far === undefined ? [] : [{ colour, from: "page", most: far }],
    ),
    ...colours.slice(0, colour).flatMap((from): readonly Stuck[] => {
      const far = most(from + 1, colour + 1, limits.apart);
      return far === undefined ? [] : [{ colour, from, most: far }];
    }),
  ]);
}

/** The fewest colours found that have no answer between them, where all together have none. */
function crowdIn(
  all: readonly Candidates[],
  centres: readonly Hex[],
  limits: Limits,
  deadline: number,
): readonly number[] {
  const colours = centres.slice(1).map((_, i) => i);
  // A colour without which there is still no answer is not to blame.
  let crowd: readonly number[] = colours;
  for (const colour of colours) {
    const without = crowd.filter((x) => x !== colour);
    const places = [0, ...without.map((x) => x + 1)];
    const some = places.flatMap((i) => all[i] ?? []);
    const around = places.flatMap((i) => centres[i] ?? []);
    if (performance.now() > deadline) break;
    if (approach(some, around, limits, undefined, deadline) !== undefined) continue;
    const { least, finished } = look(some, limits, undefined, deadline);
    if (finished && least === undefined) crowd = without;
  }
  return crowd;
}

/**
 * Answers the question: `told` gets the first palette found, every better one, and then what is
 * learned about the last. The background and the colours in an answer are in the question's order.
 */
export function solve({ page, colours, settings }: Question, told: (answer: Answer) => void): void {
  const members = [page, ...colours];
  const centres = members.map(({ hex }) => hex);
  const all = members.map((member) => boxOf(member, settings));
  const deadline = performance.now() + TIME.all;
  const tuned = ({ channels, cost }: Least): Tuned => {
    const [ground, ...rest] = channels.map(hexOf);
    return { page: ground ?? page.hex, colours: rest, mean: cost / colours.length };
  };
  const found = (least: Least): void => {
    told({ kind: "found", tuned: tuned(least), standing: "searching", looser: undefined });
  };
  const first = approach(all, centres, settings, undefined, deadline, found);
  const stuck =
    first === undefined
      ? stuckIn(all, centres, settings, performance.now() + TIME.reason)
      : undefined;
  const { least, finished } =
    stuck !== undefined && stuck.length > 0
      ? { least: undefined, finished: true }
      : look(all, settings, first, performance.now() + TIME.all);

  let answer: Answer;
  if (least !== undefined) {
    const standing = finished ? "best" : "unproven";
    answer = { kind: "found", tuned: tuned(least), standing, looser: undefined };
  } else {
    answer = { kind: "none", proven: finished, stuck: stuck ?? [], crowd: [], looser: undefined };
    if (finished && answer.stuck.length === 0) {
      told(answer);
      const crowd = crowdIn(all, centres, settings, performance.now() + TIME.reason);
      answer = { ...answer, crowd };
    }
  }
  told(answer);

  const looser = SETTINGS.flatMap((setting): readonly Looser[] => {
    const value =
      STEP[setting] > 0
        ? Math.min(LOOSEST[setting], settings[setting] + STEP[setting])
        : Math.max(LOOSEST[setting], settings[setting] + STEP[setting]);
    if (value === settings[setting]) return [];
    const changed = { ...settings, [setting]: value };
    const wider = members.map((member) => boxOf(member, changed));
    const better = approach(wider, centres, changed, least, performance.now() + TIME.looser);
    const mean =
      better === least || better === undefined ? undefined : better.cost / colours.length;
    return [{ setting, value, mean }];
  });
  told({ ...answer, looser });
}
