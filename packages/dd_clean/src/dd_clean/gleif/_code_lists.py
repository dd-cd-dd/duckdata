"""The tables of ``lake.data.gleif.code_lists``: what the codes of ``golden_copy`` stand for.

Each list is built from its current landing, on its own: one that fails keeps its previous rows and
holds back no other. The issuers are two tables, replaced together. Where a code has several names,
``name_no = 1`` is one row per code: the English name, else the one GLEIF lists first.
See ``docs/knowledge-base/gleif/code_lists/clean_tables.md``.
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple, get_args

import duckdb
import narwhals as nw
from loguru import logger

from dd_clean._lake import LINEAGE_COLUMNS, Table, landed, verified
from dd_clean._polars import snapshot
from dd_clean.gleif._write import stage, swap
from dd_flock.staging import transaction
from dd_scrape.gleif.code_lists import SCHEMAS, CodeList, named
from duckdata import LINEAGE, current
from duckdata.registry import table

type CodeListName = Literal[
    "code_lists.legal_forms",
    "code_lists.roles",
    "code_lists.registration_authorities",
    "code_lists.jurisdictions",
    "code_lists.regions",
    "code_lists.countries",
    "code_lists.issuers",
]

CODE_LISTS: Final[tuple[CodeListName, ...]] = get_args(CodeListName.__value__)
"""In the order they are built: ``roles`` is compared with ``legal_forms``."""


class Build(NamedTuple):
    """How a table is made."""

    source: CodeList
    """The raw list, whose current landing ``select`` reads as ``landing``."""
    key: tuple[str, ...]
    """What no two rows share. Where names are numbered, the names themselves: a number is unique
    by construction."""
    columns: Mapping[str, nw.dtypes.DType]
    """Before the lineage."""
    select: str
    """With ``tidy``: text without its outer spaces, null where that leaves none."""


_TEXT: Final = nw.String()
_TEXTS: Final = nw.List(nw.String())
_CARRIED: Final = ", ".join(LINEAGE)
_NAMED: Final[Mapping[str, nw.dtypes.DType]] = {
    "name_no": nw.Int64(),
    "name": _TEXT,
    "transliterated_name": _TEXT,
    "language_code": _TEXT,
    "abbreviations": _TEXT,
    "transliterated_abbreviations": _TEXT,
}
_FORMED: Final[Mapping[str, nw.dtypes.DType]] = {
    "country_code": _TEXT,
    "country": _TEXT,
    "region_code": _TEXT,
    "jurisdiction": _TEXT,
    "status": _TEXT,
    "created_date": nw.Date(),
}


def _shared(code: str, name: str, status: str) -> str:
    """The columns the lists of legal forms and of roles share: ``_NAMED``, then ``_FORMED``."""
    return f"""
        row_number() over (partition by {code} order by language_code <> 'en', row_no) as name_no,
        tidy({name}) as name,
        tidy(transliterated_name) as transliterated_name,
        tidy(language_code) as language_code,
        tidy(abbreviations_local_language) as abbreviations,
        tidy(abbreviations_transliterated) as transliterated_abbreviations,
        tidy(country_code) as country_code,
        tidy(country_of_formation) as country,
        tidy(country_sub_division_code) as region_code,
        tidy(jurisdiction_of_formation) as jurisdiction,
        case when {status} in ('ACTV', 'INAC') then {status}
            else error('GLEIF status not in _code_lists.py: ' || {status}) end as status,
        date_created::date as created_date"""


BUILDS: Final[Mapping[str, Build]] = {
    "legal_forms": Build(
        "legal_forms",
        ("legal_form_code", "language_code", "name"),
        {
            "legal_form_code": _TEXT,
            **_NAMED,
            **_FORMED,
            "modification": _TEXT,
            "modified_date": nw.Date(),
            "reason": _TEXT,
            "list_version": _TEXT,
        },
        f"""
        select elf_code as legal_form_code, {_shared("elf_code", "local_name", "elf_status")},
            tidy(modification) as modification,
            tidy(modification_date)::date as modified_date,
            tidy(reason) as reason,
            version as list_version, {_CARRIED}
        from landing""",  # noqa: S608
    ),
    "roles": Build(
        "roles",
        ("role_code", "language_code", "name"),
        {
            "role_code": _TEXT,
            **_NAMED,
            "legal_form_code": _TEXT,
            "legal_form_name": _TEXT,
            **_FORMED,
            "legislation": _TEXT,
            "list_version": _TEXT,
        },
        f"""
        select oor_code as role_code,
            {_shared("oor_code", "official_organizational_role", "oor_status")},
            tidy(elf_code) as legal_form_code,
            tidy(elf_local_name) as legal_form_name,
            tidy(applicable_legislation_regulation) as legislation,
            version as list_version, {_CARRIED}
        from landing""",  # noqa: S608
    ),
    "registration_authorities": Build(
        "registration_authorities",
        ("registration_authority_code",),
        {
            "registration_authority_code": _TEXT,
            "name": _TEXT,
            "register_name": _TEXT,
            "register_local_name": _TEXT,
            "organisation_name": _TEXT,
            "organisation_local_name": _TEXT,
            "website": _TEXT,
            "country_codes": _TEXTS,
            "countries": _TEXTS,
            "jurisdictions": _TEXTS,
            "comments": _TEXTS,
            "list_version": _TEXT,
        },
        # a code is sent once per country: were its register not the same in all, unique_key fails
        f"""
        select registration_authority_code,
            coalesce(register_name, register_local_name, organisation_name, organisation_local_name)
                as name,
            register_name, register_local_name, organisation_name, organisation_local_name, website,
            coalesce(list(country_code order by row_no) filter (country_code is not null), [])
                as country_codes,
            coalesce(list(country order by row_no) filter (country is not null), []) as countries,
            coalesce(list(jurisdiction order by row_no) filter (jurisdiction is not null), [])
                as jurisdictions,
            coalesce(list_sort(list(distinct comments) filter (comments is not null)), [])
                as comments,
            list_version, {_CARRIED}
        from (
            select row_no, registration_authority_code,
                tidy(register_international_name) as register_name,
                tidy(register_local_name) as register_local_name,
                tidy(organisation_international_name) as organisation_name,
                tidy(organisation_local_name) as organisation_local_name,
                tidy(website) as website, tidy(country_code) as country_code,
                tidy(country) as country, tidy(jurisdiction) as jurisdiction,
                tidy(comments) as comments, version as list_version, {_CARRIED}
            from landing
        )
        group by all""",  # noqa: S608
    ),
    "jurisdictions": Build(
        "jurisdictions",
        ("jurisdiction_code",),
        {
            "jurisdiction_code": _TEXT,
            "name": _TEXT,
            "country_code": _TEXT,
            "jurisdiction_type": _TEXT,
            "list_version": _TEXT,
        },
        f"""
        select code as jurisdiction_code, tidy(jurisdiction) as name,
            left(code, 2) as country_code, type as jurisdiction_type,
            version as list_version, {_CARRIED}
        from landing""",  # noqa: S608
    ),
    "regions": Build(
        "regions",
        ("region_code", "language_code", "name"),
        {
            "region_code": _TEXT,
            "name_no": nw.Int64(),
            "name": _TEXT,
            "language_code": _TEXT,
            "country_code": _TEXT,
        },
        # grouped, as the API sends some names twice in one list
        f"""
        select region_code,
            row_number() over (
                partition by region_code order by language_code is distinct from 'en', min(place)
            ) as name_no,
            name, language_code, left(region_code, 2) as country_code, {_CARRIED}
        from (
            select region_code, tidy(sent.name) as name, tidy(sent.language) as language_code,
                place, {_CARRIED}
            from (
                select code as region_code, {_CARRIED}, generate_subscripts(sents, 1) as place,
                    unnest(sents) as sent
                from (
                    select *, from_json(names, '[{{"language": "VARCHAR", "name": "VARCHAR"}}]')
                        as sents
                    from landing
                )
            )
        )
        group by region_code, name, language_code, {_CARRIED}""",  # noqa: S608
    ),
    "countries": Build(
        "countries",
        ("country_code",),
        {"country_code": _TEXT, "name": _TEXT},
        f"select code as country_code, tidy(name) as name, {_CARRIED} from landing",  # noqa: S608
    ),
    "issuers": Build(
        "issuers",
        ("issuer_lei",),
        {
            "issuer_lei": _TEXT,
            "name": _TEXT,
            "marketing_name": _TEXT,
            "website": _TEXT,
            "accreditation_date": nw.Date(),
        },
        f"""
        select lei as issuer_lei, tidy(name) as name, tidy(marketingname) as marketing_name,
            tidy(website) as website,
            strptime(accreditationdate, '%Y-%m-%dT00:00:00+00:00')::date as accreditation_date,
            {_CARRIED}
        from landing""",  # noqa: S608
    ),
    "issuer_jurisdictions": Build(
        "issuers",
        ("accreditation_id",),
        {
            "issuer_lei": _TEXT,
            "accreditation_id": _TEXT,
            "country_code": _TEXT,
            "accredited_as": _TEXT,
            "start_date": nw.Date(),
            "end_date": nw.Date(),
            "accredited_for_funds": nw.Boolean(),
        },
        # GLEIF sends a backslash before the slash of FULLY/PARTIALLY CORROBORATED
        f"""
        select issuer_lei, item.id as accreditation_id, item.attributes.countrycode as country_code,
            replace(item.attributes.accreditedas, '\\/', '/') as accredited_as,
            strptime(item.attributes.startdate, '%Y-%m-%dT00:00:00+00:00')::date as start_date,
            strptime(item.attributes.enddate, '%Y-%m-%dT00:00:00+00:00')::date as end_date,
            item.attributes.isaccreditedforfunds as accredited_for_funds, {_CARRIED}
        from (
            select lei as issuer_lei, {_CARRIED}, unnest(from_json(jurisdictions, '[{{
                "id": "VARCHAR", "attributes": {{
                    "countryCode": "VARCHAR", "accreditedAs": "VARCHAR", "startDate": "VARCHAR",
                    "endDate": "VARCHAR", "isAccreditedForFunds": "BOOLEAN"
                }}
            }}]')) as item
            from landing
        )""",  # noqa: S608
    ),
}
TABLES: Final[Mapping[str, Table]] = {
    name: Table(
        table("data", "gleif.code_lists", name),
        nw.Schema({**build.columns, **LINEAGE_COLUMNS}),
        build.key,
    )
    for name, build in BUILDS.items()
}
"""Which columns may be null is the migration's to say, as for ``golden_copy``."""


def write_code_list(con: duckdb.DuckDBPyConnection, name: CodeListName) -> Mapping[str, int]:
    """Replace the tables made from the list ``name`` by its current landing; the rows of each.

    A failed check raises, and all of them keep their rows.
    """
    source: CodeList = named(name.partition(".")[2])
    raw: Table = landed(table("raw", "gleif.code_lists", source), SCHEMAS[source])
    version: int = snapshot(con)
    if not verified(con, raw, version=version).limit(1).fetchall():
        raise ValueError(
            f"{raw.name} holds nothing: just scrape --from-scratch gleif code_lists {source}"
        )
    con.execute(
        "create or replace temp macro tidy(sent) as "
        r"nullif(regexp_replace(sent, '^[\s\pZ]+|[\s\pZ]+$', '', 'g'), '')"
    )
    rows: str = current(raw.name, version=version)
    con.execute(f"create or replace temp view landing as select * from {rows}")  # noqa: S608
    built: dict[str, int] = {
        made: stage(con, TABLES[made], build.select)
        for made, build in BUILDS.items()
        if build.source == source
    }
    if source == "roles":
        forms: str = TABLES["legal_forms"].name
        unlisted: list[tuple[object, ...]] = con.sql(
            f"select distinct legal_form_code from roles where exists (from {forms}) and "  # noqa: S608
            f"legal_form_code not in (select legal_form_code from {forms}) order by all"
        ).fetchall()
        if unlisted:
            codes: str = ", ".join(str(code) for (code,) in unlisted)
            logger.warning(f"{raw.name}: kept as sent, though not legal forms listed: {codes}")
    with transaction(con):
        for made in built:
            swap(con, TABLES[made])
    return built
