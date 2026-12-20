import type { Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { ink, palette } from "../../../palette";
import { SECTORS, TOTAL, isSector, type Sector } from "../data";
import { formatChange, formatMultiple } from "../format";

/** BLS's levels of industry detail, coarsest first; a row nests only inside coarser ones. */
const DEPTH: Readonly<Record<string, number>> = {
  supersector: 0,
  supersector_part: 1,
  government_ownership: 1,
  sector: 2,
  naics3: 3,
  naics4: 4,
  government_detail: 4,
  naics5_6: 5,
};

/**
 * Where a code's children start, if not with its own digits less trailing zeros: CES codes
 * Transportation and Warehousing 43-400089, for NAICS 48-49, so its subsectors are 43-48xxxx and
 * 43-49xxxx.
 */
const STEMS: Readonly<Record<string, readonly string[]>> = { "43400089": ["4348", "4349"] };

/**
 * The ten supersectors in five groups, each of sectors that fared alike or do a similar kind of
 * work. Four take the palette's first four colours; the last, which as a whole ended near the jobs
 * it began with, is grey behind them.
 */
const GROUP_COLOUR = {
  "Education and health": palette.categorical[3],
  "Leisure and other services": palette.categorical[0],
  "Professional, financial and information": palette.categorical[1],
  Manufacturing: palette.categorical[2],
  "Government, trade, transportation, utilities and construction": ink.axis,
} as const;
export type GroupName = keyof typeof GROUP_COLOUR;
const GROUP_OF: Readonly<Record<Sector, GroupName>> = {
  "15000000": "Government, trade, transportation, utilities and construction",
  "30000000": "Manufacturing",
  "40000000": "Government, trade, transportation, utilities and construction",
  "50000000": "Professional, financial and information",
  "55000000": "Professional, financial and information",
  "60000000": "Professional, financial and information",
  "65000000": "Education and health",
  "70000000": "Leisure and other services",
  "80000000": "Leisure and other services",
  "90000000": "Government, trade, transportation, utilities and construction",
};

/** One piece of the city's jobs: a published industry with no published detail under it, or what
 * its published detail leaves of a broader one. Together the pieces add up to total nonfarm. */
export interface Part {
  /** The industry_code; a remainder takes its parent's code with an "r" in front. */
  readonly key: string;
  /** BLS's title, or "Rest of …" for a remainder. */
  readonly name: string;
  /** A title short enough to label a dot with. */
  readonly short: string;
  readonly supersector: Supersector;
  readonly rest: boolean;
  /** Annual average jobs in the first and the latest year. */
  readonly before: number;
  readonly after: number;
}

export interface Supersector {
  readonly code: string;
  readonly name: string;
  readonly group: Group;
}

export interface Group {
  readonly name: GroupName;
  readonly colour: string;
}

export interface NycIndustries {
  readonly first: number;
  readonly last: number;
  /** Largest now first. */
  readonly parts: readonly Part[];
  /** The group whose jobs grew by the largest multiple first. */
  readonly groups: readonly Group[];
  /** Total nonfarm for every year from the first published, 1950. */
  readonly totals: readonly { readonly year: number; readonly jobs: number }[];
}

/** Short titles for the industries the chart is likely to label; any other is cut generically. */
const SHORT: Readonly<Record<string, string>> = {
  "31000000": "Durable goods manufacturing",
  "32315000": "Apparel manufacturing",
  "41000000": "Wholesale trade",
  "50517000": "Telecommunications",
  "50516200": "Streaming and social media",
  "55522100": "Banks (depository credit)",
  "55523100": "Securities brokerage",
  "55524100": "Insurance carriers",
  "60541500": "Computer systems design",
  "60541600": "Management consulting",
  "65611300": "Private colleges",
  "65621600": "Home health care",
  "65624100": "Individual and family services",
  "65624200": "Food, housing and relief services",
  "65623200": "Residential disability and mental health care",
  "70713000": "Amusement and recreation",
  "70722511": "Full-service restaurants",
  "70722590": "Limited-service restaurants",
  "80813000": "Religious and civic organisations",
  "90919120": "U.S. Postal Service",
  "90936111": "Local government schools",
};
/** The SHORT title, else BLS's cut at " including", a parenthesis or a comma past 24 characters. */
function shorten(code: string, name: string): string {
  const cut = name
    .replace(/ including .*$/, "")
    .replace(/ \(.*\)/, "")
    .replace(/^(.{24,}?), .*$/, "$1");
  return SHORT[code] ?? `${cut.slice(0, 1)}${cut.slice(1).toLowerCase()}`;
}

/** The 1990 and latest rows for every industry, and total nonfarm for every year: one 30 KB file. */
export async function loadNycIndustries(): Promise<NycIndustries> {
  const rows = await query<{
    year: Int32;
    code: Utf8;
    name: Utf8;
    level: Utf8;
    ss: Utf8;
    jobs: Int32;
  }>(`with t as (from lake.data.bls.sae.new_york_city_annual)
select year::int as year, industry_code as code, industry_name as name, industry_level as level,
  supersector_code as ss, employment_not_seasonally_adjusted::int as jobs
from t
where industry_code = '${TOTAL}'
  or year = (select min(year) from t where industry_level <> 'total')
  or year = (select max(year) from t)
order by year, industry_code`);

  const totals = rows.filter((r) => r.code === TOTAL).map(({ year, jobs }) => ({ year, jobs }));
  const detail = rows.filter((r) => r.level in DEPTH);
  const first = detail[0]?.year;
  const last = totals.at(-1)?.year;
  if (first === undefined || last === undefined || first === last)
    throw new Error("new_york_city_annual has no industry detail in two years");

  // Only industries published in both years, so the two years cut the city the same way.
  const byCode = new Map<string, { before?: number; after?: number }>();
  for (const r of detail) {
    const seen = byCode.get(r.code) ?? {};
    byCode.set(r.code, r.year === first ? { ...seen, before: r.jobs } : { ...seen, after: r.jobs });
  }
  const industries = detail
    .filter((r) => r.year === last)
    .flatMap((r) => {
      const { before, after } = byCode.get(r.code) ?? {};
      return before === undefined || after === undefined
        ? []
        : [{ ...r, depth: DEPTH[r.level] ?? 0, before, after }];
    });
  type Industry = (typeof industries)[number];

  const supersectors = industries
    .filter((r) => r.level === "supersector")
    .map((r): Supersector => {
      if (!isSector(r.code)) throw new Error(`${r.name} is not one of the ten supersectors`);
      const name = GROUP_OF[r.code];
      return { code: r.ss, name: SECTORS[r.code], group: { name, colour: GROUP_COLOUR[name] } };
    });
  const supersectorOf = (ss: string): Supersector => {
    const found = supersectors.find((s) => s.code === ss);
    if (found === undefined) throw new Error(`supersector ${ss} has no row of its own`);
    return found;
  };

  // Each industry's parent: the deepest coarser industry in its supersector whose stem starts its
  // code (a supersector holds everything in it: Manufacturing 30 holds Durable Goods 31).
  const holds = (a: Industry, r: Industry): boolean =>
    a.ss === r.ss &&
    a.depth < r.depth &&
    (a.level === "supersector" ||
      (STEMS[a.code] ?? [a.code.replace(/0+$/, "").padEnd(2, "0")]).some((s) =>
        r.code.startsWith(s),
      ));
  const children = new Map<string, Industry[]>();
  for (const r of industries) {
    const parent = industries
      .filter((a) => holds(a, r))
      .reduce<Industry | undefined>(
        (p, a) => (p === undefined || a.depth > p.depth ? a : p),
        undefined,
      );
    if (parent !== undefined) children.set(parent.code, [...(children.get(parent.code) ?? []), r]);
  }

  const parts = industries
    .flatMap((r): Part[] => {
      const supersector = supersectorOf(r.ss);
      const kids = children.get(r.code) ?? [];
      if (kids.length === 0)
        return [
          {
            key: r.code,
            name: r.name,
            short: shorten(r.code, r.name),
            supersector,
            rest: false,
            before: r.before,
            after: r.after,
          },
        ];
      const before = r.before - kids.reduce((s, k) => s + k.before, 0);
      const after = r.after - kids.reduce((s, k) => s + k.after, 0);
      // Every figure is rounded to 100 jobs, so a remainder this small is rounding, not jobs.
      const slack = 50 * (kids.length + 1);
      if (Math.abs(before) <= slack && Math.abs(after) <= slack) return [];
      if (before <= 0 || after <= 0)
        throw new Error(`${r.name}'s published detail adds up to more than it`);
      const name = `Rest of ${r.name}`;
      return [
        {
          key: `r${r.code}`,
          name,
          short: `Rest of ${shorten(r.code, r.name).toLowerCase()}`,
          supersector,
          rest: true,
          before,
          after,
        },
      ];
    })
    .toSorted((a, b) => b.after - a.after);
  const growth = (group: GroupName): number => {
    const own = parts.filter((p) => p.supersector.group.name === group);
    return own.reduce((s, p) => s + p.after, 0) / own.reduce((s, p) => s + p.before, 0);
  };
  const groups = [...new Map(supersectors.map((s) => [s.group.name, s.group])).values()].toSorted(
    (a, b) => growth(b.name) - growth(a.name),
  );
  return { first, last, parts, groups, totals };
}

/** Growth by `m`: a percentage near no change ("+4%", "−26%"), a multiple beyond ("17×", "0.065×"). */
export const formatGrowth = (m: number): string =>
  m > 0.5 && m < 2 ? formatChange(m - 1, 0) : formatMultiple(m);
