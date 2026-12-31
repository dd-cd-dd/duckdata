"""The nine tables of ``lake.data.gleif.golden_copy``: their columns, their keys, their SQL.

DuckDB takes the source's JSON apart where it lies. A select reads ``lei2``, ``rr`` or ``repex``,
which ``_write`` binds to the current landing of the raw table of that name, and keeps that row's
lineage. A code stays as GLEIF spells it; beside one that GLEIF's ontology has a term for is that
term's IRI, as ``gleif.ttl`` has no way to look one up. Every other IRI is a template over a
key and is not stored.
"""

from collections.abc import Mapping
from typing import Final, Literal, TypedDict

import narwhals as nw
import polars as pl

from dd_clean._lake import Table, columns, landed
from duckdata import LINEAGE
from duckdata.registry import table

type GoldenCopyTable = Literal[
    "lei_entities",
    "lei_addresses",
    "lei_names",
    "lei_events",
    "lei_successors",
    "lei_other_validation_authorities",
    "lei_relationships",
    "lei_relationship_periods",
    "lei_reporting_exceptions",
]

CODES: Final[Mapping[str, Mapping[str, str]]] = {
    "L1/": {
        "GENERAL": "GeneralEntity",
        "FUND": "Fund",
        "SOLE_PROPRIETOR": "SoleProprietor",
        "RESIDENT_GOVERNMENT_ENTITY": "ResidentGovernmentEntity",
        "BRANCH": "Branch",
        "INTERNATIONAL_ORGANIZATION": "InternationalOrganization",
        "CENTRAL_GOVERNMENT": "CentralGovernment",
        "STATE_GOVERNMENT": "StateGovernment",
        "LOCAL_GOVERNMENT": "LocalGovernment",
        "SOCIAL_SECURITY": "SocialSecurity",
    },
    "L2/": {
        "IS_DIRECTLY_CONSOLIDATED_BY": "DirectConsolidation",
        "IS_ULTIMATELY_CONSOLIDATED_BY": "UltimateConsolidation",
        "IS_INTERNATIONAL_BRANCH_OF": "InternationalBranchRelationship",
        "IS_FUND-MANAGED_BY": "FundManagementRelationship",
        "IS_SUBFUND_OF": "SubFundRelationship",
        "IS_FEEDER_TO": "FeederMasterFundRelationship",
    },
    "ReportingException/": {
        "DIRECT_ACCOUNTING_CONSOLIDATION_PARENT": "DirectConsolidationReportingException",
        "ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT": "UltimateConsolidationReportingException",
    },
    "Base/EntityStatus": {
        "ACTIVE": "Active",
        "INACTIVE": "Inactive",
        "NULL": "Null",
    },
    "L1/RegistrationStatus": {
        "ANNULLED": "Annulled",
        "DUPLICATE": "Duplicate",
        "ISSUED": "Issued",
        "LAPSED": "Lapsed",
        "MERGED": "Merged",
        "PENDING_ARCHIVAL": "PendingArchival",
        "PENDING_TRANSFER": "PendingTransfer",
        "RETIRED": "Retired",
    },
    "L1/ValidationSourceKind": {
        "ENTITY_SUPPLIED_ONLY": "EntitySuppliedOnly",
        "FULLY_CORROBORATED": "FullyCorroborated",
        "PARTIALLY_CORROBORATED": "PartiallyCorroborated",
    },
    "Base/ValidationDocumentsKind": {
        "ACCOUNTS_FILING": "AccountsFiling",
        "CONTRACTS": "Contracts",
        "OTHER_OFFICIAL_DOCUMENTS": "OtherOfficialDocuments",
        "REGULATORY_FILING": "RegulatoryFiling",
        "SUPPORTING_DOCUMENTS": "SupportingDocuments",
    },
    "L1/LegalEntityEventKind": {
        "ABSORPTION": "Absorption",
        "ACQUISITION_BRANCH": "AcquisitionBranch",
        "BANKRUPTCY": "Bankruptcy",
        "BREAKUP": "Breakup",
        "CHANGE_HQ_ADDRESS": "ChangeHQAddress",
        "CHANGE_LEGAL_ADDRESS": "ChangeLegalAddress",
        "CHANGE_LEGAL_FORM": "ChangeLegalForm",
        "CHANGE_LEGAL_NAME": "ChangeLegalName",
        "CHANGE_OTHER_NAMES": "ChangeOtherNames",
        "DEMERGER": "Demerger",
        "DISSOLUTION": "Dissolution",
        "INSOLVENCY": "Insolvency",
        "LIQUIDATION": "Liquidation",
        "MERGERS_AND_ACQUISITIONS": "MergersAndAcquisitions",
        "SPINOFF": "Spinoff",
        "TRANSFORMATION_BRANCH_TO_SUBSIDIARY": "TransformationBranchToSubsidiary",
        "TRANSFORMATION_SUBSIDIARY_TO_BRANCH": "TransformationSubsidiaryToBranch",
        "TRANSFORMATION_UMBRELLA_TO_STANDALONE": "TransformationUmbrellaToStandalone",
        "VOLUNTARY_ARRANGEMENT": "VoluntaryArrangement",
    },
    "L1/LegalEntityEventStatus": {
        "COMPLETED": "Completed",
        "IN_PROGRESS": "InProgress",
        "WITHDRAWN_CANCELLED": "WithdrawnCancelled",
    },
    "L1/LegalEntityEventGroupKind": {
        "CHANGE_LEGAL_FORM_AND_NAME": "ChangeLegalFormAndName",
        "COMPLEX_CHANGE_LEGAL_FORM": "ComplexChangeLegalForm",
        "REVERSE_TAKEOVER": "ReverseTakeover",
    },
    "L2/RelationshipStatus": {
        "ACTIVE": "Active",
        "INACTIVE": "Inactive",
        "NULL": "Null",
    },
    "L2/RegistrationStatus": {
        "ANNULLED": "Annulled",
        "DUPLICATE": "Duplicate",
        "LAPSED": "Lapsed",
        "PENDING_ARCHIVAL": "PendingArchival",
        "PENDING_TRANSFER": "PendingTransfer",
        "PUBLISHED": "Published",
        "RETIRED": "Retired",
    },
    "L2/AccountingStandard": {
        "GOVERNMENT_ACCOUNTING_STANDARD": "GovernmentAccountingStandard",
        "IFRS": "IFRS",
        "OTHER_ACCOUNTING_STANDARD": "OtherAccountingStandard",
        "US_GAAP": "USGAAP",
    },
    "ReportingException/ExceptionReasonKind": {
        "BINDING_LEGAL_COMMITMENTS": "BindingLegalCommitments",
        "CONSENT_NOT_OBTAINED": "ConsentNotObtained",
        "DETRIMENT_NOT_EXCLUDED": "DetrimentNotExcluded",
        "DISCLOSURE_DETRIMENTAL": "DisclosureDetrimental",
        "LEGAL_OBSTACLES": "LegalObstacles",
        "NATURAL_PERSONS": "NaturalPersons",
        "NON_CONSOLIDATING": "NonConsolidating",
        "NON_PUBLIC": "NonPublic",
        "NO_KNOWN_PERSON": "NoKnownPerson",
        "NO_LEI": "NoLEI",
    },
}
"""Of each part of GLEIF's ontology (v1.1), by the start of its IRIs after ``ontology/``: the codes
and the end of each one's IRI. They cannot be spelled from the code (``NO_LEI`` is ``NoLEI``)."""


class LeiEntities(TypedDict, closed=True):
    """The columns of ``lake.data.gleif.golden_copy.lei_entities``."""

    lei: nw.String
    legal_name: nw.String
    legal_name_language: nw.String
    entity_category: nw.String
    entity_category_iri: nw.String
    entity_sub_category: nw.String
    entity_sub_category_iri: nw.String
    legal_jurisdiction: nw.String
    legal_jurisdiction_country: nw.String
    legal_jurisdiction_iri: nw.String
    legal_form_code: nw.String
    legal_form_iri: nw.String
    legal_form_text: nw.String
    entity_status: nw.String
    entity_status_iri: nw.String
    entity_creation_date: nw.Date
    registration_authority_code: nw.String
    registration_authority_other: nw.String
    registration_authority_entity_id: nw.String
    initial_registration_at: nw.Datetime
    last_update_at: nw.Datetime
    next_renewal_at: nw.Datetime
    registration_status: nw.String
    registration_status_iri: nw.String
    managing_lou_lei: nw.String
    validation_sources: nw.String
    validation_sources_iri: nw.String
    validation_authority_code: nw.String
    validation_authority_other: nw.String
    validation_authority_entity_id: nw.String
    conformity_flag: nw.String
    spanish_cif: nw.String
    french_siren: nw.String
    french_legal_category_code: nw.String
    nace_class_code: nw.String
    french_naf_code: nw.String
    french_fund_number: nw.String
    french_fund_manager_siren: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class LeiAddresses(TypedDict, closed=True):
    """The columns of ``lake.data.gleif.golden_copy.lei_addresses``."""

    lei: nw.String
    address_type: nw.String
    address_suffix: nw.String
    address_language: nw.String
    address_line_1: nw.String
    address_line_2: nw.String
    address_line_3: nw.String
    address_line_4: nw.String
    address_number: nw.String
    address_number_within_building: nw.String
    mail_routing: nw.String
    city: nw.String
    region_code: nw.String
    country_code: nw.String
    postal_code: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class LeiNames(TypedDict, closed=True):
    """The columns of ``lake.data.gleif.golden_copy.lei_names``."""

    lei: nw.String
    name_type: nw.String
    name_no: nw.Int64
    name: nw.String
    name_language: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class LeiEvents(TypedDict, closed=True):
    """The columns of ``lake.data.gleif.golden_copy.lei_events``."""

    lei: nw.String
    event_key: nw.String
    event_type: nw.String
    event_type_iri: nw.String
    event_status: nw.String
    event_status_iri: nw.String
    effective_date: nw.Date
    recorded_at: nw.Datetime
    validation_documents: nw.String
    validation_documents_iri: nw.String
    validation_reference: nw.String
    group_type: nw.String
    group_type_iri: nw.String
    group_id: nw.String
    group_sequence_no: nw.Int64
    affected_field_xpaths: nw.List
    affected_field_values: nw.List
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class LeiSuccessors(TypedDict, closed=True):
    """The columns of ``lake.data.gleif.golden_copy.lei_successors``."""

    lei: nw.String
    successor_no: nw.Int64
    successor_lei: nw.String
    successor_name: nw.String
    successor_name_language: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class LeiOtherValidationAuthorities(TypedDict, closed=True):
    """The columns of ``lake.data.gleif.golden_copy.lei_other_validation_authorities``."""

    lei: nw.String
    authority_no: nw.Int64
    authority_code: nw.String
    authority_other: nw.String
    authority_entity_id: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class LeiRelationships(TypedDict, closed=True):
    """The columns of ``lake.data.gleif.golden_copy.lei_relationships``."""

    child_lei: nw.String
    parent_lei: nw.String
    relationship_type: nw.String
    relationship_suffix: nw.String
    relationship_type_iri: nw.String
    relationship_status: nw.String
    relationship_status_iri: nw.String
    accounting_standards: nw.List
    accounting_standard_iris: nw.List
    measurement_method: nw.String
    quantifier_amount: nw.Float64
    quantifier_units: nw.String
    initial_registration_at: nw.Datetime
    last_update_at: nw.Datetime
    next_renewal_at: nw.Datetime
    registration_status: nw.String
    registration_status_iri: nw.String
    managing_lou_lei: nw.String
    validation_sources: nw.String
    validation_sources_iri: nw.String
    validation_documents: nw.String
    validation_documents_iri: nw.String
    validation_reference: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class LeiRelationshipPeriods(TypedDict, closed=True):
    """The columns of ``lake.data.gleif.golden_copy.lei_relationship_periods``."""

    child_lei: nw.String
    parent_lei: nw.String
    relationship_type: nw.String
    relationship_suffix: nw.String
    period_type: nw.String
    period_no: nw.Int64
    start_date: nw.Date
    end_date: nw.Date
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class LeiReportingExceptions(TypedDict, closed=True):
    """The columns of ``lake.data.gleif.golden_copy.lei_reporting_exceptions``."""

    lei: nw.String
    exception_category: nw.String
    exception_suffix: nw.String
    exception_category_iri: nw.String
    exception_reasons: nw.List
    exception_reason_iris: nw.List
    exception_references: nw.List
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type RawTable = Literal["lei2", "rr", "repex"]
_MEMBERS: Final[Mapping[RawTable, tuple[str, ...]]] = {
    "lei2": ("lei", "entity", "registration", "extension"),
    "rr": ("relationship", "registration"),
    "repex": (
        "lei",
        "exceptioncategory",
        "exceptionreason",
        "exceptionreference",
        "extension",
    ),
}
RAW: Final[Mapping[RawTable, Table]] = {
    name: landed(
        table("raw", "gleif.golden_copy", name), pl.Schema(dict.fromkeys(members, pl.String()))
    )
    for name, members in _MEMBERS.items()
}
"""JSON columns count as text here, which is how polars gets them."""
_AT: Final = nw.Datetime("us", "UTC")
_TEXTS: Final = nw.List(nw.String())
TABLES: Final[Mapping[GoldenCopyTable, Table]] = {
    "lei_entities": Table(
        table("data", "gleif.golden_copy", "lei_entities"),
        columns(LeiEntities, initial_registration_at=_AT, last_update_at=_AT, next_renewal_at=_AT),
        ("lei",),
    ),
    "lei_addresses": Table(
        table("data", "gleif.golden_copy", "lei_addresses"),
        columns(LeiAddresses),
        ("lei", "address_suffix"),
    ),
    "lei_names": Table(
        table("data", "gleif.golden_copy", "lei_names"),
        columns(LeiNames),
        ("lei", "name_type", "name_no"),
    ),
    "lei_events": Table(
        table("data", "gleif.golden_copy", "lei_events"),
        columns(
            LeiEvents,
            recorded_at=_AT,
            affected_field_xpaths=_TEXTS,
            affected_field_values=_TEXTS,
        ),
        ("lei", "event_key"),
    ),
    "lei_successors": Table(
        table("data", "gleif.golden_copy", "lei_successors"),
        columns(LeiSuccessors),
        ("lei", "successor_no"),
    ),
    "lei_other_validation_authorities": Table(
        table("data", "gleif.golden_copy", "lei_other_validation_authorities"),
        columns(LeiOtherValidationAuthorities),
        ("lei", "authority_no"),
    ),
    "lei_relationships": Table(
        table("data", "gleif.golden_copy", "lei_relationships"),
        columns(
            LeiRelationships,
            initial_registration_at=_AT,
            last_update_at=_AT,
            next_renewal_at=_AT,
            accounting_standards=_TEXTS,
            accounting_standard_iris=_TEXTS,
        ),
        ("child_lei", "parent_lei", "relationship_suffix"),
    ),
    "lei_relationship_periods": Table(
        table("data", "gleif.golden_copy", "lei_relationship_periods"),
        columns(LeiRelationshipPeriods),
        ("child_lei", "parent_lei", "relationship_suffix", "period_type", "period_no"),
    ),
    "lei_reporting_exceptions": Table(
        table("data", "gleif.golden_copy", "lei_reporting_exceptions"),
        columns(
            LeiReportingExceptions,
            exception_reasons=_TEXTS,
            exception_reason_iris=_TEXTS,
            exception_references=_TEXTS,
        ),
        ("lei", "exception_suffix"),
    ),
}
"""Which columns may be null is the migration's to say (``not null``), and DuckLake enforces it."""


def _one_of(code: str, meanings: Mapping[str, str]) -> str:
    """SQL for what the code in ``code`` stands for; a code not listed stops the build by name."""
    return (
        f"case {code} "
        + " ".join(f"when '{key}' then '{meaning}'" for key, meaning in meanings.items())
        + f" else error('GLEIF code not in _tables.py: ' || {code}) end"
    )


def _iri(code: str, part: str) -> str:
    """SQL for the IRI of the code in ``code``, of the code list ``part`` of ``CODES``."""
    return _one_of(
        code, {c: f"https://www.gleif.org/ontology/{part}{end}" for c, end in CODES[part].items()}
    )


def _items(column: str, path: str) -> str:
    """SQL for the list of what is at the JSON ``path`` of ``column``, null where nothing is.

    GLEIF sends one item alone or an array of them, mostly in a wrapper that holds nothing else. A
    wrapper without them, or anything but an object or an array, stops the build: read as no items,
    it would empty a column or a table in silence.
    """
    wrapper: str = path.rpartition(".")[0]
    sent: str = path if wrapper in ("", "$") else wrapper
    return (
        f"case when json_type({column}, '{path}') = 'ARRAY' then json_extract({column}, "
        f"'{path}[*]') when json_type({column}, '{path}') = 'OBJECT' then "
        f"[json_extract({column}, '{path}')] when json_type({column}, '{sent}') is not null then "
        f"error('GLEIF sent {path} in a form not in _tables.py: ' || "
        f"left(json_extract({column}, '{sent}')::varchar, 200)) end"
    )


def _day(stamp: str) -> str:
    """SQL for the day meant by the stamp in ``stamp``: the one written, or the next.

    An issuer sends a day as its midnight, often moved into another zone: 18:30Z is midnight in
    India. So late in the day written, and at a midnight of a zone farther east, it is the next.
    """
    return (
        f"left({stamp}, 10)::date + if(substr({stamp}, 12, 5) >= '15:00' and "
        f"strftime(({stamp})::timestamptz at time zone 'UTC', '%H:%M') in ('15:00', '16:00', "
        "'18:30', '20:00', '21:00', '22:00', '23:00'), 1, 0)"
    )


_LINEAGE: Final = ", ".join(LINEAGE)
_AUTHORITIES: Final = "OtherValidationAuthorities.OtherValidationAuthority"
_ASCII_ADDRESSES: Final = "TransliteratedOtherAddresses.TransliteratedOtherAddress"
_ASCII_NAMES: Final = "TransliteratedOtherEntityNames.TransliteratedOtherEntityName"
_QUALIFIERS: Final = "RelationshipQualifiers.RelationshipQualifier"
_QUANTIFIERS: Final = "RelationshipQuantifiers.RelationshipQuantifier"
_NO_ID: Final = r"^n[/.]a\.?$"
"""What issuers type for no id in a register, in either case; GLEIF's own RDF leaves it out."""
_SUFFIXES: Final[Mapping[str, str]] = {
    "IS_DIRECTLY_CONSOLIDATED_BY": "D",
    "IS_ULTIMATELY_CONSOLIDATED_BY": "U",
    "IS_INTERNATIONAL_BRANCH_OF": "I",
    "IS_FUND-MANAGED_BY": "M",
    "IS_SUBFUND_OF": "S",
    "IS_FEEDER_TO": "F",
    "DIRECT_ACCOUNTING_CONSOLIDATION_PARENT": "D",
    "ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT": "U",
    "LEGAL_ADDRESS": "LAL",
    "HEADQUARTERS_ADDRESS": "HQL",
    "ALTERNATIVE_LANGUAGE_LEGAL_ADDRESS": "LAA",
    "ALTERNATIVE_LANGUAGE_HEADQUARTERS_ADDRESS": "HQA",
    "PREFERRED_ASCII_TRANSLITERATED_LEGAL_ADDRESS": "LAT",
    "AUTO_ASCII_TRANSLITERATED_LEGAL_ADDRESS": "LAT",
    "PREFERRED_ASCII_TRANSLITERATED_HEADQUARTERS_ADDRESS": "HQT",
    "AUTO_ASCII_TRANSLITERATED_HEADQUARTERS_ADDRESS": "HQT",
}
"""How GLEIF's own IRIs end, by the type of relationship, exception or address."""

SELECTS: Final[Mapping[GoldenCopyTable, str]] = {
    "lei_entities": f"""
        select lei,
            entity->>'/LegalName/$' as legal_name,
            entity->>'/LegalName/@xml:lang' as legal_name_language,
            entity->>'/EntityCategory/$' as entity_category,
            {_iri("entity_category", "L1/")} as entity_category_iri,
            entity->>'/EntitySubCategory/$' as entity_sub_category,
            {_iri("entity_sub_category", "L1/")} as entity_sub_category_iri,
            entity->>'/LegalJurisdiction/$' as legal_jurisdiction,
            left(legal_jurisdiction, 2) as legal_jurisdiction_country,
            'https://www.omg.org/spec/LCC/Countries/' || if(contains(legal_jurisdiction, '-'),
                'ISO3166-2-SubdivisionCodes-Adjunct/', 'ISO3166-1-CountryCodes-Adjunct/')
                || legal_jurisdiction as legal_jurisdiction_iri,
            entity->>'/LegalForm/EntityLegalFormCode/$' as legal_form_code,
            if(legal_form_code in ('8888', '9999'), null,
                'https://rdf.gleif.org/EntityLegalForm/ELF-' || legal_form_code) as legal_form_iri,
            entity->>'/LegalForm/OtherLegalForm/$' as legal_form_text,
            entity->>'/EntityStatus/$' as entity_status,
            {_iri("entity_status", "Base/EntityStatus")} as entity_status_iri,
            {_day("entity->>'/EntityCreationDate/$'")} as entity_creation_date,
            entity->>'/RegistrationAuthority/RegistrationAuthorityID/$'
                as registration_authority_code,
            entity->>'/RegistrationAuthority/OtherRegistrationAuthorityID/$'
                as registration_authority_other,
            entity->>'/RegistrationAuthority/RegistrationAuthorityEntityID/$' as ra_id,
            if(regexp_matches(ra_id, '{_NO_ID}', 'i'), null, ra_id)
                as registration_authority_entity_id,
            (registration->>'/InitialRegistrationDate/$')::timestamptz as initial_registration_at,
            (registration->>'/LastUpdateDate/$')::timestamptz as last_update_at,
            (registration->>'/NextRenewalDate/$')::timestamptz as next_renewal_at,
            registration->>'/RegistrationStatus/$' as registration_status,
            {_iri("registration_status", "L1/RegistrationStatus")} as registration_status_iri,
            registration->>'/ManagingLOU/$' as managing_lou_lei,
            registration->>'/ValidationSources/$' as validation_sources,
            {_iri("validation_sources", "L1/ValidationSourceKind")} as validation_sources_iri,
            registration->>'/ValidationAuthority/ValidationAuthorityID/$'
                as validation_authority_code,
            registration->>'/ValidationAuthority/OtherValidationAuthorityID/$'
                as validation_authority_other,
            registration->>'/ValidationAuthority/ValidationAuthorityEntityID/$' as va_id,
            if(regexp_matches(va_id, '{_NO_ID}', 'i'), null, va_id)
                as validation_authority_entity_id,
            extension->>'/gleif:conformity/gleif:conformityflag/$' as conformity_flag,
            extension->>'/ext:CIF/$' as spanish_cif,
            extension->>'/leifr:SIREN/$' as french_siren,
            extension->>'/leifr:LegalFormCodification/$' as french_legal_category_code,
            extension->>'/leifr:EconomicActivity/leifr:NACEClassCode/$' as nace_class_code,
            extension->>'/leifr:EconomicActivity/leifr:SousClasseNAF/$' as french_naf_code,
            extension->>'/leifr:FundNumber/$' as french_fund_number,
            extension->>'/leifr:FundManagerBusinessRegisterID/$' as french_fund_manager_siren,
            {_LINEAGE}
        from lei2""",  # noqa: S608
    "lei_addresses": f"""
        select lei, coalesce(place, item->>'/@type') as address_type,
            {_one_of("address_type", _SUFFIXES)} as address_suffix,
            item->>'/@xml:lang' as address_language,
            item->>'/FirstAddressLine/$' as address_line_1,
            lines[1]->>'/$' as address_line_2,
            lines[2]->>'/$' as address_line_3,
            lines[3]->>'/$' as address_line_4,
            item->>'/AddressNumber/$' as address_number,
            item->>'/AddressNumberWithinBuilding/$' as address_number_within_building,
            item->>'/MailRouting/$' as mail_routing,
            item->>'/City/$' as city,
            item->>'/Region/$' as region_code,
            item->>'/Country/$' as country_code,
            item->>'/PostalCode/$' as postal_code,
            {_LINEAGE}
        from (
            select *, {_items("item", "$.AdditionalAddressLine")} as lines
            from (
                select lei, 'LEGAL_ADDRESS' as place, entity->'/LegalAddress' as item, {_LINEAGE}
                from lei2
                union all
                select lei, 'HEADQUARTERS_ADDRESS', entity->'/HeadquartersAddress', {_LINEAGE}
                from lei2
                union all
                select lei, null, unnest({_items("entity", "$.OtherAddresses.OtherAddress")}),
                    {_LINEAGE}
                from lei2
                union all
                select lei, null, unnest({_items("entity", f"$.{_ASCII_ADDRESSES}")}), {_LINEAGE}
                from lei2
            )
        )""",  # noqa: S608
    "lei_names": f"""
        select lei, item->>'/@type' as name_type,
            item->>'/$' as name, item->>'/@xml:lang' as name_language,
            row_number() over (partition by lei, name_type order by name, name_language) as name_no,
            {_LINEAGE}
        from (
            select lei, unnest({_items("entity", "$.OtherEntityNames.OtherEntityName")}) as item,
                {_LINEAGE}
            from lei2
            union all
            select lei, unnest({_items("entity", f"$.{_ASCII_NAMES}")}), {_LINEAGE} from lei2
        )""",  # noqa: S608
    "lei_events": f"""
        select lei, md5(event_type || recorded)
                || if(repeat = 1, '', '-' || repeat) as event_key,
            event_type, {_iri("event_type", "L1/LegalEntityEventKind")} as event_type_iri,
            item->>'/@event_status' as event_status,
            {_iri("event_status", "L1/LegalEntityEventStatus")} as event_status_iri,
            {_day("item->>'/LegalEntityEventEffectiveDate/$'")} as effective_date,
            recorded::timestamptz as recorded_at,
            item->>'/ValidationDocuments/$' as validation_documents,
            {_iri("validation_documents", "Base/ValidationDocumentsKind")}
                as validation_documents_iri,
            item->>'/ValidationReference/$' as validation_reference,
            item->>'/@group_type' as group_type,
            if(group_type = 'STANDALONE', null,
                {_iri("group_type", "L1/LegalEntityEventGroupKind")}) as group_type_iri,
            item->>'/@group_id' as group_id,
            (item->>'/@group_sequence_no')::bigint as group_sequence_no,
            list_transform(fields, lambda f: f->>'/@field_xpath') as affected_field_xpaths,
            list_transform(fields, lambda f: f->>'/$') as affected_field_values,
            {_LINEAGE}
        from (
            select lei, item, item->>'/LegalEntityEventType/$' as event_type,
                item->>'/LegalEntityEventRecordedDate/$' as recorded,
                row_number() over (partition by lei, event_type, recorded order by item::varchar)
                    as repeat,
                coalesce({_items("item", "$.AffectedFields.AffectedField")}, []) as fields,
                {_LINEAGE}
            from (
                select lei,
                    unnest({_items("entity", "$.LegalEntityEvents.LegalEntityEvent")}) as item,
                    {_LINEAGE}
                from lei2
            )
        )""",  # noqa: S608
    "lei_successors": f"""
        select lei, row_number() over (partition by lei order by item::varchar) as successor_no,
            item->>'/SuccessorLEI/$' as successor_lei,
            item->>'/SuccessorEntityName/$' as successor_name,
            item->>'/SuccessorEntityName/@xml:lang' as successor_name_language, {_LINEAGE}
        from (
            select lei, unnest({_items("entity", "$.SuccessorEntity")}) as item, {_LINEAGE}
            from lei2
        )""",  # noqa: S608
    "lei_other_validation_authorities": f"""
        select lei, row_number() over (partition by lei order by item::varchar) as authority_no,
            item->>'/ValidationAuthorityID/$' as authority_code,
            item->>'/OtherValidationAuthorityID/$' as authority_other,
            item->>'/ValidationAuthorityEntityID/$' as va_id,
            if(regexp_matches(va_id, '{_NO_ID}', 'i'), null, va_id) as authority_entity_id,
            {_LINEAGE}
        from (
            select lei, unnest({_items("registration", f"$.{_AUTHORITIES}")}) as item,
                {_LINEAGE}
            from lei2
        )""",  # noqa: S608
    "lei_relationships": f"""
        select relationship->>'/StartNode/NodeID/$' as child_lei,
            relationship->>'/EndNode/NodeID/$' as parent_lei,
            relationship->>'/RelationshipType/$' as relationship_type,
            {_one_of("relationship_type", _SUFFIXES)} as relationship_suffix,
            {_iri("relationship_type", "L2/")} as relationship_type_iri,
            relationship->>'/RelationshipStatus/$' as relationship_status,
            {_iri("relationship_status", "L2/RelationshipStatus")} as relationship_status_iri,
            list_filter(list_transform(qualifiers, lambda q: q->>'/QualifierCategory/$'),
                lambda s: s is not null) as accounting_standards,
            list_transform(accounting_standards,
                lambda s: {_iri("s", "L2/AccountingStandard")}) as accounting_standard_iris,
            quantifiers[1] as quantifier,
            quantifier->>'/MeasurementMethod/$' as measurement_method,
            (quantifier->>'/QuantifierAmount/$')::double as quantifier_amount,
            quantifier->>'/QuantifierUnits/$' as quantifier_units,
            (registration->>'/InitialRegistrationDate/$')::timestamptz as initial_registration_at,
            (registration->>'/LastUpdateDate/$')::timestamptz as last_update_at,
            (registration->>'/NextRenewalDate/$')::timestamptz as next_renewal_at,
            registration->>'/RegistrationStatus/$' as registration_status,
            {_iri("registration_status", "L2/RegistrationStatus")} as registration_status_iri,
            registration->>'/ManagingLOU/$' as managing_lou_lei,
            registration->>'/ValidationSources/$' as validation_sources,
            {_iri("validation_sources", "L1/ValidationSourceKind")} as validation_sources_iri,
            registration->>'/ValidationDocuments/$' as validation_documents,
            {_iri("validation_documents", "Base/ValidationDocumentsKind")}
                as validation_documents_iri,
            registration->>'/ValidationReference/$' as validation_reference,
            {_LINEAGE}
        from (
            select *,
                coalesce({_items("relationship", f"$.{_QUALIFIERS}")}, []) as qualifiers,
                {_items("relationship", f"$.{_QUANTIFIERS}")} as quantifiers
            from rr
        )""",  # noqa: S608
    "lei_relationship_periods": f"""
        select child_lei, parent_lei, relationship_type,
            {_one_of("relationship_type", _SUFFIXES)} as relationship_suffix,
            item->>'/PeriodType/$' as period_type,
            row_number() over (
                partition by child_lei, parent_lei, relationship_type, period_type
                order by item::varchar
            ) as period_no,
            {_day("item->>'/StartDate/$'")} as start_date,
            {_day("item->>'/EndDate/$'")} as end_date,
            {_LINEAGE}
        from (
            select relationship->>'/StartNode/NodeID/$' as child_lei,
                relationship->>'/EndNode/NodeID/$' as parent_lei,
                relationship->>'/RelationshipType/$' as relationship_type,
                unnest({_items("relationship", "$.RelationshipPeriods.RelationshipPeriod")})
                    as item,
                {_LINEAGE}
            from rr
        )""",  # noqa: S608
    "lei_reporting_exceptions": f"""
        select lei, exceptioncategory as exception_category,
            {_one_of("exception_category", _SUFFIXES)} as exception_suffix,
            {_iri("exception_category", "ReportingException/")} as exception_category_iri,
            list_transform(reasons, lambda r: r->>'/$') as exception_reasons,
            list_transform(exception_reasons,
                lambda r: {_iri("r", "ReportingException/ExceptionReasonKind")})
                as exception_reason_iris,
            list_transform(refs, lambda r: r->>'/$') as exception_references,
            {_LINEAGE}
        from (
            select *, {_items("exceptionreason", "$")} as reasons,
                coalesce({_items("exceptionreference", "$")}, []) as refs
            from repex
        )""",  # noqa: S608
}
"""Each selects its table's columns by name, a few helpers (``va_id``) besides."""
