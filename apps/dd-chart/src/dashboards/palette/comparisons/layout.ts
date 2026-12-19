/** A bubble's centre in the plot's own units, WIDE across and HIGH up. */
export interface Spot {
  readonly x: number;
  readonly y: number;
}

/** Where the bubbles of one chart are and how tall the bars of the one under it. */
export interface Layout {
  readonly spots: readonly Spot[];
  /** Shares of the plot's height. */
  readonly heights: readonly number[];
}

export const WIDE = 4;
export const HIGH = 3;
export const RADIUS = 0.36;
/** The least space between the edges of two bubbles, and between a bubble and the plot's edge. */
export const GAP = 0.14;

const within = (low: number, high: number): number => low + Math.random() * (high - low);

/** Random spots no two of which are nearer than GAP, and random heights from 40% to 60%. */
export function draw(count: number): Layout {
  const edge = RADIUS + GAP;
  let spots: Spot[] = [];
  // One at a time wherever there is room; a start that leaves too little for the rest is dropped.
  for (let tries = 1; spots.length < count; tries++) {
    if (tries % 200 === 0) spots = [];
    const spot = { x: within(edge, WIDE - edge), y: within(edge, HIGH - edge) };
    if (spots.every((s) => Math.hypot(s.x - spot.x, s.y - spot.y) >= 2 * RADIUS + GAP))
      spots.push(spot);
  }
  return { spots, heights: Array.from({ length: count }, () => within(0.4, 0.6)) };
}
