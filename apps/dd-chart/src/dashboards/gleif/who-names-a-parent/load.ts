import type { Int32, Utf8 } from "apache-arrow";
import { TABLE, countryName, once, read } from "../data";

/**
 * What a current LEI says of its parents, in the order drawn. Each LEI is counted once, in the
 * first that holds:
 * - named: it names a direct or an ultimate accounting parent
 * - unnamed: it names none, but a reason it gives means that one exists
 * - tie: it names a fund manager, an umbrella, a master fund or, a branch, its head office
 * - none: it says that no accounting parent exists, or (about a hundred) says nothing
 */
export const SAYS = ["named", "unnamed", "tie", "none"] as const;
export type Says = (typeof SAYS)[number];

/** Why it says there is none, by the first reason it gives for its direct parent. */
export const REASONS = {
  people: "People control it",
  exempt: "Its owners need not consolidate",
  unknown: "No known person controls it",
} as const;
export type Reason = keyof typeof REASONS;
export const REASON_NAMES = ["people", "exempt", "unknown"] as const satisfies readonly Reason[];

export type Counts = Readonly<Record<Says | Reason | "total", number>>;

/** The issuers whose clients' answers show how much the wording is the issuer's, by their own LEI. */
const ISSUERS = {
  bloomberg: "5493001KJTIIGC8Y1R12",
  ubisecure: "529900T8BM49AURSDO55",
  bundesanzeiger: "39120001KULK7200U106",
  eqs: "529900F6BNUR3RJ2WH29",
  kvk: "724500A93Z8V1MJK5349",
} as const;
type Issuer = keyof typeof ISSUERS;

/** One bar, or one row of the table. */
export interface Group {
  readonly id: string;
  readonly label: string;
  readonly counts: Counts;
}

export interface Register {
  readonly all: Group;
  /** Every kind of entity by size, and the 0.3% that is none of KINDS last, in one (id ""). */
  readonly kinds: readonly Group[];
  /** The countries drawn: most with a parent first, named or not, and the remainder last. */
  readonly drawn: readonly Group[];
  /** The table's countries: every one of LISTED current LEIs or more by size, then the rest in one. */
  readonly listed: readonly Group[];
  /** Funds, and those of them that say `tie`. */
  readonly funds: Counts;
  /** How many of Luxembourg's fund and branch ties are funds'. */
  readonly luxembourgFunds: number;
  /** The clients of an issuer, or of all of them, in one country; companies and others only where a reason is compared. */
  readonly issuer: (country: string, issuer?: Issuer, companies?: boolean) => Counts;
}

/** A country has a row of its own from this share of the current LEIs: about 12 px of height. */
const OWN_ROW = 0.02;
/** A country has a row of the table from this many current LEIs. */
export const LISTED = 1000;

const KINDS: ReadonlyMap<string, string> = new Map([
  ["GENERAL", "Companies and others"],
  ["FUND", "Funds"],
  ["SOLE_PROPRIETOR", "Sole proprietors"],
]);

// Reasons that mean a parent exists: the two in use, and the five that NON_PUBLIC took in in 2022
// (docs/knowledge-base/gleif/golden_copy/relationships_and_exceptions.md, "Ten reasons").
const SQL = `
with tied as (
  select child_lei as lei, bool_or(relationship_suffix in ('D', 'U')) as names_parent
  from ${TABLE.relationships}
  group by child_lei
), withheld as (
  select distinct lei
  from ${TABLE.exceptions}
  where list_has_any(exception_reasons, ['NO_LEI', 'NON_PUBLIC', 'CONSENT_NOT_OBTAINED',
    'BINDING_LEGAL_COMMITMENTS', 'DETRIMENT_NOT_EXCLUDED', 'DISCLOSURE_DETRIMENTAL', 'LEGAL_OBSTACLES'])
), direct as (
  select lei, exception_reasons[1] as reason
  from ${TABLE.exceptions}
  where exception_suffix = 'D'
    and exception_reasons[1] in ('NATURAL_PERSONS', 'NON_CONSOLIDATING', 'NO_KNOWN_PERSON')
), said as (
  select
    coalesce(e.legal_jurisdiction_country, '') as country,
    e.entity_category as kind,
    case e.managing_lou_lei
      ${Object.entries(ISSUERS)
        .map(([name, lei]) => `when '${lei}' then '${name}'`)
        .join("\n      ")}
      else ''
    end as issuer,
    case
      when t.names_parent then 'named'
      when w.lei is not null then 'unnamed'
      when t.lei is not null then 'tie'
      else 'none'
    end as says,
    coalesce(d.reason, '') as reason
  from ${TABLE.entities} as e
  left join tied as t on t.lei = e.lei
  left join withheld as w on w.lei = e.lei
  left join direct as d on d.lei = e.lei
  where e.registration_status = 'ISSUED'
)
select
  country, kind, issuer,
  count(*)::int as total,
  (count(*) filter (says = 'named'))::int as named,
  (count(*) filter (says = 'unnamed'))::int as unnamed,
  (count(*) filter (says = 'tie'))::int as tie,
  (count(*) filter (says = 'none'))::int as none,
  (count(*) filter (says = 'none' and reason = 'NATURAL_PERSONS'))::int as people,
  (count(*) filter (says = 'none' and reason = 'NON_CONSOLIDATING'))::int as exempt,
  (count(*) filter (says = 'none' and reason = 'NO_KNOWN_PERSON'))::int as unknown
from said
group by country, kind, issuer`;

type Cell = Counts & { readonly country: string; readonly kind: string; readonly issuer: string };

const sum = (cells: readonly Counts[]): Counts => {
  const of = (key: keyof Counts): number => cells.reduce((s, c) => s + c[key], 0);
  return {
    total: of("total"),
    named: of("named"),
    unnamed: of("unnamed"),
    tie: of("tie"),
    none: of("none"),
    people: of("people"),
    exempt: of("exempt"),
    unknown: of("unknown"),
  };
};

/** Map.groupBy, which the ES2023 target lacks. */
const groupBy = <T>(items: readonly T[], key: (item: T) => string): Map<string, T[]> => {
  const groups = new Map<string, T[]>();
  for (const item of items) {
    const group = groups.get(key(item));
    if (group === undefined) groups.set(key(item), [item]);
    else group.push(item);
  }
  return groups;
};

/** The reason most of those that say there is none give, with how many do. */
export const mostCommon = (counts: Counts): { readonly reason: Reason; readonly n: number } =>
  REASON_NAMES.map((reason) => ({ reason, n: counts[reason] })).reduce((a, b) =>
    b.n > a.n ? b : a,
  );

export const loadRegister = once(async (): Promise<Register> => {
  const cells: readonly Cell[] = await read<
    Record<"country" | "kind" | "issuer", Utf8> & Record<keyof Counts, Int32>
  >(SQL, "current LEIs");
  const all = sum(cells);
  const orange = ({ counts }: Group): number => (counts.named + counts.unnamed) / counts.total;

  const countries = [...groupBy(cells, (c) => c.country)]
    .map(([id, of]): Group => ({ id, label: countryName(id), counts: sum(of) }))
    .toSorted((a, b) => b.counts.total - a.counts.total);
  /** The countries `keep` lets through, and the others as one more group. */
  const folded = (keep: (g: Group) => boolean): { own: Group[]; rest: Group[] } => {
    const others = countries.filter((g) => !keep(g));
    return {
      own: countries.filter(keep),
      rest:
        others.length === 0
          ? []
          : [
              {
                id: "others",
                label: `${String(others.length)} others`,
                counts: sum(others.map((g) => g.counts)),
              },
            ],
    };
  };
  const rows = folded((g) => g.counts.total >= OWN_ROW * all.total);
  const table = folded((g) => g.counts.total >= LISTED);

  const kinds = [...groupBy(cells, (c) => (KINDS.has(c.kind) ? c.kind : ""))]
    .map(([id, of]): Group => ({
      id,
      label: KINDS.get(id) ?? "Public bodies, branches",
      counts: sum(of),
    }))
    .toSorted((a, b) => b.counts.total - a.counts.total);

  return {
    all: { id: "all", label: "All current LEIs", counts: all },
    kinds: [...kinds.filter((g) => g.id !== ""), ...kinds.filter((g) => g.id === "")],
    drawn: [...rows.own.toSorted((a, b) => orange(b) - orange(a)), ...rows.rest],
    listed: [...table.own, ...table.rest],
    funds: sum(cells.filter((c) => c.kind === "FUND")),
    luxembourgFunds: sum(cells.filter((c) => c.country === "LU" && c.kind === "FUND")).tie,
    issuer: (country, issuer, companies = false) =>
      sum(
        cells.filter(
          (c) =>
            c.country === country &&
            (issuer === undefined || c.issuer === issuer) &&
            (!companies || c.kind === "GENERAL"),
        ),
      ),
  };
});
