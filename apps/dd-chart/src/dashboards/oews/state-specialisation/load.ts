import type { Float64, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { GROUPS, loadYear } from "../data";
import { sentenceCase } from "../format";

/** A detailed occupation needs this many jobs in a state to be its signature: small ones are noise. */
export const FLOOR = 1_000;
/** The District of Columbia: a city, kept out of the clustering and shown on its own below. */
const DC = "11";

/** A detailed occupation in one state, at its location quotient there. */
export interface Signature {
  readonly code: string;
  /** BLS's title in sentence case. */
  readonly name: string;
  readonly jobs: number;
  readonly lq: number;
}

/** One state's row in one major group's column. */
export interface Cell {
  /** The group's share of the state's jobs over its share of the nation's: 1 is the US average. */
  readonly lq: number;
  readonly jobs: number;
  /** The group's share of the state's jobs, 0-1. */
  readonly share: number;
  /** The group's most concentrated detailed occupation in the state with at least FLOOR jobs. */
  readonly top: Signature | undefined;
}

export interface Group {
  /** The SOC major group's two digits: "45". */
  readonly code: string;
  readonly name: string;
  readonly short: string;
}

export interface State {
  readonly fips: string;
  readonly name: string;
  /** One per group, in Grid.groups' order. */
  readonly cells: readonly Cell[];
  /** The state's most concentrated detailed occupation of all, if one clears FLOOR. */
  readonly signature: Signature | undefined;
}

/** A run of like states, as cut from the clustering, and the groups they share a lean towards. */
export interface Block {
  /** Index in Grid.states of its first state. */
  readonly from: number;
  /** Groups whose geometric mean LQ across the block is at least LEAN, strongest first, at most 3. */
  readonly leans: readonly { readonly group: Group; readonly lq: number }[];
  /** DC's block: one city, shown apart. */
  readonly city: boolean;
}

export interface Grid {
  /** Most unevenly spread first. */
  readonly groups: readonly Group[];
  /** The 50 states in clustered order, then DC. */
  readonly states: readonly State[];
  /** In row order; DC's comes last. */
  readonly blocks: readonly Block[];
}

/** How many runs of like states the clustering is cut into. */
const BLOCKS = 8;
/** A block leans towards a group when its states average at least this LQ in it. */
const LEAN = 1.15;

/** A cluster under construction: its leaves in display order. */
interface Node {
  readonly leaves: readonly number[];
  readonly size: number;
}

/**
 * Ward clustering of the rows of `x` (squared Euclidean, Lance-Williams), returning the leaves in
 * an order where each merge flips its two halves to put their nearest ends side by side, and each
 * leaf's block when the tree is cut into `k` clusters.
 */
function cluster(
  x: readonly (readonly number[])[],
  k: number,
): { readonly order: readonly number[]; readonly block: readonly number[] } {
  const d2 = (a: number, b: number): number =>
    (x[a] ?? []).reduce((sum, v, j) => sum + (v - (x[b]?.[j] ?? 0)) ** 2, 0);
  const live = new Map<number, Node>(x.map((_, i) => [i, { leaves: [i], size: 1 }]));
  const dist = new Map<string, number>();
  const key = (a: number, b: number) =>
    a < b ? `${String(a)}:${String(b)}` : `${String(b)}:${String(a)}`;
  for (let a = 0; a < x.length; a++)
    for (let b = a + 1; b < x.length; b++) dist.set(key(a, b), d2(a, b));
  /** The clusters standing when `k` remain, read off before the next merge. */
  let blocks: (readonly number[])[] = [];
  let next = x.length;
  while (live.size > 1) {
    if (live.size === k) blocks = [...live.values()].map((n) => n.leaves);
    let best: readonly [number, number, number] = [-1, -1, Infinity];
    for (const a of live.keys())
      for (const b of live.keys())
        if (a < b) {
          const d = dist.get(key(a, b)) ?? Infinity;
          if (d < best[2]) best = [a, b, d];
        }
    const [a, b, dab] = best;
    const na = live.get(a);
    const nb = live.get(b);
    if (na === undefined || nb === undefined) break;
    // Orient the halves so the leaves that meet in the middle are the closest pair of ends.
    const ends = (n: Node) => [n.leaves, n.leaves.toReversed()];
    const [left, right] = ends(na)
      .flatMap((l) => ends(nb).map((r) => [l, r] as const))
      .reduce((m, p) =>
        d2(p[0].at(-1) ?? 0, p[1][0] ?? 0) < d2(m[0].at(-1) ?? 0, m[1][0] ?? 0) ? p : m,
      );
    const merged: Node = { leaves: [...left, ...right], size: na.size + nb.size };
    live.delete(a);
    live.delete(b);
    for (const [c, nc] of live) {
      const n = merged.size + nc.size;
      const dac = dist.get(key(a, c)) ?? 0;
      const dbc = dist.get(key(b, c)) ?? 0;
      dist.set(
        key(next, c),
        ((na.size + nc.size) * dac + (nb.size + nc.size) * dbc - nc.size * dab) / n,
      );
    }
    live.set(next++, merged);
  }
  const order = [...live.values()][0]?.leaves ?? [];
  return { order, block: x.map((_, i) => blocks.findIndex((leaves) => leaves.includes(i))) };
}

/**
 * The latest May's location quotients for the 22 major groups in the 50 states and DC, and each state's
 * most concentrated detailed occupation per group: about 0.4 MB of the year's 2 MB state file.
 */
export async function loadGrid(): Promise<Grid> {
  const where = `year = ${String(await loadYear())} and state_fips < '60'`;
  const [majors, details] = await Promise.all([
    // Nulls (BLS published no number) are dropped here; a group missing from a state then fails
    // below, since a hole in the grid is not a zero.
    query<{ fips: Utf8; state: Utf8; code: Utf8; name: Utf8; jobs: Float64; lq: Float64 }>(
      `select state_fips as fips, state_name as state, occupation_code as code,
  occupation_name as name, employment::double as jobs, location_quotient as lq
from lake.data.bls.oews.state
where ${where} and occupation_group in ('total', 'major')
  and employment is not null and location_quotient is not null`,
    ),
    // Residual "All Other" occupations (codes ending in 9) are left out: they are what each
    // state's survey could not place, not a kind of work.
    query<{ fips: Utf8; code: Utf8; name: Utf8; jobs: Float64; lq: Float64 }>(
      `select state_fips as fips, occupation_code as code, occupation_name as name,
  employment::double as jobs, location_quotient as lq
from lake.data.bls.oews.state
where ${where} and occupation_group = 'detailed' and employment >= ${String(FLOOR)}
  and location_quotient is not null and right(occupation_code, 1) <> '9'
qualify row_number() over (partition by state_fips, left(occupation_code, 2)
  order by location_quotient desc) = 1`,
    ),
  ]);

  const top = new Map(
    details.map((r): [string, Signature] => [
      `${r.fips}/${r.code.slice(0, 2)}`,
      { code: r.code, name: sentenceCase(r.name), jobs: r.jobs, lq: r.lq },
    ]),
  );
  const totals = new Map(majors.filter((r) => r.code === "00-0000").map((r) => [r.fips, r]));
  const codes = [
    ...new Set(majors.filter((r) => r.code !== "00-0000").map((r) => r.code.slice(0, 2))),
  ].toSorted();
  const named = new Map(majors.map((r) => [r.code.slice(0, 2), r.name]));
  const lookup = new Map(majors.map((r) => [`${r.fips}/${r.code.slice(0, 2)}`, r]));

  const rows = [...totals.values()].map((t) => {
    const cells = codes.map((code): Cell => {
      const r = lookup.get(`${t.fips}/${code}`);
      if (r === undefined) throw new Error(`No location quotient for ${t.state} in ${code}-0000`);
      return { lq: r.lq, jobs: r.jobs, share: r.jobs / t.jobs, top: top.get(`${t.fips}/${code}`) };
    });
    const signature = cells
      .map((c) => c.top)
      .reduce<Signature | undefined>(
        (a, s) => (s !== undefined && (a === undefined || s.lq > a.lq) ? s : a),
        undefined,
      );
    return { fips: t.fips, name: t.state, cells, signature };
  });
  const states = rows.filter((r) => r.fips !== DC);
  const dc = rows.find((r) => r.fips === DC);
  if (states.length !== 50 || dc === undefined)
    throw new Error(`Expected 50 states and DC, read ${String(rows.length)} areas`);

  // Columns, most uneven first: standard deviation of ln LQ across the 50 states, DC's extremes left out.
  const logs = states.map((s) => s.cells.map((c) => Math.log(c.lq)));
  const spread = codes.map((_, j) => {
    const v = logs.map((row) => row[j] ?? 0);
    const mean = v.reduce((a, b) => a + b, 0) / v.length;
    return Math.sqrt(v.reduce((a, b) => a + (b - mean) ** 2, 0) / v.length);
  });
  const columns = codes.map((_, j) => j).toSorted((a, b) => (spread[b] ?? 0) - (spread[a] ?? 0));
  const groups = columns.map((j): Group => {
    const code = codes[j] ?? "";
    const name = (named.get(code) ?? code).replace(/ Occupations$/, "");
    return { code, name, short: GROUPS.get(code) ?? name };
  });

  // Rows: like states together, the end with more farm work (the most uneven group) on top.
  const { order, block } = cluster(logs, BLOCKS);
  const first = columns[0] ?? 0;
  const lean = (part: readonly number[]) =>
    part.reduce((sum, i) => sum + (logs[i]?.[first] ?? 0), 0);
  const half = Math.floor(order.length / 2);
  const flip = lean(order.slice(0, half)) < lean(order.slice(-half));
  const ordered = flip ? order.toReversed() : order;
  const arranged = [...ordered.map((i) => ({ i, block: block[i] ?? 0 })), { i: -1, block: BLOCKS }];
  const arrangedStates = arranged.flatMap(({ i }): State[] => {
    const r = i < 0 ? dc : states[i];
    if (r === undefined) return [];
    return [{ ...r, cells: columns.map((j) => r.cells[j]).filter((c) => c !== undefined) }];
  });
  const blocks = arranged.flatMap(({ block: b }, row): Block[] => {
    if (row > 0 && arranged[row - 1]?.block === b) return [];
    const members = arrangedStates.filter((_, k) => arranged[k]?.block === b);
    const leans = groups
      .map((group, col) => ({
        group,
        lq: Math.exp(
          members.reduce((sum, m) => sum + Math.log(m.cells[col]?.lq ?? 1), 0) / members.length,
        ),
      }))
      .filter((l) => l.lq >= LEAN)
      .toSorted((a, b) => b.lq - a.lq)
      .slice(0, 3);
    return [{ from: row, leans, city: b === BLOCKS }];
  });
  return { groups, states: arrangedStates, blocks };
}
