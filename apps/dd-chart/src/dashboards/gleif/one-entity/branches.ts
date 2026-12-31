import { COLOUR, TABLE } from "../data";
import type { Related } from "./load";

// The branches of an entity's tree, each written twice: as the SPARQL a reader can run elsewhere
// (docs/knowledge-base/gleif/golden_copy/gleif.ttl maps the tables to these terms) and as the SQL
// the page runs, as the browser's DuckDB has no SPARQL. Both give the same statements: a subject, a
// predicate and an object. IRIs are whole in the rows and shortened only when shown.

/** One statement of the graph. */
export interface Statement {
  /** An IRI. */
  readonly s: string;
  /** With its prefix: "gleif-base:hasCity". */
  readonly p: string;
  /** An IRI, or the text itself; a date and an instant are as the RDF writes them. */
  readonly o: string;
}

export const PREFIXES = {
  rdf: "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
  "gleif-base": "https://www.gleif.org/ontology/Base/",
  "gleif-L1": "https://www.gleif.org/ontology/L1/",
  "gleif-L2": "https://www.gleif.org/ontology/L2/",
  "gleif-repex": "https://www.gleif.org/ontology/ReportingException/",
  dd: "https://docs.mallard.fish/knowledge-base/gleif/golden_copy/rdf/#",
  country: "https://www.omg.org/spec/LCC/Countries/ISO3166-1-CountryCodes-Adjunct/",
  region: "https://www.omg.org/spec/LCC/Countries/ISO3166-2-SubdivisionCodes-Adjunct/",
  elf: "https://rdf.gleif.org/EntityLegalForm/ELF-",
  authority: "https://rdf.gleif.org/RegistrationAuthority/",
  exception: "https://rdf.gleif.org/ReportingException/X-",
  relationship: "https://rdf.gleif.org/L2/R-",
  lei: "https://rdf.gleif.org/L1/L-",
} as const;

/** The IRI of the entity itself; its LEI record's ends in "-LEI" too. */
export const iriOf = (lei: string): string => `${PREFIXES.lei}${lei}`;
/** The LEI in an entity's IRI. */
export const leiOf = (iri: string): string => iri.slice(PREFIXES.lei.length);
/** "lei:F0HU…" for an IRI under one of the prefixes, "<https://…>" for another, text as it is. */
export function shorten(term: string): string {
  const found = Object.entries(PREFIXES).find(([, iri]) => term.startsWith(iri));
  if (found !== undefined) return `${found[0]}:${term.slice(found[1].length)}`;
  return term.startsWith("https://rdf.gleif.org/") ? `<${term}>` : term;
}

/** `query` after a PREFIX line for each prefix it uses. */
const withPrefixes = (query: string): string =>
  [
    ...Object.entries(PREFIXES)
      .filter(([name]) => new RegExp(`(?<![\\w-])${name}:`).test(query))
      .map(([name, iri]) => `PREFIX ${name}: <${iri}>`),
    query,
  ].join("\n");

/** The eight kinds of address and how the IRI of each ends; no entity has two that end alike. */
const ADDRESSES = [
  ["LEGAL_ADDRESS", "gleif-L1:hasLegalAddress", "LAL"],
  ["HEADQUARTERS_ADDRESS", "gleif-L1:hasHeadquartersAddress", "HQL"],
  ["ALTERNATIVE_LANGUAGE_LEGAL_ADDRESS", "gleif-L1:hasAlternativeLanguageLegalAddress", "LAA"],
  [
    "ALTERNATIVE_LANGUAGE_HEADQUARTERS_ADDRESS",
    "gleif-L1:hasAlternativeLanguageHeadquartersAddress",
    "HQA",
  ],
  [
    "PREFERRED_ASCII_TRANSLITERATED_LEGAL_ADDRESS",
    "gleif-L1:hasPreferredASCIITransliteratedLegalAddress",
    "LAT",
  ],
  [
    "PREFERRED_ASCII_TRANSLITERATED_HEADQUARTERS_ADDRESS",
    "gleif-L1:hasPreferredASCIITransliteratedHeadquartersAddress",
    "HQT",
  ],
  [
    "AUTO_ASCII_TRANSLITERATED_LEGAL_ADDRESS",
    "gleif-L1:hasAutoASCIITransliteratedLegalAddress",
    "LAT",
  ],
  [
    "AUTO_ASCII_TRANSLITERATED_HEADQUARTERS_ADDRESS",
    "gleif-L1:hasAutoASCIITransliteratedHeadquartersAddress",
    "HQT",
  ],
] as const;
/** The names beside the legal one. */
const NAMES = [
  ["PREVIOUS_LEGAL_NAME", "gleif-L1:hasPreviousLegalName"],
  ["TRADING_OR_OPERATING_NAME", "gleif-L1:hasTradingOrOperatingName"],
  ["ALTERNATIVE_LANGUAGE_LEGAL_NAME", "gleif-L1:hasAlternativeLanguageLegalName"],
  [
    "PREFERRED_ASCII_TRANSLITERATED_LEGAL_NAME",
    "gleif-L1:hasPreferredASCIITransliteratedLegalName",
  ],
  ["AUTO_ASCII_TRANSLITERATED_LEGAL_NAME", "gleif-L1:hasAutoASCIITransliteratedLegalName"],
] as const;

/** `subject ?p ?o` for the predicates given, a line each, the subject given back as ?s. */
const facts = (subject: string, predicates: readonly string[]): string =>
  `VALUES ?p {
      ${predicates.join("\n      ")}
    }
    ${subject} ?p ?o BIND(${subject} AS ?s)`;

/** An ISO date and time in UTC, as gleif.ttl writes one. */
const instant = (column: string): string =>
  `strftime(${column} at time zone 'UTC', '%Y-%m-%dT%H:%M:%S.%gZ')`;
/** The predicates of a kind of thing, each with the SQL of its object; a null is no statement. */
type Facts = readonly (readonly [predicate: string, sql: string])[];
const ENTITY: Facts = [
  ["rdf:type", "'https://www.gleif.org/ontology/L1/RegisteredEntity'"],
  ["rdf:type", "entity_category_iri"],
  ["rdf:type", "entity_sub_category_iri"],
  ["gleif-base:hasEntityStatus", "entity_status_iri"],
  ["gleif-base:hasLegalJurisdiction", "legal_jurisdiction_iri"],
  ["gleif-L1:hasLegalForm", "legal_form_iri"],
  ["gleif-L1:hasLegalFormText", "legal_form_text"],
  ["gleif-base:hasEntityCreationDate", "entity_creation_date::varchar"],
];
const RECORD: Facts = [
  ["gleif-L1:LEI", "lei"],
  ["gleif-base:hasRegistrationStatus", "registration_status_iri"],
  ["gleif-base:hasInitialRegistrationDate", instant("initial_registration_at")],
  ["gleif-base:hasLastUpdateDate", instant("last_update_at")],
  ["gleif-base:hasNextRenewalDate", instant("next_renewal_at")],
  ["gleif-L1:hasManagingLOU", `'${PREFIXES.lei}' || managing_lou_lei`],
  ["gleif-L1:hasValidationSources", "validation_sources_iri"],
  ["dd:conformityFlag", "conformity_flag"],
];
const ADDRESS: Facts = [
  ["gleif-base:hasAddressLine1", "address_line_1"],
  ["gleif-base:hasAddressLine2", "address_line_2"],
  ["gleif-base:hasAddressLine3", "address_line_3"],
  ["gleif-base:hasAddressLine4", "address_line_4"],
  ["gleif-base:hasAddressNumber", "address_number"],
  ["gleif-base:hasAddressNumberWithinBuilding", "address_number_within_building"],
  ["gleif-base:hasMailRouting", "mail_routing"],
  ["gleif-base:hasPostalCode", "postal_code"],
  ["gleif-base:hasCity", "city"],
  ["gleif-base:hasRegion", `'${PREFIXES.region}' || region_code`],
  ["gleif-base:hasCountry", `'${PREFIXES.country}' || country_code`],
];
const EVENT: Facts = [
  ["gleif-base:hasEventKind", "event_type_iri"],
  ["gleif-base:hasEventStatus", "event_status_iri"],
  ["gleif-base:hasEffectiveDate", "effective_date::varchar"],
  ["gleif-base:hasRecordedDate", instant("recorded_at")],
  ["gleif-base:hasValidationDocuments", "validation_documents_iri"],
  ["gleif-base:hasValidationReference", "validation_reference"],
];

/** What an entity says of itself: a branch is there where it has a statement. */
export const ABOUT = {
  exceptions: {
    label: "Why a parent is not named",
    predicate: "gleif-repex:hasExceptionReason",
    sparql: (lei: string) => `SELECT ?s ?p ?o {
${["D", "U"]
  .map(
    (end) =>
      `  { ${facts(`exception:${lei}-${end}`, ["rdf:type", "gleif-repex:hasExceptionReason", "gleif-repex:hasExceptionReference"])} }`,
  )
  .join("\n  UNION\n")} }`,
  },
  names: {
    label: "Names",
    predicate: "gleif-L1:hasLegalName",
    sparql: (lei: string) => `SELECT ?s ?p ?o {
    ${facts(`lei:${lei}`, ["gleif-L1:hasLegalName", ...NAMES.map(([, p]) => p)])} }`,
  },
  entity: {
    label: "The entity",
    predicate: "gleif-L1:RegisteredEntity",
    sparql: (lei: string) => `SELECT ?s ?p ?o {
    ${facts(`lei:${lei}`, [...new Set(ENTITY.map(([p]) => p))])} }`,
  },
  record: {
    label: "Its LEI record",
    predicate: "gleif-L1:identifiesAndRecords",
    sparql: (lei: string) => `SELECT ?s ?p ?o {
  { ${facts(
    `lei:${lei}-LEI`,
    RECORD.map(([p]) => p),
  )} }
  UNION
  { lei:${lei}-LEI gleif-L1:hasManagingLOU ?s . ?s gleif-L1:hasLegalName ?o
    BIND(gleif-L1:hasLegalName AS ?p) } }`,
  },
  addresses: {
    label: "Addresses",
    predicate: "gleif-L1:hasLegalAddress",
    sparql: (lei: string) => `SELECT ?s ?p ?o {
  { ${facts(
    `lei:${lei}`,
    ADDRESSES.map(([, p]) => p),
  )} }
${[...new Set(ADDRESSES.map(([, , end]) => `lei:${lei}-${end}`))].map((a) => `  UNION { ${a} ?p ?o BIND(${a} AS ?s) }`).join("\n")}
  FILTER(?p != rdf:type) }`,
  },
  registers: {
    label: "Register entries",
    predicate: "gleif-L1:hasRegistrationIdentifier",
    sparql: (lei: string) => `SELECT ?s ?p ?entry ?id ?authority {
${[
  [`lei:${lei}`, "gleif-L1:hasRegistrationIdentifier"],
  [`lei:${lei}-LEI`, "gleif-L1:hasValidationIdentifier"],
  [`lei:${lei}-LEI`, "gleif-L1:hasOtherValidationIdentifier"],
]
  .map(
    ([s = "", p = ""]) => `  { ${s} ${p} ?entry .
    ?entry gleif-L1:hasEntityID ?id ;
      gleif-L1:hasRegisteredAuthority ?authority
    BIND(${s} AS ?s) BIND(${p} AS ?p) }`,
  )
  .join("\n  UNION\n")} }`,
  },
  events: {
    label: "Events",
    predicate: "gleif-base:hasEvent",
    sparql: (lei: string) => `SELECT ?event ?kind ?status ?effective ?recorded ?documents
  ?reference {
  lei:${lei} gleif-base:hasEvent ?event .
  ?event gleif-base:hasEventKind ?kind ;
    gleif-base:hasEventStatus ?status ;
    gleif-base:hasRecordedDate ?recorded .
  OPTIONAL { ?event gleif-base:hasEffectiveDate ?effective }
  OPTIONAL { ?event gleif-base:hasValidationDocuments ?documents }
  OPTIONAL { ?event gleif-base:hasValidationReference ?reference } }`,
  },
} as const;
export type About = keyof typeof ABOUT;
/** The query of a branch, whole. */
export const aboutSparql = (branch: About, lei: string): string =>
  withPrefixes(ABOUT[branch].sparql(lei));

/**
 * Ties to other entities, up and then down, in the order drawn. A `suffix` is that of
 * lei_relationships; a successor is in a table of its own.
 */
export const TIES = {
  directParent: { label: "Direct parent", suffix: "D", up: true },
  ultimateParent: { label: "Ultimate parent", suffix: "U", up: true },
  headOffice: { label: "Head office", suffix: "I", up: true },
  manager: { label: "Fund manager", suffix: "M", up: true },
  umbrella: { label: "Umbrella fund", suffix: "S", up: true },
  master: { label: "Master fund", suffix: "F", up: true },
  successor: { label: "Replaced by", suffix: "", up: true },
  directChildren: { label: "Direct children", suffix: "D", up: false },
  ultimateChildren: { label: "Ultimate children", suffix: "U", up: false },
  branches: { label: "Branches abroad", suffix: "I", up: false },
  managed: { label: "Funds managed", suffix: "M", up: false },
  subFunds: { label: "Sub-funds", suffix: "S", up: false },
  feeders: { label: "Feeder funds", suffix: "F", up: false },
  replaced: { label: "Took the place of", suffix: "", up: false },
} as const;
export type Tie = keyof typeof TIES;

/** What each suffix is in the graph, and in which colour. `edge` goes from entity to entity. */
const RELATIONSHIPS = {
  D: { type: "gleif-L2:DirectConsolidation", edge: "dd:hasDirectParent", colour: COLOUR.parent },
  U: {
    type: "gleif-L2:UltimateConsolidation",
    edge: "dd:hasUltimateParent",
    colour: COLOUR.parent,
  },
  I: { type: "gleif-L2:InternationalBranchRelationship", edge: "", colour: COLOUR.parent },
  M: { type: "gleif-L2:FundManagementRelationship", edge: "", colour: COLOUR.fund },
  S: { type: "gleif-L2:SubFundRelationship", edge: "", colour: COLOUR.fund },
  F: { type: "gleif-L2:FeederMasterFundRelationship", edge: "", colour: COLOUR.fund },
  "": { type: "", edge: "gleif-base:hasSuccessor", colour: COLOUR.entity },
} as const;
/** The colour of the dots of a tie. */
export const colourOf = (tie: Tie): string => RELATIONSHIPS[TIES[tie].suffix].colour;
/** What a tie's branch is called in the graph: the edge, or the class of the relationship. */
export const predicateOf = (tie: Tie): string => {
  const { edge, type } = RELATIONSHIPS[TIES[tie].suffix];
  return edge === "" ? type : edge;
};

/** The IRI that a name with one of the prefixes stands for. */
function expand(name: string): string {
  const at = name.indexOf(":");
  const found = Object.entries(PREFIXES).find(([prefix]) => prefix === name.slice(0, at));
  if (found === undefined) throw new Error(`${name} has no known prefix`);
  return `${found[1]}${name.slice(at + 1)}`;
}

/** What the line of an entity in a tie's branch states: the tie, and of the entity what is shown. */
export function tieStatements(tie: Tie, lei: string, status: string, there: Related): Statement[] {
  const { suffix, up } = TIES[tie];
  const { type, edge } = RELATIONSHIPS[suffix];
  const [child, parent] = up ? [lei, there.lei] : [there.lei, lei];
  const relationship = `${PREFIXES.relationship}${child}-${parent}-${suffix}`;
  const entity = iriOf(there.lei);
  const record = `${entity}-LEI`;
  return [
    ...(edge === "" ? [] : [{ s: iriOf(child), p: edge, o: iriOf(parent) }]),
    ...(type === ""
      ? []
      : [
          { s: relationship, p: "rdf:type", o: expand(type) },
          { s: relationship, p: "gleif-L2:hasChild", o: iriOf(child) },
          { s: relationship, p: "gleif-L2:hasParent", o: iriOf(parent) },
          { s: relationship, p: "gleif-L2:hasRelationshipStatus", o: status },
        ]),
    ...(there.name === ""
      ? []
      : [
          { s: entity, p: "gleif-L1:hasLegalName", o: there.name },
          { s: record, p: "gleif-L1:identifiesAndRecords", o: entity },
          { s: record, p: "gleif-base:hasRegistrationStatus", o: there.registration },
        ]),
    ...(there.jurisdiction === ""
      ? []
      : [{ s: entity, p: "gleif-base:hasLegalJurisdiction", o: there.jurisdiction }]),
  ];
}

/** The query of a tie's branch: every entity at its other end, with what its line says of it. */
function tieQuery(tie: Tie, lei: string): string {
  const { suffix, up } = TIES[tie];
  const { type, edge } = RELATIONSHIPS[suffix];
  const [here, there] = up
    ? ["gleif-L2:hasChild", "gleif-L2:hasParent"]
    : ["gleif-L2:hasParent", "gleif-L2:hasChild"];
  const joined = up ? `lei:${lei} ${edge} ?entity .` : `?entity ${edge} lei:${lei} .`;
  const entity = `  OPTIONAL {
    ?entity gleif-L1:hasLegalName ?name .
    ?record gleif-L1:identifiesAndRecords ?entity ;
      gleif-base:hasRegistrationStatus ?registration
    OPTIONAL { ?entity gleif-base:hasLegalJurisdiction ?jurisdiction }
  }`;
  // Distinct, as a few entities give the same successor twice.
  if (tie === "successor")
    return `SELECT DISTINCT ?entity ?name ?jurisdiction ?registration ?successorName {
  {
  ${joined}
${entity}
  }
  UNION { lei:${lei} gleif-base:hasSuccessorName ?successorName }
} ORDER BY ?name`;
  if (tie === "replaced")
    return `SELECT DISTINCT ?entity ?name ?jurisdiction ?registration {
  ${joined}
${entity}
} ORDER BY ?name`;
  return `SELECT ?entity ?name ?jurisdiction ?registration ?status {
${edge === "" ? "" : `  ${joined}\n`}  ?tie a ${type} ;
    ${here} lei:${lei} ;
    ${there} ?entity ;
    gleif-L2:hasRelationshipStatus ?status .
${entity}
} ORDER BY ?name`;
}

export const tieSparql = (tie: Tie, lei: string): string => withPrefixes(tieQuery(tie, lei));

/** Codes of registers that stand for none: their entries are not in the graph. */
const NO_REGISTER = "('RA777777', 'RA888888', 'RA999999')";
/** A register entry's IRI, its parts percent-encoded. */
const entryOf = (code: string, id: string): string =>
  `'https://rdf.gleif.org/L1/BID-' || url_encode(${code}) || '-' || url_encode(${id})`;

/**
 * Everything an entity says of itself, as rows of branch, subject, predicate and object, in the
 * order shown: its rows of six tables, found by LEI.
 */
export function aboutSql(lei: string): string {
  const self = `'${iriOf(lei)}'`;
  const fact = (b: About, s: string, p: string, o: string, n: number | string): string =>
    `{'b': '${b}', 's': ${s}, 'p': ${p}, 'o': ${o}, 'n': ${String(n)}}`;
  const each = (b: About, s: string, of: Facts, from = 0): string[] =>
    of.map(([p, o], i) => fact(b, s, `'${p}'`, o, from + i));
  const entry = (s: string, p: string, code: string, id: string, n: number | string): string[] => {
    const known = (o: string): string =>
      `case when ${id} is not null and ${code} not in ${NO_REGISTER} then ${o} end`;
    const iri = entryOf(code, id);
    return [
      fact("registers", s, `'${p}'`, known(iri), n),
      fact("registers", iri, "'gleif-L1:hasEntityID'", known(id), n),
      fact(
        "registers",
        iri,
        "'gleif-L1:hasRegisteredAuthority'",
        known(`'${PREFIXES.authority}' || url_encode(${code})`),
        n,
      ),
    ];
  };
  const kinds = (column: string, of: readonly (readonly [string, string, string?])[]): string =>
    `case ${column} ${of.map(([code, p]) => `when '${code}' then '${p}'`).join(" ")} end`;
  const from = (table: string, rows: readonly string[]): string =>
    `select unnest([${rows.join(",\n  ")}]) as f from ${table} where lei = '${lei}'`;
  const address = `${self} || '-' || address_suffix`;
  const event = `'https://rdf.gleif.org/L1/L${lei}-E' || event_key`;
  const exception = `'${PREFIXES.exception}${lei}-' || exception_suffix`;
  return `select f.b as branch, f.s as s, f.p as p, f.o as o from (
${[
  from(TABLE.entities, [
    fact("names", self, "'gleif-L1:hasLegalName'", "legal_name", 0),
    ...each("entity", self, ENTITY),
    ...each("record", `${self} || '-LEI'`, RECORD),
    ...entry(
      self,
      "gleif-L1:hasRegistrationIdentifier",
      "registration_authority_code",
      "registration_authority_entity_id",
      0,
    ),
    ...entry(
      `${self} || '-LEI'`,
      "gleif-L1:hasValidationIdentifier",
      "validation_authority_code",
      "validation_authority_entity_id",
      1,
    ),
  ]),
  from(TABLE.names, [fact("names", self, kinds("name_type", NAMES), "name", "1 + name_no")]),
  from(TABLE.addresses, [
    fact(
      "addresses",
      self,
      kinds("address_type", ADDRESSES),
      address,
      // As ADDRESSES has them, the legal address first, all before what is stated of each.
      `list_position([${ADDRESSES.map(([type]) => `'${type}'`).join(", ")}], address_type) - ${String(ADDRESSES.length)}`,
    ),
    ...each("addresses", address, ADDRESS, 1),
  ]),
  from(
    OTHER_VALIDATION_AUTHORITIES,
    entry(
      `${self} || '-LEI'`,
      "gleif-L1:hasOtherValidationIdentifier",
      "authority_code",
      "authority_entity_id",
      "2 + authority_no",
    ),
  ),
  from(TABLE.events, [
    // The latest first.
    fact(
      "events",
      self,
      "'gleif-base:hasEvent'",
      event,
      "-epoch(coalesce(effective_date, recorded_at::date))::bigint",
    ),
    ...each("events", event, EVENT, 1),
  ]),
  from(TABLE.exceptions, [
    fact("exceptions", exception, "'rdf:type'", "exception_category_iri", 0),
  ]),
  ...(
    [
      ["gleif-repex:hasExceptionReason", "exception_reason_iris"],
      ["gleif-repex:hasExceptionReference", "exception_references"],
    ] as const
  ).map(
    ([p, list], i) => `select ${fact("exceptions", exception, `'${p}'`, "o", i + 1)} as f
from (select exception_suffix, unnest(${list}) as o from ${TABLE.exceptions} where lei = '${lei}')`,
  ),
].join("\nunion all\n")}
)
where f.o is not null
group by all
order by min(f.n), s, p, o`;
}

/** Read here only, so not among the page's tables: the registers a record was also checked against. */
const OTHER_VALIDATION_AUTHORITIES = "lake.data.gleif.golden_copy.lei_other_validation_authorities";
