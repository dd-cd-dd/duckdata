/** The middle value, or the mean of the middle two; 0 for none. */
export function median(values: readonly number[]): number {
  const sorted = values.toSorted((a, b) => a - b);
  const mid = (sorted.length - 1) / 2;
  return ((sorted[Math.floor(mid)] ?? 0) + (sorted[Math.ceil(mid)] ?? 0)) / 2;
}

/** A least-squares line y = intercept + slope·x, and the correlation of x and y. */
export interface Fit {
  readonly slope: number;
  readonly intercept: number;
  readonly r: number;
}

export function fit(points: readonly (readonly [number, number])[]): Fit {
  const n = points.length;
  const mx = points.reduce((s, [x]) => s + x, 0) / n;
  const my = points.reduce((s, [, y]) => s + y, 0) / n;
  let [sxy, sxx, syy] = [0, 0, 0];
  for (const [x, y] of points) {
    sxy += (x - mx) * (y - my);
    sxx += (x - mx) ** 2;
    syy += (y - my) ** 2;
  }
  const slope = sxy / sxx;
  return { slope, intercept: my - slope * mx, r: sxy / Math.sqrt(sxx * syy) };
}

/**
 * Ward's hierarchical clustering of `n` items by the Lance–Williams update on squared distances.
 * `group` numbers each item's cluster when `groups` remain; `order` is every item in the final
 * tree's order, each merge turning its two halves so the items that meet are the most alike.
 */
export function ward(
  n: number,
  distance: (a: number, b: number) => number,
  groups: number,
): { readonly order: readonly number[]; readonly group: readonly number[] } {
  const base = new Float64Array(n * n);
  for (let i = 0; i < n; i++)
    for (let j = i + 1; j < n; j++) base[i * n + j] = base[j * n + i] = distance(i, j);
  const d = base.slice();
  const apart = (a: number, b: number) => base[a * n + b] ?? 0;
  const members: number[][] = Array.from({ length: n }, (_, i) => [i]);
  const alive = Array.from({ length: n }, () => true);
  const group: number[] = Array.from({ length: n }, () => 0);
  for (let left = n; left > 1; left--) {
    if (left === groups)
      members
        .filter((_, i) => alive[i])
        .forEach((list, g) => {
          for (const i of list) group[i] = g;
        });
    let [bi, bj, best] = [0, 0, Number.POSITIVE_INFINITY];
    for (let i = 0; i < n; i++)
      for (let j = i + 1; alive[i] && j < n; j++)
        if (alive[j] && (d[i * n + j] ?? 0) < best) [bi, bj, best] = [i, j, d[i * n + j] ?? 0];
    const [a, b] = [members[bi] ?? [], members[bj] ?? []];
    for (let k = 0; k < n; k++) {
      if (!alive[k] || k === bi || k === bj) continue;
      const nk = members[k]?.length ?? 0;
      d[bi * n + k] = d[k * n + bi] =
        ((a.length + nk) * (d[bi * n + k] ?? 0) +
          (b.length + nk) * (d[bj * n + k] ?? 0) -
          nk * best) /
        (a.length + b.length + nk);
    }
    const turns = [
      [a, b],
      [a, b.toReversed()],
      [a.toReversed(), b],
      [a.toReversed(), b.toReversed()],
    ] as const;
    const seam = ([x, y]: (typeof turns)[number]) => apart(x.at(-1) ?? 0, y[0] ?? 0);
    const [x, y] = turns.reduce((kept, turn) => (seam(turn) < seam(kept) ? turn : kept));
    members[bi] = [...x, ...y];
    alive[bj] = false;
  }
  return { order: members.find((_, i) => alive[i]) ?? [], group };
}

/** Map.groupBy, which the ES2023 target lacks: members in input order, keys in first-seen order. */
export function groupBy<T, K>(items: readonly T[], key: (item: T) => K): Map<K, T[]> {
  const groups = new Map<K, T[]>();
  for (const item of items) {
    const members = groups.get(key(item));
    if (members === undefined) groups.set(key(item), [item]);
    else members.push(item);
  }
  return groups;
}

/**
 * Vertical offsets for a beeswarm: each dot, in order of x, takes the offset nearest the centre
 * line at which it is at least `d` from every dot already placed. `xs` must be ascending; a `d`
 * under the dots' diameter lets them overlap, which keeps dense strips short.
 */
export function swarm(xs: readonly number[], d: number): number[] {
  const placed: { x: number; y: number }[] = [];
  return xs.map((x) => {
    const near = placed.filter((p) => x - p.x < d);
    const free = (y: number) => near.every((p) => (x - p.x) ** 2 + (y - p.y) ** 2 >= d * d - 1e-6);
    const candidates = [
      0,
      ...near.flatMap((p) => {
        const dy = Math.sqrt(Math.max(0, d * d - (x - p.x) ** 2));
        return [p.y + dy, p.y - dy];
      }),
    ].toSorted((a, b) => Math.abs(a) - Math.abs(b));
    const y = candidates.find(free) ?? 0;
    placed.push({ x, y });
    // Only dots within one diameter to the left can touch a later one.
    while (placed.length > 0 && x - (placed[0]?.x ?? x) >= d) placed.shift();
    return y;
  });
}
