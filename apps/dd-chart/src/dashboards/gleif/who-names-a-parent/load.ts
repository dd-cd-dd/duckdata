import type { Int32, Utf8 } from "apache-arrow";
import { TABLE, countryName, groupBy, once, read } from "../data";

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

/** Why it says there is none, by the reason it gives for its direct parent; in brief for a narrow bar. */
export const REASONS = [
  { reason: "people", label: "Controlled by people", brief: "people" },
  { reason: "exempt", label: "Owners need not consolidate", brief: "need not consolidate" },
  { reason: "unknown", label: "No known controller", brief: "not known" },
] as const;

type Counts = Readonly<Record<Says | (typeof REASONS)[number]["reason"] | "total", number>>;

/** One bar, or one row of the table. */
export interface Group {
  readonly id: string;
  readonly label: string;
  readonly counts: Counts;
}

export interface Register {
  readonly all: Group;
  /** Every kind of entity, and the 0.3% that is of no kind drawn last, in one (id ""). */
  readonly kinds: readonly Group[];
  /** The countries drawn: most with a parent first, named or not, and the remainder last. */
  readonly drawn: readonly Group[];
  /** The table's countries: every one of LISTED current LEIs or more by size, then the rest in one. */
  readonly listed: readonly Group[];
}

/** A country has a row of its own from this share of the current LEIs: about 12 px of height. */
const OWN_ROW = 0.02;
/** A country has a row of the table from this many current LEIs. */
export const LISTED = 1000;

const KINDS: ReadonlyMap<string, string> = new Map([
  ["GENERAL", "Companies and others"],
  ["FUND", "Funds"],
  ["SOLE_PROPRIETOR", "Sole proprietors"],
  ["", "Public bodies, branches"],
]);

// Reasons that mean a parent exists: the two in use, and the five that NON_PUBLIC took in in 2022
// (docs/knowledge-base/gleif/golden_copy/relationships_and_exceptions.md, "Ten reasons").
const SQL = `
with tied as (
  select child_lei as lei, bool_or(relationship_suffix in ('D', 'U')) as names_parent
  from ${TABLE.relationships}
  group by child_lei
), excepted as (
  select
    lei,
    bool_or(list_has_any(exception_reasons, ['NO_LEI', 'NON_PUBLIC', 'CONSENT_NOT_OBTAINED',
      'BINDING_LEGAL_COMMITMENTS', 'DETRIMENT_NOT_EXCLUDED', 'DISCLOSURE_DETRIMENTAL', 'LEGAL_OBSTACLES'])) as withheld,
    max(exception_reasons[1]) filter (exception_suffix = 'D') as reason
  from ${TABLE.exceptions}
  group by lei
), said as (
  select
    coalesce(e.legal_jurisdiction_country, 'ZZ') as country,
    e.entity_category as kind,
    x.reason,
    case
      when t.names_parent then 'named'
      when x.withheld then 'unnamed'
      when t.lei is not null then 'tie'
      else 'none'
    end as says
  from ${TABLE.entities} as e
  left join tied as t on t.lei = e.lei
  left join excepted as x on x.lei = e.lei
  where e.registration_status = 'ISSUED'
)
select
  country, kind,
  count(*)::int as total,
  (count(*) filter (says = 'named'))::int as named,
  (count(*) filter (says = 'unnamed'))::int as unnamed,
  (count(*) filter (says = 'tie'))::int as tie,
  (count(*) filter (says = 'none'))::int as none,
  (count(*) filter (says = 'none' and reason = 'NATURAL_PERSONS'))::int as people,
  (count(*) filter (says = 'none' and reason = 'NON_CONSOLIDATING'))::int as exempt,
  (count(*) filter (says = 'none' and reason = 'NO_KNOWN_PERSON'))::int as unknown
from said
group by country, kind`;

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

/** The groups of `least` current LEIs or more, and the others as one more. */
const folded = (groups: readonly Group[], least: number): Group[] => {
  const others = groups.filter((g) => g.counts.total < least);
  return [
    ...groups.filter((g) => g.counts.total >= least),
    {
      id: "others",
      label: `${String(others.length)} others`,
      counts: sum(others.map((g) => g.counts)),
    },
  ];
};

export const loadRegister = once(async (): Promise<Register> => {
  const cells = await read<Record<"country" | "kind", Utf8> & Record<keyof Counts, Int32>>(
    SQL,
    "current LEIs",
  );
  const all = sum(cells);
  const parented = ({ counts }: Group): number => (counts.named + counts.unnamed) / counts.total;
  const countries = [...groupBy(cells, (c) => c.country)]
    .map(([id, of]): Group => ({ id, label: countryName(id), counts: sum(of) }))
    .toSorted((a, b) => b.counts.total - a.counts.total);
  return {
    all: { id: "all", label: "All current LEIs", counts: all },
    kinds: [...KINDS].map(([id, label]) => ({
      id,
      label,
      counts: sum(cells.filter((c) => (KINDS.has(c.kind) ? c.kind : "") === id)),
    })),
    drawn: folded(
      countries.toSorted((a, b) => parented(b) - parented(a)),
      OWN_ROW * all.total,
    ),
    listed: folded(countries, LISTED),
  };
});
