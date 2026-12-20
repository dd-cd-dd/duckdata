import { textWidth } from "../text";

/** A bubble in plot pixels (origin at the top-left of the plot area, inside the chart padding). */
export interface Placed {
  key: string;
  x: number;
  y: number;
  r: number;
}

/** A label to place: for one bubble, or for a tight group drawn as the circle enclosing it. */
export type Candidate = Placed & {
  name: string;
  detail: string;
  /** The keys of the bubbles the label speaks for (its own key alone for a single bubble). */
  members: readonly string[];
  /**
   * How badly the reader needs the label: the selected table's first of all, then the must-haves
   * (the largest, best and worst compressed, or a group holding one), then the rest. Selected and
   * must-have labels are placed before the rest, tried further out, and at last allowed to touch
   * faded bubbles.
   */
  need: "selected" | "must" | "may";
};

export interface Segment {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

/** A label's two lines, placed in a box LINE_HEIGHT × 2 tall. */
export interface PlacedLabel {
  key: string;
  /** Where the lines start (anchor "start", a box right of or over its bubble) or end ("end", a box left of it). */
  x: number;
  /** The top of the box. */
  y: number;
  anchor: "start" | "end";
  name: string;
  detail: string;
  /** From the bubble's edge to the box, when the label had to stand off from its bubble. */
  leader: Segment | undefined;
}

/** A rectangle labels must stay clear of, in plot pixels. */
export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const LINE_HEIGHT = 14;
/** Label text size in px. */
export const FONT_SIZE = 11;
/** Gap between a bubble's edge and a label set right beside it. */
const GAP = 4;
/** Clearance between labels, leaders and boxes. */
const PAD = 2;
/**
 * Clearance between two boxes side by side: more than PAD, as a line's glyphs can overhang its
 * measured width (the tail of a bold "y"), and two names closer than this read as one. Stacked
 * boxes need only PAD: the line height already holds some leading.
 */
const APART = 4;
/**
 * How much nearer its own bubble a label must be than any other bubble, and the least room it must
 * leave every other bubble, so that nobody reads it as naming its neighbour.
 */
const CLEAR = 8;
/** The least room a label at the end of a long leader must leave every other bubble. */
const FAR_CLEAR = 12;
/**
 * The least room a label must leave a faded bubble (one outside the scope). Faded bubbles are still
 * hovered and clicked, so no text may sit on one, but they are grey and nobody reads a label as
 * naming one, so they keep a smaller berth than the bubbles in scope.
 */
const FADED_CLEAR = 4;
/**
 * How far a leader may carry a label from its bubble's edge, nearest first. Short: a leader that
 * runs across the plot past other bubbles is harder to follow than a missing label.
 */
const STANDOFFS: readonly number[] = [24, 36, 52, 72];
/** The further standoffs a must-have label tries when none of STANDOFFS has room. */
const MUST_STANDOFFS: readonly number[] = [...STANDOFFS, 96, 128];
/** The directions a far label is tried in: every 15°, the most nearly level first. */
const DIRECTIONS: readonly [number, number][] = Array.from(
  { length: 24 },
  (_, i) => (i * Math.PI) / 12,
)
  .toSorted((a, b) => Math.abs(Math.sin(a)) - Math.abs(Math.sin(b)))
  .map((a) => [Math.cos(a), Math.sin(a)]);

/**
 * How far across a bubble level with a label may sit and still be read as the one it names, when
 * the label's own bubble is not level with it.
 */
const REACH = 48;

/** Rendered width of a label line at the given weight. */
export const labelWidth = (text: string, weight: 400 | 600): number =>
  textWidth(text, weight, FONT_SIZE);

/** Whether a bubble is level with a box: its vertical extent overlaps the box's rows. */
const level = (b: Box, o: Placed): boolean => o.y + o.r > b.y && o.y - o.r < b.y + b.height;

/** The horizontal gap from a bubble's edge to a box; 0 when they overlap across. */
const across = (b: Box, o: Placed): number =>
  Math.max(0, b.x - o.x - o.r, o.x - o.r - (b.x + b.width));

/** The point of a box nearest to (x, y), and its distance. */
function nearest(b: Box, x: number, y: number): { x: number; y: number; d: number } {
  const nx = Math.max(b.x, Math.min(x, b.x + b.width));
  const ny = Math.max(b.y, Math.min(y, b.y + b.height));
  return { x: nx, y: ny, d: Math.hypot(x - nx, y - ny) };
}

function boxesMeet(a: Box, b: Box): boolean {
  return !(
    a.x + a.width + APART <= b.x ||
    b.x + b.width + APART <= a.x ||
    a.y + a.height + PAD <= b.y ||
    b.y + b.height + PAD <= a.y
  );
}

/** Whether a segment enters a box grown by PAD (Liang–Barsky clipping). */
function segmentMeetsBox(s: Segment, b: Box): boolean {
  const dx = s.x2 - s.x1;
  const dy = s.y2 - s.y1;
  let lo = 0;
  let hi = 1;
  const edges: [number, number][] = [
    [-dx, s.x1 - (b.x - PAD)],
    [dx, b.x + b.width + PAD - s.x1],
    [-dy, s.y1 - (b.y - PAD)],
    [dy, b.y + b.height + PAD - s.y1],
  ];
  for (const [p, q] of edges) {
    if (p === 0) {
      if (q < 0) return false;
    } else if (p < 0) lo = Math.max(lo, q / p);
    else hi = Math.min(hi, q / p);
    if (lo > hi) return false;
  }
  return true;
}

function segmentsCross(a: Segment, b: Segment): boolean {
  const side = (s: Segment, x: number, y: number) =>
    Math.sign((s.x2 - s.x1) * (y - s.y1) - (s.y2 - s.y1) * (x - s.x1));
  return (
    side(a, b.x1, b.y1) * side(a, b.x2, b.y2) < 0 && side(b, a.x1, a.y1) * side(b, a.x2, a.y2) < 0
  );
}

function pointToSegment(s: Segment, x: number, y: number): number {
  const dx = s.x2 - s.x1;
  const dy = s.y2 - s.y1;
  const len = dx * dx + dy * dy;
  const t = len === 0 ? 0 : Math.max(0, Math.min(1, ((x - s.x1) * dx + (y - s.y1) * dy) / len));
  return Math.hypot(x - (s.x1 + t * dx), y - (s.y1 + t * dy));
}

/**
 * Greedy direct labelling in priority order, which only ever places a label where it plainly
 * belongs to its own bubble.
 *
 * Near: right beside the bubble (right, left, above, below, the four diagonals, then right or left
 * wholly above or below its centre), then a little further off with a short leader. A near box must
 * lie nearer its own bubble's edge than any other visible bubble's edge by CLEAR pixels (and at
 * least CLEAR from every other bubble).
 * Far: when nothing near is free (in a crowded cluster), out to STANDOFFS along a straight leader
 * in any of the DIRECTIONS, into empty space; the leader names the bubble, so the box need only
 * keep FAR_CLEAR from every other bubble, and the leader must not pass over one.
 *
 * Near or far, no other bubble may be level with a box and as near across as its own bubble
 * (within REACH when its own is not level with the name line): a reader pairs a name with the
 * bubble level with it, so a diagonal box in a neighbour's row is refused.
 *
 * Faded bubbles are obstacles only: every box keeps FADED_CLEAR from each, and no leader passes
 * over one (bar one under the leader's start, which overlaps its own bubble), so a label never
 * hides a bubble that can still be hovered.
 *
 * The selected table goes first: near, then far out to MUST_STANDOFFS, then as a last resort. Then
 * the must-haves (and the groups that hold one), so no lesser label takes the room they need: each
 * near; then far out to MUST_STANDOFFS, a grouped one as its group; then as a last resort. Greedy,
 * one must-have can take the only room another has, so when the priority order leaves one out,
 * every other order of the (at most three) must-haves is tried, and the first that labels the most
 * is kept. The last resort is far again, with a box that may touch a faded bubble (never cover
 * one), a leader that may graze one, and the bubbles overlapping its own counted as its own: a
 * leader cannot leave a bubble buried in a stack without crossing them, and the tooltip and the
 * ring say which one it is.
 *
 * A group's label is measured from, and its leader drawn to, whichever member is nearest the box.
 *
 * Every box stays inside the plot and clears every placed label, leader, blocked box and rule (a
 * reference line, which leaders may cross), and no leader crosses another. Boxes left of their bubble are right-aligned, so the text ends at the
 * bubble or its leader. Order, after the must-haves: every single candidate near; then far, those
 * that are not in a group; then each group (only if none of its members was labelled alone), near
 * and then far; then far, the singles left over from groups that found no room. A candidate with
 * no position goes unlabelled: the tooltip and the table view still carry it, and a missing label
 * is better than a misread one.
 */
export function placeLabels(
  visible: readonly Placed[],
  faded: readonly Placed[],
  candidates: readonly Candidate[],
  groups: readonly Candidate[],
  blocked: readonly Box[],
  rules: readonly Box[],
  width: number,
  height: number,
): PlacedLabel[] {
  const h = 2 * LINE_HEIGHT;
  const grouped = new Set(groups.flatMap((g) => g.members));
  const selected = candidates.filter((c) => c.need === "selected");
  const must = candidates.filter((c) => c.need === "must");
  // One greedy run: the selected table, the must-haves in the given order, then (with `rest`)
  // every other candidate.
  const run = (
    order: readonly Candidate[],
    rest: boolean,
  ): { placed: PlacedLabel[]; covered: Set<string> } => {
    const boxes: Box[] = [...blocked];
    const leaders: Segment[] = [];
    const placed: PlacedLabel[] = [];
    const covered = new Set<string>();
    const place = (c: Candidate, pass: "near" | "far" | "last") => {
      if (c.members.some((k) => covered.has(k))) return;
      const far = pass !== "near";
      const last = pass === "last";
      const fadedClear = last ? 0 : FADED_CLEAR;
      const w = Math.max(labelWidth(c.name, 600), labelWidth(c.detail, 400));
      const mine = visible.filter((o) => c.members.includes(o.key));
      // Bubbles overlapping one of its own: as a last resort they count as its own.
      const own = last
        ? visible.filter((o) => mine.some((m) => Math.hypot(o.x - m.x, o.y - m.y) < o.r + m.r))
        : mine;
      const others = visible.filter((o) => !own.includes(o));
      const beside = (g: number): [number, number][] => {
        const d = 0.71 * c.r + g;
        return [
          [c.x + c.r + g, c.y - h / 2],
          [c.x - w / 2, c.y - c.r - g - h],
          [c.x - w / 2, c.y + c.r + g],
          [c.x + d, c.y - d - h],
          [c.x + d, c.y + d],
          [c.x - d - w, c.y - d - h],
          [c.x - d - w, c.y + d],
          [c.x + c.r + g, c.y - h],
          [c.x + c.r + g, c.y],
        ];
      };
      // A box whose side facing the bubble sits g beyond its edge, in each of the DIRECTIONS.
      const away = (g: number): [number, number][] =>
        DIRECTIONS.map(([cos, sin]) => [
          c.x + (c.r + g) * cos - (w * (1 - cos)) / 2,
          c.y + (c.r + g) * sin - (h * (1 - sin)) / 2,
        ]);
      const tried: [number, number][] = far
        ? (c.need === "may" ? STANDOFFS : MUST_STANDOFFS).flatMap(away)
        : [
            ...beside(GAP),
            [c.x - c.r - GAP - w, c.y - h / 2],
            [c.x - c.r - GAP - w, c.y - h],
            [c.x - c.r - GAP - w, c.y],
            ...beside(GAP + 10),
            ...beside(GAP + 20),
          ];
      // A position across a rule is also tried moved just clear of it, below and above, so a bubble
      // sitting on the reference line can still have its label level with it.
      const positions = tried.flatMap(([x, y]): [number, number][] => {
        const rule = rules.find((b) => y < b.y + b.height && b.y < y + h);
        return rule
          ? [
              [x, rule.y + rule.height],
              [x, rule.y - h],
            ]
          : [[x, y]];
      });
      const take = positions.flatMap(([x, y]): { box: Box; leader: Segment | undefined }[] => {
        const box = { x, y, width: w, height: h };
        if (x < 0 || y < 0 || x + w > width || y + h > height) return [];
        if (boxes.some((b) => boxesMeet(box, b))) return [];
        // A rule needs no PAD: the box's line spacing already keeps the glyphs off it.
        if (
          rules.some((b) => y < b.y + b.height && b.y < y + h && x < b.x + b.width && b.x < x + w)
        )
          return [];
        if (leaders.some((s) => segmentMeetsBox(s, box))) return [];
        const room = (o: Placed) => nearest(box, o.x, o.y).d - o.r;
        // The member the label speaks from: the bubble itself, or a group's member nearest the box.
        const from = mine.reduce((a, o) => (room(o) < room(a) ? o : a), mine[0] ?? c);
        const edge = room(from);
        if (
          far
            ? others.some((o) => room(o) < FAR_CLEAR)
            : others.some((o) => room(o) < Math.max(CLEAR, edge + CLEAR))
        )
          return [];
        if (faded.some((o) => room(o) < fadedClear)) return [];
        // A position moved clear of a rule must not land on its own bubble.
        if (own.some((o) => room(o) < GAP - 0.5)) return [];
        // Read across, a label names the nearest bubble level with it, leader or not: no other bubble
        // may be level with the box and as near across as its own, which counts only when it is level
        // with the name line (else no other may be level within REACH).
        const name = { ...box, height: LINE_HEIGHT };
        const reach = Math.min(
          REACH,
          ...own.filter((o) => level(name, o)).map((o) => across(box, o)),
        );
        if (others.some((o) => level(box, o) && across(box, o) <= reach)) return [];
        if (edge <= GAP + 3) return [{ box, leader: undefined }];
        const to = nearest(box, from.x, from.y);
        const leader = {
          x1: from.x + ((to.x - from.x) * from.r) / to.d,
          y1: from.y + ((to.y - from.y) * from.r) / to.d,
          x2: to.x,
          y2: to.y,
        };
        if (boxes.some((b) => segmentMeetsBox(leader, b))) return [];
        if (leaders.some((s) => segmentsCross(s, leader))) return [];
        // A bubble under the leader's start (overlapping its own bubble) cannot be helped: faded
        // always, in scope as a last resort.
        const underStart = (o: Placed) => Math.hypot(o.x - leader.x1, o.y - leader.y1) <= o.r + PAD;
        if (
          others.some(
            (o) =>
              !(last && underStart(o)) &&
              pointToSegment(leader, o.x, o.y) < o.r + (far ? FAR_CLEAR / 2 : PAD + 1),
          )
        )
          return [];
        if (
          faded.some(
            (o) => !underStart(o) && pointToSegment(leader, o.x, o.y) < o.r + (last ? 0 : PAD),
          )
        )
          return [];
        return [{ box, leader }];
      })[0];
      if (!take) return;
      boxes.push(take.box);
      if (take.leader) leaders.push(take.leader);
      for (const k of c.members) covered.add(k);
      const left = take.box.x + w <= c.x;
      placed.push({
        key: c.key,
        x: left ? take.box.x + w : take.box.x,
        y: take.box.y,
        anchor: left ? "end" : "start",
        name: c.name,
        detail: c.detail,
        leader: take.leader,
      });
    };
    for (const c of selected) {
      place(c, "near");
      place(c, "far");
      place(c, "last");
    }
    for (const c of order) place(c, "near");
    for (const c of order) if (!grouped.has(c.key)) place(c, "far");
    for (const c of groups)
      if (c.need === "must") {
        place(c, "near");
        place(c, "far");
      }
    for (const c of order) {
      place(c, "far");
      place(c, "last");
    }
    if (!rest) return { placed, covered };
    for (const c of candidates) place(c, "near");
    for (const c of candidates) if (!grouped.has(c.key)) place(c, "far");
    for (const c of groups) {
      place(c, "near");
      place(c, "far");
    }
    for (const c of candidates) place(c, "far");
    return { placed, covered };
  };
  // Every order of the must-haves, the priority order first.
  const orders = (left: readonly Candidate[]): Candidate[][] =>
    left.length <= 1
      ? [[...left]]
      : left.flatMap((c, i) => orders(left.toSpliced(i, 1)).map((o) => [c, ...o]));
  let best = { order: must, labelled: -1 };
  for (const order of orders(must)) {
    const { covered } = run(order, false);
    const labelled = must.filter((c) => covered.has(c.key)).length;
    if (labelled > best.labelled) best = { order, labelled };
    if (labelled === must.length) break;
  }
  return run(best.order, true).placed;
}

/**
 * Tight groups of bubbles that share a group (a dataset): bubbles link when their edges are less
 * than 2 × CLEAR apart, and each linked group of three or more is returned as its bubbles' keys. A
 * label can rarely sit beside one of them without also sitting beside its siblings, so such a group
 * may be labelled as one instead.
 */
export function clusters(items: readonly (Placed & { group: string })[]): string[][] {
  const root = new Map(items.map((i) => [i.key, i.key]));
  const find = (k: string): string => {
    const up = root.get(k) ?? k;
    return up === k ? k : find(up);
  };
  for (const [i, a] of items.entries())
    for (const b of items.slice(i + 1))
      if (a.group === b.group && Math.hypot(a.x - b.x, a.y - b.y) - a.r - b.r < 2 * CLEAR)
        root.set(find(a.key), find(b.key));
  const groups = new Map<string, string[]>();
  for (const i of items) groups.set(find(i.key), [...(groups.get(find(i.key)) ?? []), i.key]);
  return [...groups.values()].filter((g) => g.length >= 3);
}

/** The smallest circle about a group's bounding box centre that holds all of its bubbles. */
export function enclosing(members: readonly Placed[]): { x: number; y: number; r: number } {
  const x =
    (Math.min(...members.map((m) => m.x - m.r)) + Math.max(...members.map((m) => m.x + m.r))) / 2;
  const y =
    (Math.min(...members.map((m) => m.y - m.r)) + Math.max(...members.map((m) => m.y + m.r))) / 2;
  return { x, y, r: Math.max(...members.map((m) => Math.hypot(m.x - x, m.y - y) + m.r)) };
}

/**
 * Where a one-line label for a horizontal reference line at `y` goes: just above or below the line,
 * at its right end (in the headroom kept right of the largest bubble), its left end or a quarter of
 * the way in from either, taking the first spot in that order that leaves every visible bubble
 * CLEAR pixels away and every faded one FADED_CLEAR, or else the roomiest one.
 */
export function placeReference(
  visible: readonly Placed[],
  faded: readonly Placed[],
  text: string,
  y: number,
  width: number,
): Box {
  const w = labelWidth(text, 400);
  let best = {
    box: { x: 6, y: y - LINE_HEIGHT - 3, width: w, height: LINE_HEIGHT },
    room: -Infinity,
  };
  for (const x of [width - w - 6, 6, (width * 3) / 4 - w, width / 4])
    for (const top of [y - LINE_HEIGHT - 3, y + 3]) {
      const box = { x, y: top, width: w, height: LINE_HEIGHT };
      // Room to spare beyond the clearance each bubble is owed: in scope CLEAR, faded FADED_CLEAR.
      const room = Math.min(
        ...visible.map((o) => nearest(box, o.x, o.y).d - o.r - CLEAR),
        ...faded.map((o) => nearest(box, o.x, o.y).d - o.r - FADED_CLEAR),
      );
      if (room >= 0) return box;
      if (room > best.room) best = { box, room };
    }
  return best.box;
}
