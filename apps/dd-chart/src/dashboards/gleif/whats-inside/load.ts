import countsCsv from "./counts.csv?raw";

// How many statements each predicate of the GLEIF graph has. counts.csv holds them, as counted by
// counts.sql: counting them here would mean reading some 50 MB of register numbers alone.

/** The day of the files that counts.csv was counted in; change it with them. */
export const COUNTED = "2026-12-30";

/** A kind of statement: a predicate, or rdf:type with one class. */
export interface Statement {
  readonly kind: string;
  /** The predicate or class as a query writes it: "gleif-L1:hasLegalName". */
  readonly term: string;
  /** What it says, in few enough words to stand beside its bar. */
  readonly name: string;
  /** Times it says who an entity is (Level 1), and who owns whom (Level 2). */
  readonly entity: number;
  readonly owner: number;
  readonly total: number;
}

const NAMES: ReadonlyMap<string, string> = new Map([
  ["dd:conformityFlag", "Conformity flag"],
  ["dd:hasDirectParent", "Direct parent, entity to entity"],
  ["dd:hasUltimateParent", "Ultimate parent, entity to entity"],
  ["gleif-L1:LEI", "The LEI itself"],
  ["gleif-L1:hasAlternativeLanguageHeadquartersAddress", "Headquarters, other language"],
  ["gleif-L1:hasAlternativeLanguageLegalAddress", "Legal address, other language"],
  ["gleif-L1:hasAlternativeLanguageLegalName", "Legal name, other language"],
  ["gleif-L1:hasAutoASCIITransliteratedHeadquartersAddress", "Headquarters, automatic ASCII"],
  ["gleif-L1:hasAutoASCIITransliteratedLegalAddress", "Legal address, automatic ASCII"],
  ["gleif-L1:hasAutoASCIITransliteratedLegalName", "Legal name, automatic ASCII"],
  ["gleif-L1:hasEntityID", "Number in a register"],
  ["gleif-L1:hasGroupedEvent", "Event in a group of events"],
  ["gleif-L1:hasHeadquartersAddress", "Headquarters address"],
  ["gleif-L1:hasLegalAddress", "Legal address"],
  ["gleif-L1:hasLegalEntityEventGroupKind", "Kind of event group"],
  ["gleif-L1:hasLegalForm", "Legal form, as a code"],
  ["gleif-L1:hasLegalFormText", "Legal form, in words"],
  ["gleif-L1:hasLegalName", "Legal name"],
  ["gleif-L1:hasManagingLOU", "Issuer that keeps the record"],
  ["gleif-L1:hasOtherValidationIdentifier", "Further register checked"],
  ["gleif-L1:hasPreferredASCIITransliteratedHeadquartersAddress", "Headquarters, preferred ASCII"],
  ["gleif-L1:hasPreferredASCIITransliteratedLegalAddress", "Legal address, preferred ASCII"],
  ["gleif-L1:hasPreferredASCIITransliteratedLegalName", "Legal name, preferred ASCII"],
  ["gleif-L1:hasPreviousLegalName", "Former legal name"],
  ["gleif-L1:hasRegisteredAuthority", "Register a number is from"],
  ["gleif-L1:hasRegistrationIdentifier", "Entity's register entry"],
  ["gleif-L1:hasTradingOrOperatingName", "Trading name"],
  ["gleif-L1:hasValidationIdentifier", "Register entry checked"],
  ["gleif-L1:hasValidationSources", "How far an LEI was checked"],
  ["gleif-L1:identifiesAndRecords", "Entity an LEI is for"],
  ["gleif-L2:hasAccountingPeriod", "Accounting period"],
  ["gleif-L2:hasAccountingStandard", "Accounting standard"],
  ["gleif-L2:hasChild", "Child in a relationship"],
  ["gleif-L2:hasDocumentFilingPeriod", "Filing period of the accounts"],
  ["gleif-L2:hasParent", "Parent in a relationship"],
  ["gleif-L2:hasRelationshipPeriod", "Period of a relationship"],
  ["gleif-L2:hasRelationshipStatus", "Status of a relationship"],
  ["gleif-L2:hasValidationSources", "How far a tie was checked"],
  ["gleif-base:hasAddressLine1", "Address line 1"],
  ["gleif-base:hasAddressLine2", "Address line 2"],
  ["gleif-base:hasAddressLine3", "Address line 3"],
  ["gleif-base:hasAddressLine4", "Address line 4"],
  ["gleif-base:hasAddressNumber", "Address number"],
  ["gleif-base:hasAddressNumberWithinBuilding", "Number within a building"],
  ["gleif-base:hasCity", "City"],
  ["gleif-base:hasCountry", "Country"],
  ["gleif-base:hasEffectiveDate", "Day an event took effect"],
  ["gleif-base:hasEnd", "End of a period"],
  ["gleif-base:hasEntityCreationDate", "Day an entity was formed"],
  ["gleif-base:hasEntityStatus", "Entity active or not"],
  ["gleif-base:hasEvent", "Event of an entity"],
  ["gleif-base:hasEventKind", "Kind of event"],
  ["gleif-base:hasEventStatus", "Status of an event"],
  ["gleif-base:hasInitialRegistrationDate", "First registered"],
  ["gleif-base:hasLastUpdateDate", "Last updated"],
  ["gleif-base:hasLegalJurisdiction", "Jurisdiction"],
  ["gleif-base:hasMailRouting", "Mail routing"],
  ["gleif-base:hasNextRenewalDate", "Renewal due"],
  ["gleif-base:hasPostalCode", "Postal code"],
  ["gleif-base:hasRecordedDate", "Date an event was recorded"],
  ["gleif-base:hasRegion", "Region"],
  ["gleif-base:hasRegistrationStatus", "Registration status"],
  ["gleif-base:hasStart", "Start of a period"],
  ["gleif-base:hasSuccessor", "Successor with an LEI"],
  ["gleif-base:hasSuccessorName", "Successor, by name only"],
  ["gleif-base:hasValidationDocuments", "Kind of document checked"],
  ["gleif-base:hasValidationReference", "Reference of a document"],
  ["gleif-base:records", "Relationship a record is of"],
  ["gleif-repex:hasExceptionReason", "Reason for naming no parent"],
  ["gleif-repex:hasExceptionReference", "Note on naming no parent"],
  ["gleif-repex:hasReportingEntity", "Entity naming no parent"],
  ["lcc-cr:isSubregionOf", "Country of a region"],
]);

// The most frequent first, as counts.sql orders them.
const STATEMENTS = countsCsv
  .trim()
  .split("\n")
  .slice(1)
  .map((line): Statement => {
    const [kind = "", term = "", level1, level2] = line.split(",");
    const [entity, owner] = [Number(level1), Number(level2)];
    const name = kind === "class" ? "Is of the class" : (NAMES.get(term) ?? term);
    return { kind, term, name, entity, owner, total: entity + owner };
  });
export const PREDICATES = STATEMENTS.filter((s) => s.kind === "predicate");
/** The classes, each with the things rdf:type says are of it. */
export const CLASSES = STATEMENTS.filter((s) => s.kind === "class");

/** From how many statements a predicate is in the first part. */
const LARGE = 1_000_000;
/** The predicates in two parts, each with where its scale ends: on one, the second's would be slivers. */
export const PARTS = [
  {
    title: "Stated a million times or more",
    rows: PREDICATES.filter((p) => p.total >= LARGE),
    end: Math.ceil(Math.max(...PREDICATES.map((p) => p.total)) / LARGE) * LARGE,
  },
  {
    title: "Stated fewer than a million times",
    rows: PREDICATES.filter((p) => p.total < LARGE),
    end: LARGE,
  },
] as const;
