import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { GROUPS } from "../data";

/** Detailed occupations that May 2019's classification moved from one major group to another. */
interface Move {
  readonly codes: readonly string[];
  readonly what: string;
  readonly from: string;
  readonly to: string;
}

/**
 * Found by matching the titles of 2018 and 2019, and by the 2018 SOC's own notes for the two
 * retitled ones; no other year from 2011 to 2025 moves an occupation between major groups. None of
 * these codes is used from 2019 on.
 */
const MOVES: readonly Move[] = [
  { codes: ["39-9021"], what: "personal care aides", from: "39-0000", to: "31-0000" },
  { codes: ["43-5081"], what: "stock clerks and order fillers", from: "43-0000", to: "53-0000" },
  {
    codes: ["29-9011", "29-9012"],
    what: "occupational health and safety specialists",
    from: "29-0000",
    to: "19-0000",
  },
];

/** The first May classified with the moves above in place. */
export const MOVED_IN = 2019;
/** May 2020: the survey's reference month fell two months into the pandemic. */
export const PANDEMIC = 2020;
/** May 2021: the model-based MB3 estimator and the full 2018 SOC. */
export const NEW_ESTIMATOR = 2021;

export interface Point {
  readonly year: number;
  /** Jobs as BLS published them that May, in that May's classification. */
  readonly published: number;
  /** Jobs in today's groups: before MOVED_IN, the moved occupations counted in their new group. */
  readonly jobs: number;
}

export interface Group {
  readonly code: string;
  /** The latest year's title, without the trailing "Occupations". */
  readonly name: string;
  readonly short: string;
  /** Every May, ascending. */
  readonly points: readonly Point[];
  /** `jobs` in the first May and the last. */
  readonly first: number;
  readonly last: number;
  readonly move: Move | undefined;
}

export interface Groups {
  /** The major groups, fastest growth from the first to the last May first. */
  readonly groups: readonly Group[];
  readonly total: Group;
}

/** Jobs in every major group and in total each May, restated in today's groups. */
export async function loadGroups(): Promise<Groups> {
  const moved = MOVES.flatMap((m) => m.codes.map((code) => `'${code}'`)).join(", ");
  const rows = await query<{ year: Int32; code: Utf8; name: Utf8; jobs: Float64 }>(
    `select year::int as year, occupation_code as code, occupation_name as name,
  employment::double as jobs
from lake.data.bls.oews.national_occupation
where occupation_group in ('total', 'major') or occupation_code in (${moved})
order by year`,
  );
  const group = (code: string): Group => {
    const own = rows.filter((r) => r.code === code);
    const move = MOVES.find((m) => m.from === code || m.to === code);
    const points = own.map(({ year, jobs }) => {
      const shift = rows
        .filter((r) => r.year === year && move?.codes.includes(r.code))
        .reduce((sum, r) => sum + r.jobs, 0);
      return { year, published: jobs, jobs: move?.to === code ? jobs + shift : jobs - shift };
    });
    const [latest, first, last] = [own.at(-1), points.at(0), points.at(-1)];
    if (!latest || !first || !last) throw new Error(`national_occupation has no ${code} row`);
    const name = latest.name.replace(/ Occupations$/, "");
    const short = GROUPS.get(code.slice(0, 2)) ?? name;
    return { code, name, short, points, first: first.jobs, last: last.jobs, move };
  };
  const total = { ...group("00-0000"), name: "All jobs" };
  const codes = new Set(rows.map((r) => r.code).filter((code) => code.endsWith("-0000")));
  codes.delete(total.code);
  return {
    groups: [...codes].map(group).toSorted((a, b) => b.last / b.first - a.last / a.first),
    total,
  };
}
