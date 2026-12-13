import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { GROUPS } from "../data";

/**
 * The detailed occupations May 2019's hybrid SOC moved from one major group to another, with the
 * group each left and joined. Found by matching 2018 and 2019 detailed rows (the same title under a
 * new major group) and by the 2018 SOC's own notes for the two retitled ones; no other detailed
 * occupation changes major group in any pair of years from 2011 to 2025.
 */
export const MOVES = [
  { codes: ["39-9021"], what: "personal care aides", from: "39-0000", to: "31-0000" },
  { codes: ["43-5081"], what: "stock clerks and order fillers", from: "43-0000", to: "53-0000" },
  {
    codes: ["29-9011", "29-9012"],
    what: "occupational health and safety specialists",
    from: "29-0000",
    to: "19-0000",
  },
] as const;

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
  /** `jobs` over the group's jobs in the first year (1 = the first year's level). */
  readonly index: number;
}

export interface Group {
  readonly code: string;
  /** The latest year's title, without the trailing "Occupations". */
  readonly name: string;
  readonly short: string;
  /** Every year, ascending; BLS publishes every major group every May. */
  readonly points: readonly Point[];
  readonly first: Point;
  readonly last: Point;
  /** The move that took jobs out of (negative) or into (positive) the group, sized in MOVED_IN - 1. */
  readonly moved: { readonly what: string; readonly jobs: number } | undefined;
}

export interface Groups {
  /** The 22 major groups, fastest growth from the first to the last year first. */
  readonly groups: readonly Group[];
  /** All occupations: the sum of the major groups, unaffected by the moves. */
  readonly total: Group;
  readonly years: readonly number[];
}

/** Jobs at a year, which every group has. */
export const at = (g: Group, year: number): Point | undefined =>
  g.points.find((p) => p.year === year);

/**
 * Wage-and-salary jobs in every major group and in total for every May, plus the moved detailed
 * occupations' own rows before MOVED_IN to restate the old years in today's groups (345 + 32 rows,
 * four columns of the 1.5 MB national_occupation table).
 */
export async function loadGroups(): Promise<Groups> {
  const moved = MOVES.flatMap((m) => m.codes.map((code) => `'${code}'`)).join(", ");
  const shift = MOVES.flatMap((m) => {
    const sum = `sum(r.employment) filter (where r.code in (${m.codes.map((c) => `'${c}'`).join(", ")}))`;
    return [`when '${m.to}' then ${sum}`, `when '${m.from}' then -${sum}`];
  }).join(" ");
  const rows = await query<{
    year: Int32;
    code: Utf8;
    name: Utf8;
    published: Float64;
    shift: Float64;
  }>(`with rows as (
  select year, occupation_code as code, occupation_name as name, occupation_group as level,
    employment
  from lake.data.bls.oews.national_occupation
  where occupation_group in ('total', 'major')
    or (year < ${String(MOVED_IN)} and occupation_code in (${moved}))
)
select g.year::int as year, g.code, last(g.name order by g.year) over (partition by g.code) as name,
  g.employment::double as published,
  (select coalesce(case g.code ${shift} else 0 end, 0)::double from rows r
    where r.year = g.year and r.level = 'detailed') as shift
from rows g
where g.level <> 'detailed' and g.employment is not null and g.employment <> 99999
order by g.code, g.year`);

  const years = [...new Set(rows.map((r) => r.year))].toSorted((a, b) => a - b);
  const missing = years
    .filter((y) => y < MOVED_IN)
    .filter(
      (y) =>
        rows.filter((r) => r.year === y && MOVES.some((m) => m.from === r.code) && r.shift < 0)
          .length !== MOVES.length,
    );
  if (missing.length > 0)
    throw new Error(
      `national_occupation lacks a moved occupation's row in ${missing.join(", ")}: cannot restate those years`,
    );

  const byCode = new Map<string, (typeof rows)[number][]>();
  for (const r of rows) byCode.set(r.code, [...(byCode.get(r.code) ?? []), r]);
  const series = [...byCode].flatMap(([code, list]): Group[] => {
    const [head] = list;
    const base = head ? head.published + head.shift : 0;
    const points = list.map((r) => ({
      year: r.year,
      published: r.published,
      jobs: r.published + r.shift,
      index: (r.published + r.shift) / base,
    }));
    const [first, last] = [points.at(0), points.at(-1)];
    if (!head || !first || !last || points.length !== years.length)
      throw new Error(`national_occupation has no row for ${code} in some year`);
    const move = MOVES.find((m) => m.from === code || m.to === code);
    const before = list.find((r) => r.year === MOVED_IN - 1);
    return [
      {
        code,
        name: head.name.replace(/ Occupations$/, ""),
        short: GROUPS.get(code.slice(0, 2)) ?? head.name,
        points,
        first,
        last,
        moved: move && before && { what: move.what, jobs: before.shift },
      },
    ];
  });
  const total = series.find((g) => g.code === "00-0000");
  const groups = series.filter((g) => g.code !== "00-0000");
  if (!total || groups.length !== 22)
    throw new Error(`national_occupation has ${String(groups.length)} major groups, not 22`);
  return {
    groups: groups.toSorted((a, b) => b.last.index - a.last.index),
    total,
    years,
  };
}
