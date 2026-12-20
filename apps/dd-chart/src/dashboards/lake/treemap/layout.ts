import type { HierarchyRectangularNode } from "d3-hierarchy";
import { formatShare } from "../format";
import { relative, within } from "../hierarchy";
import { ellipsize, textWidth } from "../text";
import { clickTarget, valueOf, type MetricSpec, type TableTile, type Tile } from "./model";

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
  /** "30.5 GB · 67%" on a click target with room for it, else "". */
  tail: string;
}

export interface Leaf {
  node: Node;
  tile: TableTile;
  /** The child of the view a click on this table opens or selects (the table itself in its
   * dataset's view); undefined outside the view. */
  target: Node | undefined;
  /** Name and value text, each "" when it does not fit. */
  name: string;
  value: string;
  /** Label geometry in tile pixels: font sizes grow with the tile, so the biggest tables read first. */
  label: { nameSize: number; valueSize: number; x: number; nameY: number; valueY: number };
}

/**
 * Label sizes and baselines for a font size: an 11 px name sits 4 px in and 5 px up, its 10 px
 * value 13 px above it, and everything scales from there.
 */
function labelAt(size: number, h: number): Leaf["label"] {
  const valueSize = Math.max(10, Math.round(size * 0.8));
  const nameY = h - Math.round(size * 0.45);
  return { nameSize: size, valueSize, x: Math.round(size * 0.36), nameY, valueY: nameY - size - 2 };
}

export interface Arrangement {
  /** Tables with area, in and out of view (those out of view are slid off and clipped). */
  leaves: Leaf[];
  /** Group and schema boxes, parted by gaps, below the view: deeper ones first, click targets last on top. */
  outlines: { node: Node; target: boolean }[];
  /** The view's children with area, largest first: what a click opens or selects. */
  targets: Node[];
  chips: Chip[];
  /** In-view tables with area that are under 1 px wide or tall, so cannot be seen. */
  hidden: number;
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
export function arrange(nodes: readonly Node[], view: Tile, spec: MetricSpec): Arrangement {
  const viewNode = nodes.find((n) => n.data === view);
  const viewValue = viewNode ? valueOf(viewNode) : 0;
  const live = nodes.filter((n) => valueOf(n) > 0);
  const inView = (n: Node) => within(n.data.id, view.id);

  const targets = live.filter((n) => n.parent?.data === view);
  const chips: Chip[] = [];
  const shownTargetChip = new Set<string>();
  for (const t of targets) {
    if (t.data.kind === "table") continue;
    const [w, h] = [t.x1 - t.x0, t.y1 - t.y0];
    const value = valueOf(t);
    const tail = `${spec.format(value)} · ${formatShare(value, viewValue)}`;
    const nameWidth = textWidth(t.data.name, 600, 12);
    const full = 6 + nameWidth + 6 + textWidth(tail, 400, 11) + 6;
    if (h < 24) continue;
    if (w >= full + 6 || w >= nameWidth + 16) {
      const withTail = w >= full + 6;
      chips.push({
        id: t.data.id,
        kind: "target",
        x: t.x0 + 3,
        y: t.y0 + 3,
        width: withTail ? full : nameWidth + 12,
        height: 18,
        name: t.data.name,
        tail: withTail ? tail : "",
      });
      shownTargetChip.add(t.data.id);
    }
  }
  for (const s of live) {
    if (s.data.kind !== "schema" || !inView(s) || s.parent?.data === view || s.data === view)
      continue;
    const target = clickTarget(s, view);
    if (!target) continue;
    const name = relative(s.data.id, target.data.id);
    const width = 6 + textWidth(name, 500, 11) + 6;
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
        height: 16,
        name,
        tail: "",
      });
  }

  const leaves: Leaf[] = [];
  let hidden = 0;
  for (const n of live) {
    if (n.data.kind !== "table") continue;
    const target = clickTarget(n, view);
    const [w, h] = [n.x1 - n.x0, n.y1 - n.y0];
    const leaf: Leaf = {
      node: n,
      tile: n.data,
      target,
      name: "",
      value: "",
      label: labelAt(11, h),
    };
    leaves.push(leaf);
    if (!inView(n)) continue;
    if (w < 1 || h < 1) hidden++;
    const reserve = Math.max(
      0,
      ...chips
        .filter((c) => c.x < n.x1 && c.x + c.width > n.x0 && c.y < n.y1 && c.y + c.height > n.y0)
        .map((c) => c.y + c.height - n.y0),
    );
    // Name height: the font size plus the gap below the baseline.
    const fits = (size: number) =>
      h - reserve >= size * 1.45 && textWidth(n.data.name, 400, size) <= w - 2 * labelAt(size, h).x;
    // From 11 px for a small tile up to 20 px for a quarter of the chart, then down until the whole
    // name fits; a name that does not fit at 11 px is cut with an ellipsis.
    let size = Math.min(20, Math.max(11, Math.round(Math.sqrt(w * h) / 18)));
    while (size > 11 && !fits(size)) size--;
    leaf.label = labelAt(size, h);
    if (w < 30 || h - reserve < size * 1.45) continue;
    leaf.name = ellipsize(n.data.name, w - 2 * leaf.label.x, 400, size);
    const value = spec.format(valueOf(n));
    const { valueSize, x, nameY } = leaf.label;
    if (
      leaf.name &&
      nameY - size - 2 - valueSize * 1.2 >= reserve &&
      textWidth(value, 400, valueSize) <= w - 2 * x
    )
      leaf.value = value;
  }

  const ancestorsOfView = new Set(viewNode?.ancestors().map((a) => a.data.id) ?? [""]);
  const outlines = live
    .filter((n) => n.data.kind !== "table" && !ancestorsOfView.has(n.data.id))
    .map((n) => ({ node: n, target: n.parent?.data === view }))
    .sort((a, b) => Number(a.target) - Number(b.target));

  return { leaves, outlines, targets, chips, hidden };
}
