import type { Int32, Utf8 } from "apache-arrow";
import { once, read, TABLE } from "../data";

/** How many countries the matrix has, on each side and at every width. */
export const SHOWN = 24;

/** The entities of one country whose ultimate parent is in another, or in the same. */
export interface Pair {
  readonly owner: string;
  readonly host: string;
  readonly entities: number;
  /** The distinct ultimate parents of those entities. */
  readonly groups: number;
  /** The entities of the parent with most of them. */
  readonly largest: number;
}

export interface Country {
  readonly code: string;
  /** Entities anywhere else whose ultimate parent is here, and in how many countries they are. */
  readonly owned: number;
  readonly ownedIn: number;
  /** Entities here whose ultimate parent is anywhere else, and from how many countries. */
  readonly hosted: number;
  readonly ownersFrom: number;
  /** The foreign countries with most entities here, the first of all owners first. */
  readonly owners: readonly Pair[];
  /** The foreign countries where its groups have most entities. */
  readonly hosts: readonly Pair[];
}

/** An owner, and the shown countries where it owns most of what is foreign-owned, the largest first. */
export interface Lead {
  readonly owner: string;
  readonly hosts: readonly Country[];
}

export interface Ownership {
  /** The SHOWN countries with most ties across a border, those that own most abroad first. */
  readonly countries: readonly Country[];
  /** The pair, with zeros where the register has no such tie. */
  readonly pair: (owner: string, host: string) => Pair;
  /** Every current tie to an ultimate parent, and those that cross a border. */
  readonly ties: number;
  readonly crossing: number;
  readonly pairs: number;
  /** The ties across a border with both ends in the shown countries. */
  readonly inside: number;
  /** Who leads where, the owner that leads in most countries first: by entities, by groups, and without each pair's largest group. */
  readonly leads: readonly Lead[];
  readonly leadsByGroups: readonly Lead[];
  readonly leadsWithoutLargest: readonly Lead[];
}

/**
 * The current ultimate parent of every entity that names one, counted by the two countries. ACTIVE
 * and PUBLISHED together are the ties somebody has kept up: a lapsed record still says ACTIVE.
 * A child names one ultimate parent, so a tie is an entity. One that names itself would be no tie.
 */
const SQL = `with ties as (
  select r.parent_lei, p.legal_jurisdiction_country as owner, c.legal_jurisdiction_country as host,
    count(*) as n
  from ${TABLE.relationships} as r
  inner join ${TABLE.entities} as c on c.lei = r.child_lei
  inner join ${TABLE.entities} as p on p.lei = r.parent_lei
  where r.relationship_suffix = 'U' and r.relationship_status = 'ACTIVE'
    and r.registration_status = 'PUBLISHED' and r.child_lei <> r.parent_lei
    and c.legal_jurisdiction_country is not null and p.legal_jurisdiction_country is not null
  group by all
)
select owner, host, sum(n)::int as entities, count(*)::int as groups, max(n)::int as largest
from ties
group by owner, host
order by entities desc, owner, host`;

export const loadOwnership = once(async (): Promise<Ownership> => {
  const all: readonly Pair[] = await read<{
    owner: Utf8;
    host: Utf8;
    entities: Int32;
    groups: Int32;
    largest: Int32;
  }>(SQL, "ties to an ultimate parent");
  // In the order of the query, so the first pair of a country is its largest.
  const abroad = all.filter((p) => p.owner !== p.host);
  const total = (pairs: readonly Pair[]): number => pairs.reduce((sum, p) => sum + p.entities, 0);

  const countries = [...new Set(abroad.flatMap((p) => [p.owner, p.host]))]
    .map((code): Country => {
      const hosts = abroad.filter((p) => p.owner === code);
      const owners = abroad.filter((p) => p.host === code);
      return {
        code,
        owned: total(hosts),
        ownedIn: hosts.length,
        hosted: total(owners),
        ownersFrom: owners.length,
        owners,
        hosts,
      };
    })
    .toSorted((a, b) => b.owned + b.hosted - a.owned - a.hosted || a.code.localeCompare(b.code))
    .slice(0, SHOWN)
    .toSorted((a, b) => b.owned - a.owned || a.code.localeCompare(b.code));

  /** The countries by their owner with most of `size`. */
  const leads = (size: (p: Pair) => number): Lead[] => {
    const led = countries
      .toSorted((a, b) => b.hosted - a.hosted)
      .map((country) => ({
        country,
        // ZZ is ISO's code for no country: one nobody abroad owns anything in.
        owner: country.owners.toSorted((a, b) => size(b) - size(a))[0]?.owner ?? "ZZ",
      }));
    return [...new Set(led.map((l) => l.owner))]
      .map((owner) => ({
        owner,
        hosts: led.filter((l) => l.owner === owner).map((l) => l.country),
      }))
      .toSorted((a, b) => b.hosts.length - a.hosts.length || a.owner.localeCompare(b.owner));
  };
  const byPair = new Map(all.map((p) => [`${p.owner}>${p.host}`, p]));
  const shown = new Set(countries.map((c) => c.code));
  return {
    countries,
    pair: (owner, host) =>
      byPair.get(`${owner}>${host}`) ?? { owner, host, entities: 0, groups: 0, largest: 0 },
    ties: total(all),
    crossing: total(abroad),
    pairs: abroad.length,
    inside: total(abroad.filter((p) => shown.has(p.owner) && shown.has(p.host))),
    leads: leads((p) => p.entities),
    leadsByGroups: leads((p) => p.groups),
    leadsWithoutLargest: leads((p) => p.entities - p.largest),
  };
});
