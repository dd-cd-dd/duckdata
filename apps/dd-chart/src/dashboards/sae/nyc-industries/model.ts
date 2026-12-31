import type { Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { ink, palette } from "../../../palette";
import { SECTORS, isSector, type Sector } from "../data";
import { formatChange, formatMultiple } from "../format";
import { groupBy } from "../stats";

export interface Group {
  readonly name: string;
  readonly colour: string;
  /** Jobs in the latest year over jobs in the first, as for a Part. */
  readonly growth: number;
}

/**
 * The ten supersectors in five groups, each of sectors that fared alike or do a similar kind of
 * work. Four take the palette's first four colours; the last, which as a whole ended near the jobs
 * it began with, is grey behind them.
 */
const GROUPS: readonly (Omit<Group, "growth"> & { readonly sectors: readonly Sector[] })[] = [
  {
    name: "Education and health",
    colour: palette.categorical[3],
    sectors: ["65000000"],
  },
  {
    name: "Leisure and other services",
    colour: palette.categorical[0],
    sectors: ["70000000", "80000000"],
  },
  {
    name: "Professional, financial and information",
    colour: palette.categorical[1],
    sectors: ["50000000", "55000000", "60000000"],
  },
  {
    name: "Manufacturing",
    colour: palette.categorical[2],
    sectors: ["30000000"],
  },
  {
    name: "Government, trade, transportation, utilities and construction",
    colour: ink.axis,
    sectors: ["15000000", "40000000", "90000000"],
  },
];

/** One piece of the city's jobs: a published industry with no published detail under it, or what
 * its published detail leaves of a broader one. Together the pieces add up to total nonfarm. */
export interface Part {
  /** The industry_code; no industry has both its own piece and a remainder. */
  readonly code: string;
  /** BLS's title, or "Rest of …" for a remainder. */
  readonly name: string;
  /** A title short enough to label a dot with. */
  readonly short: string;
  readonly supersector: string;
  readonly group: Group;
  readonly rest: boolean;
  /** Annual average jobs in the first and the latest year. */
  readonly before: number;
  readonly after: number;
  readonly growth: number;
}

export interface NycIndustries {
  readonly first: number;
  readonly last: number;
  /** The largest growth first, as are the groups. */
  readonly parts: readonly Part[];
  readonly groups: readonly Group[];
  /** Total nonfarm for every year from the first published, 1950. */
  readonly totals: readonly { readonly year: number; readonly jobs: number }[];
}

/** Short titles where BLS's, cut at " including", a parenthesis or a late comma, will not do. */
const SHORT: Readonly<Record<string, string>> = {
  "31000000": "Durable goods manufacturing",
  "65611300": "Private colleges",
  "65621600": "Home health care",
  "65624200": "Food, housing and relief services",
  "65623200": "Residential disability and mental health care",
};

/** Every industry in the first year with detail, 1990, and the latest, and every year's total. */
export async function loadNycIndustries(): Promise<NycIndustries> {
  const [rows, totals] = await Promise.all([
    // Only industries published in both years, so the two years cut the city the same way.
    query<{
      code: Utf8;
      name: Utf8;
      sector: Utf8;
      first: Int32;
      last: Int32;
      before: Int32;
      after: Int32;
    }>(`with t as (
  from lake.data.bls.sae.new_york_city_annual where industry_level not in ('total', 'aggregate')
)
select industry_code as code, industry_name as name, supersector_code || '000000' as sector,
  min(year)::int as first, max(year)::int as last,
  arg_min(employment_not_seasonally_adjusted, year)::int as before,
  arg_max(employment_not_seasonally_adjusted, year)::int as after
from t
where year in (select unnest([min(year), max(year)]) from t)
group by all
having count(*) = 2`),
    query<{ year: Int32; jobs: Int32 }>(`select year::int as year,
  employment_not_seasonally_adjusted::int as jobs
from lake.data.bls.sae.new_york_city_annual
where industry_level = 'total'
order by year`),
  ]);
  const [years] = rows;
  if (years === undefined)
    throw new Error("new_york_city_annual has no industry detail in two years");

  // What the codes inside an industry start with: its own digits less trailing zeros, or for a
  // supersector anything (Manufacturing 30 holds Durable Goods 31). Transportation and Warehousing
  // is 43-400089, for NAICS 48-49, so what it holds starts 43-4.
  const industries = rows.map((r) => {
    if (!isSector(r.sector)) throw new Error(`${r.name} is in none of the ten supersectors`);
    const stem = r.code === r.sector ? "" : r.code.replace(/0+(89)?$/, "");
    return { ...r, sector: r.sector, stem };
  });
  // By the code of the narrowest industry each is inside.
  const children = groupBy(
    industries,
    (r) =>
      industries
        .filter((a) => a !== r && a.sector === r.sector && r.code.startsWith(a.stem))
        .toSorted((a, b) => b.stem.length - a.stem.length)[0]?.code,
  );
  const sum = (of: readonly { before: number; after: number }[]) => ({
    before: of.reduce((s, r) => s + r.before, 0),
    after: of.reduce((s, r) => s + r.after, 0),
  });

  const groups = GROUPS.map((group) => {
    const { before, after } = sum(
      industries.filter((r) => r.code === r.sector && group.sectors.includes(r.sector)),
    );
    return { ...group, growth: after / before };
  }).toSorted((a, b) => b.growth - a.growth);
  const parts = groups
    .flatMap((group) =>
      industries
        .filter((r) => group.sectors.includes(r.sector))
        .flatMap((r): Part[] => {
          const kids = children.get(r.code) ?? [];
          const rest = kids.length > 0;
          const inside = sum(kids);
          const [before, after] = [r.before - inside.before, r.after - inside.after];
          // Figures are rounded to 100 jobs, so a piece this small is rounding; a log scale has no 0.
          if (Math.min(before, after) <= 50 * (kids.length + 1)) return [];
          const cut = r.name
            .replace(/ including .*$| \(.*\)/g, "")
            .replace(/^(.{24,}?), .*$/, "$1");
          return [
            {
              code: r.code,
              name: rest ? `Rest of ${r.name}` : r.name,
              // Lower case after the first word, but for initials: "U.S. postal service".
              short: SHORT[r.code] ?? cut.replace(/(?<=\W)[A-Z](?=[a-z])/g, (c) => c.toLowerCase()),
              supersector: SECTORS[r.sector],
              group,
              rest,
              before,
              after,
              growth: after / before,
            },
          ];
        }),
    )
    .toSorted((a, b) => b.growth - a.growth);
  return { first: years.first, last: years.last, parts, groups, totals };
}

/** Growth by `m`: a percentage near no change ("+4%", "−26%"), a multiple beyond ("17×", "0.065×"). */
export const formatGrowth = (m: number): string =>
  m > 0.5 && m < 2 ? formatChange(m - 1, 0) : formatMultiple(m);
