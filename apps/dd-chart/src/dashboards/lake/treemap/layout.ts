import type { HierarchyRectangularNode } from "d3-hierarchy";
import { TEXT } from "../../../font";
import { isDataset, relative, within, type LakeNode } from "../hierarchy";
import { textWidth } from "../text";
import { clickTarget } from "./model";

export type Node = HierarchyRectangularNode<LakeNode>;

/** A name tag in a group's top-left corner, in chart pixels. */
interface Chip {
  readonly id: string;
  readonly name: string;
  /** Names what a click opens, not a dataset inside it. */
  readonly target: boolean;
  readonly x: number;
  readonly y: number;
  readonly width: number;
}

export const CHIP_HEIGHT = 18;
/** A name on a tile sits this far in from its left edge, its baseline this far up from its foot. */
export const LABEL = { x: 6, up: 8 } as const;

/**
 * The highlight for a node: its rectangle inset by `inset`, grown to at least 6 × 6 px about its
 * centre, then slid inside the `width` × `height` chart, so a sliver still gets a visible mark.
 */
export function marker(n: Node, inset: number, width: number, height: number) {
  const fit = (lo: number, hi: number, limit: number): [number, number] => {
    const size = Math.min(limit, Math.max(6, hi - lo - 2 * inset));
    return [Math.min(Math.max(0, (lo + hi - size) / 2), limit - size), size];
  };
  const [x, w] = fit(n.x0, n.x1, width);
  const [y, h] = fit(n.y0, n.y1, height);
  return { x, y, width: w, height: h };
}

/** The name chips that fit: one per click target, and one per dataset inside a target. */
export function chipsOf(nodes: readonly Node[], view: LakeNode): Chip[] {
  const chips: Chip[] = [];
  for (const n of nodes) {
    const opens = clickTarget(n, view);
    const target = opens === n;
    if (!opens || n.data.level === "table" || !(target || isDataset(n.data))) continue;
    const name = relative(n.data.id, target ? view.id : opens.data.id);
    const width = textWidth(name, target ? 600 : 500, TEXT.markLabel) + 12;
    const x = n.x0 + 3;
    // A target's first dataset shares its corner, so goes below its chip.
    const y = n.y0 + (chips.some((c) => c.x === x && c.y === n.y0 + 3) ? 24 : 3);
    if (n.x1 - x >= width + 3 && n.y1 - y >= (target ? 21 : 36))
      chips.push({ id: n.data.id, name, target, x, y, width });
  }
  return chips;
}

/** True when the whole of a table's name fits on its tile, below any chips. */
export function nameFits({ data, x0, x1, y0, y1 }: Node, chips: readonly Chip[], view: LakeNode) {
  const top = Math.max(
    y0,
    ...chips
      .filter((c) => c.x < x1 && c.x + c.width > x0 && c.y < y1 && c.y + CHIP_HEIGHT > y0)
      .map((c) => c.y + CHIP_HEIGHT),
  );
  return (
    within(data.id, view.id) &&
    y1 - top >= TEXT.markLabel + LABEL.up &&
    textWidth(data.name, 400, TEXT.markLabel) <= x1 - x0 - 2 * LABEL.x
  );
}
