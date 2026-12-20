import type { HierarchyRectangularNode } from "d3-hierarchy";
import { TEXT } from "../../../font";
import { relative, within } from "../hierarchy";
import { textWidth } from "../text";
import { clickTarget, valueOf, type TableTile, type Tile } from "./model";

type Node = HierarchyRectangularNode<Tile>;

/** A name tag in a group's top-left corner, in chart pixels. */
export interface Chip {
  id: string;
  kind: "target" | "schema";
  x: number;
  y: number;
  width: number;
  height: number;
  name: string;
}

export interface Leaf {
  node: Node;
  tile: TableTile;
  /** The child of the view a click on this table opens or selects (the table itself in its
   * dataset's view); undefined outside the view. */
  target: Node | undefined;
  /** The table's name, or "" when the whole of it does not fit. */
  name: string;
}

/** A name on a tile sits this far in from its left edge, its baseline this far up from its foot. */
export const LABEL = { x: 6, up: 8 } as const;

export interface Arrangement {
  /** Tables with area, in and out of view (those out of view are slid off and clipped). */
  leaves: Leaf[];
  /** Group and schema boxes, parted by gaps, below the view: deeper ones first, click targets last on top. */
  outlines: { node: Node; target: boolean }[];
  /** The view's children with area, largest first: what a click opens or selects. */
  targets: Node[];
  chips: Chip[];
}

/** A box in chart pixels. */
export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

/**
 * The highlight for a node: its rectangle inset by `inset`, grown to at least 6 × 6 px about its
 * centre, then slid inside the `width` × `height` chart, so a sliver still gets a visible mark.
 */
export function marker(n: Node, inset: number, width: number, height: number): Box {
  const fit = (lo: number, hi: number, limit: number): [number, number] => {
    const size = Math.min(limit, Math.max(6, hi - lo - 2 * inset));
    const start = (lo + hi) / 2 - size / 2;
    return [Math.min(Math.max(0, start), Math.max(0, limit - size)), size];
  };
  const [x, w] = fit(n.x0, n.x1, width);
  const [y, h] = fit(n.y0, n.y1, height);
  return { x, y, width: w, height: h };
}

/**
 * Where everything on the map goes for one layout: which tables open which group, which outlines
 * are click targets, which name chips fit, and which table labels fit below the chips.
 */
export function arrange(nodes: readonly Node[], view: Tile): Arrangement {
  const viewNode = nodes.find((n) => n.data === view);
  const live = nodes.filter((n) => valueOf(n) > 0);
  const inView = (n: Node) => within(n.data.id, view.id);

  const targets = live.filter((n) => n.parent?.data === view);
  const chips: Chip[] = [];
  const shownTargetChip = new Set<string>();
  for (const t of targets) {
    if (t.data.kind === "table") continue;
    const [w, h] = [t.x1 - t.x0, t.y1 - t.y0];
    const width = textWidth(t.data.name, 600, TEXT.markLabel) + 12;
    if (h < 24 || w < width + 4) continue;
    chips.push({
      id: t.data.id,
      kind: "target",
      x: t.x0 + 3,
      y: t.y0 + 3,
      width,
      height: 18,
      name: t.data.name,
    });
    shownTargetChip.add(t.data.id);
  }
  for (const s of live) {
    if (s.data.kind !== "schema" || !inView(s) || s.parent?.data === view || s.data === view)
      continue;
    const target = clickTarget(s, view);
    if (!target) continue;
    const name = relative(s.data.id, target.data.id);
    const width = textWidth(name, 500, TEXT.markLabel) + 12;
    const corner =
      Math.abs(s.x0 - target.x0) < 0.5 &&
      Math.abs(s.y0 - target.y0) < 0.5 &&
      shownTargetChip.has(target.data.id);
    const y = corner ? 24 : 3;
    if (s.x1 - s.x0 >= width + 6 && s.y1 - s.y0 >= y + 36)
      chips.push({
        id: s.data.id,
        kind: "schema",
        x: s.x0 + 3,
        y: s.y0 + y,
        width,
        height: 18,
        name,
      });
  }

  const leaves: Leaf[] = [];
  for (const n of live) {
    if (n.data.kind !== "table") continue;
    const target = clickTarget(n, view);
    const [w, h] = [n.x1 - n.x0, n.y1 - n.y0];
    const leaf: Leaf = {
      node: n,
      tile: n.data,
      target,
      name: "",
    };
    leaves.push(leaf);
    if (!inView(n)) continue;
    const reserve = Math.max(
      0,
      ...chips
        .filter((c) => c.x < n.x1 && c.x + c.width > n.x0 && c.y < n.y1 && c.y + c.height > n.y0)
        .map((c) => c.y + c.height - n.y0),
    );
    if (
      h - reserve >= TEXT.markLabel + LABEL.up &&
      textWidth(n.data.name, 400, TEXT.markLabel) <= w - 2 * LABEL.x
    )
      leaf.name = n.data.name;
  }

  const ancestorsOfView = new Set(viewNode?.ancestors().map((a) => a.data.id) ?? [""]);
  const outlines = live
    .filter((n) => n.data.kind !== "table" && !ancestorsOfView.has(n.data.id))
    .map((n) => ({ node: n, target: n.parent?.data === view }))
    .sort((a, b) => Number(a.target) - Number(b.target));

  return { leaves, outlines, targets, chips };
}
