import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { GROUPS, loadYear } from "../data";
import { sentenceCase } from "../format";

/** A detailed occupation needs this many jobs in a state to be named: small ones are noise. */
export const FLOOR = 1_000;
/** The District of Columbia: a city, kept out of the clustering and shown on its own below. */
const DC = "11";
/** How many runs of like states the clustering is cut into. */
const BLOCKS = 8;
/** A block leans towards a group when its states' geometric mean LQ is at least this. */
const LEAN = 1.15;

/** An occupation in one state. */
export interface Occupation {
  readonly name: string;
  readonly jobs: number;
  /** Location quotient: its share of the state's jobs over its share of the nation's. */
  readonly lq: number;
}

/** A major group in one state. */
export interface Cell {
  readonly lq: number;
  readonly jobs: number;
  /** The group's share of the state's jobs, 0-1. */
  readonly share: number;
  /** The group's most concentrated detailed occupation in the state with at least FLOOR jobs. */
  readonly top: Occupation | undefined;
}

export interface State {
  readonly name: string;
  /** One per group, in Grid.groups' order; undefined where BLS published no number. */
  readonly cells: readonly (Cell | undefined)[];
  /** The state's most concentrated detailed occupation of all with at least FLOOR jobs. */
  readonly signature: Occupation | undefined;
}

export interface Grid {
  /** The major groups' short names, most unevenly spread over the states first. */
  readonly groups: readonly string[];
  /** The 50 states in clustered order, then DC. */
  readonly states: readonly State[];
  /** Runs of like states, by their first and past-the-last index in `states`; DC is the last. */
  readonly blocks: readonly {
    readonly from: number;
    readonly to: number;
    readonly heading: string;
  }[];
}

/**
 * Ward clustering of the rows of `x`: their indices in an order where each merge flips its two
 * halves to put their nearest ends side by side, and the `k` clusters the tree is cut into.
 */
function cluster(
  x: readonly (readonly number[])[],
  k: number,
): { readonly order: readonly number[]; readonly cut: readonly (readonly number[])[] } {
  const distance = (a: readonly number[] = [], b: readonly number[] = []): number =>
    a.reduce((sum, v, j) => sum + (v - (b[j] ?? 0)) ** 2, 0);
  let nodes = x.map((mean, i) => ({ rows: [i], mean }));
  let cut = nodes;
  while (nodes.length > 1) {
    const { a, b } = nodes
      .flatMap((a, i) =>
        nodes.slice(i + 1).map((b) => {
          const weight = (a.rows.length * b.rows.length) / (a.rows.length + b.rows.length);
          return { a, b, cost: weight * distance(a.mean, b.mean) };
        }),
      )
      .reduce((best, pair) => (pair.cost < best.cost ? pair : best));
    const { rows } = [a.rows, a.rows.toReversed()]
      .flatMap((l) =>
        [b.rows, b.rows.toReversed()].map((r) => ({
          rows: [...l, ...r],
          gap: distance(x[l.at(-1) ?? 0], x[r[0] ?? 0]),
        })),
      )
      .reduce((best, join) => (join.gap < best.gap ? join : best));
    const mean = a.mean.map(
      (v, j) => (v * a.rows.length + (b.mean[j] ?? 0) * b.rows.length) / rows.length,
    );
    nodes = [...nodes.filter((n) => n !== a && n !== b), { rows, mean }];
    if (nodes.length === k) cut = nodes;
  }
  return { order: nodes[0]?.rows ?? [], cut: cut.map((n) => n.rows) };
}

/**
 * The latest May's location quotients for the 22 major groups in the 50 states and DC, and each
 * state's most concentrated detailed occupation per group.
 */
export async function loadGrid(): Promise<Grid> {
  const year = await loadYear();
  // Residual "All Other" occupations (codes ending in 9) are left out: they are what each state's
  // survey could not place, not a kind of work.
  const published = await fetched<{
    fips: Utf8;
    state: Utf8;
    level: Utf8;
    major: Utf8;
    name: Utf8;
    jobs: Float64;
    lq: Float64;
  }>(
    `select state_fips as fips, state_name as state, occupation_group as level,
  left(occupation_code, 2) as major, occupation_name as name, employment::double as jobs,
  location_quotient as lq
from lake.data.bls.oews.state
where year = ${String(year)} and state_fips < '60' and location_quotient is not null
  and (occupation_group in ('total', 'major') or occupation_group = 'detailed'
    and employment >= ${String(FLOOR)} and right(occupation_code, 1) <> '9')
qualify row_number() over (partition by fips, level, major order by lq desc, jobs desc) = 1
order by lq desc, fips, jobs desc`,
    { by: "year", values: [year] },
  );
  const rows = published.map((r) => ({ ...r, name: sentenceCase(r.name) }));
  const lookup = new Map(rows.map((r) => [`${r.fips} ${r.level} ${r.major}`, r]));
  const areas = rows
    .filter((r) => r.level === "total")
    .toSorted((a, b) => Number(a.fips === DC) - Number(b.fips === DC));

  // Columns, most uneven first: the variance of ln LQ across the 50 states, DC's extremes left out.
  const columns = Array.from(GROUPS, ([major, short]) => {
    const cells = areas.map((area): Cell | undefined => {
      const r = lookup.get(`${area.fips} major ${major}`);
      const top = lookup.get(`${area.fips} detailed ${major}`);
      return r && { lq: r.lq, jobs: r.jobs, share: r.jobs / area.jobs, top };
    });
    const known = cells.slice(0, -1).flatMap((c) => (c ? [Math.log(c.lq)] : []));
    const mean = known.reduce((a, b) => a + b, 0) / known.length;
    // An unpublished number counts as the states' average, so that it sways no cluster.
    const logs = cells.map((c) => (c ? Math.log(c.lq) : mean));
    return { short, cells, logs, spread: known.reduce((a, b) => a + (b - mean) ** 2, 0) };
  }).toSorted((a, b) => b.spread - a.spread);

  // Rows: like states together, the end with more farm work (the most uneven group) on top.
  const { order, cut } = cluster(
    areas.slice(0, -1).map((_, i) => columns.map((c) => c.logs[i] ?? 0)),
    BLOCKS,
  );
  const lean = (members: readonly number[], logs: readonly number[] = []): number =>
    members.reduce((sum, i) => sum + (logs[i] ?? 0), 0) / members.length;
  const half = order.length / 2;
  const flip =
    lean(order.slice(0, half), columns[0]?.logs) < lean(order.slice(half), columns[0]?.logs);
  const arranged = [...(flip ? order.toReversed() : order), order.length];
  const blocks = cut.map((members) => {
    const from = Math.min(...members.map((i) => arranged.indexOf(i)));
    const leans = columns
      .map((c) => ({ short: c.short, lq: Math.exp(lean(members, c.logs)) }))
      .filter((l) => l.lq >= LEAN)
      .toSorted((a, b) => b.lq - a.lq)
      .slice(0, 3)
      .map((l) => l.short);
    const heading = leans.length === 0 ? "No shared lean" : `More: ${leans.join(" · ")}`;
    return { from, to: from + members.length, heading };
  });
  return {
    groups: columns.map((c) => c.short),
    states: arranged.flatMap((i) => {
      const area = areas[i];
      if (area === undefined) return [];
      const signature = rows.find((r) => r.fips === area.fips && r.level === "detailed");
      return [{ name: area.state, cells: columns.map((c) => c.cells[i]), signature }];
    }),
    blocks: [
      ...blocks.toSorted((a, b) => a.from - b.from),
      { from: order.length, to: arranged.length, heading: "" },
    ],
  };
}
