"""``dd-clean gleif build golden_copy``: a small publish, and what the mapping says of it."""

from collections.abc import Callable
from pathlib import Path
from typing import Final

import pytest

from dd_clean import cli
from duckdata import open_lake

type Execute = Callable[[str], object]

MAPPING: Final[Path] = Path(__file__).parents[3] / "docs/knowledge-base/gleif/golden_copy/gleif.ttl"
PREFIXES: Final = """
PREFIX gleif-base: <https://www.gleif.org/ontology/Base/>
PREFIX gleif-L1: <https://www.gleif.org/ontology/L1/>
PREFIX gleif-repex: <https://www.gleif.org/ontology/ReportingException/>
PREFIX country: <https://www.omg.org/spec/LCC/Countries/ISO3166-1-CountryCodes-Adjunct/>
PREFIX region: <https://www.omg.org/spec/LCC/Countries/ISO3166-2-SubdivisionCodes-Adjunct/>
PREFIX lcc-cr: <https://www.omg.org/spec/LCC/Countries/CountryRepresentation/>
PREFIX elf: <https://rdf.gleif.org/EntityLegalForm/ELF->
PREFIX lei: <https://rdf.gleif.org/L1/L->
PREFIX dd: <https://docs.mallard.fish/knowledge-base/gleif/golden_copy/rdf/#>
"""


@pytest.mark.parametrize(
    ("pattern", "answers"),
    [
        (
            '?r gleif-L1:LEI "TOP" ; gleif-L1:identifiesAndRecords/gleif-L1:hasLegalName ?x',
            ["Top Corp"],
        ),
        (
            (
                "?e gleif-base:hasLegalJurisdiction region:US-DE ; "
                "gleif-L1:hasLegalForm elf:HZEH ; gleif-L1:hasLegalName ?x"
            ),
            ["Bottom LLC", "Middle LLC"],
        ),
        (
            (
                "?e gleif-base:hasLegalJurisdiction/lcc-cr:isSubregionOf country:US ; "
                "gleif-L1:hasLegalName ?x"
            ),
            ["Alone", "Bottom LLC", "Middle LLC", "Top Corp"],
        ),
        ("lei:BOTTOM dd:hasDirectParent/gleif-L1:hasLegalName ?x", ["Middle LLC"]),
        ("lei:BOTTOM dd:hasUltimateParent/gleif-L1:hasLegalName ?x", ["Top Corp"]),
        ("?e dd:hasDirectParent+ lei:TOP ; gleif-L1:hasLegalName ?x", ["Bottom LLC", "Middle LLC"]),
        ("lei:BOTTOM gleif-L1:hasPreviousLegalName ?x", ["Bottom Inc", "Bottoms Up"]),
        ("lei:TOP-LEI gleif-base:hasLastUpdateDate ?x", ["2026-06-01T00:00:00.250Z"]),
        (
            "VALUES ?e { lei:TOP lei:MIDDLE lei:ALONE } ?e gleif-base:hasEntityCreationDate ?x",
            ["1981-07-02", "1998-07-01", "2001-02-03"],
        ),
        (
            "lei:TOP gleif-L1:hasLegalAddress/gleif-base:hasRegion/lcc-cr:isSubregionOf ?x",
            ["https://www.omg.org/spec/LCC/Countries/ISO3166-1-CountryCodes-Adjunct/US"],
        ),
        (
            "?b a gleif-L1:BusinessRegistryIdentifier ; gleif-L1:hasEntityID ?x",
            ["DDLE", "TTOM", "TOP"],
        ),
        (
            "?e gleif-repex:hasReportingEntity lei:ALONE ; gleif-repex:hasExceptionReason ?x",
            [
                "https://www.gleif.org/ontology/ReportingException/ExceptionReasonKindNaturalPersons",
                "https://www.gleif.org/ontology/ReportingException/ExceptionReasonKindNoKnownPerson",
            ],
        ),
    ],
)
def test_the_mapping_answers(lake: Execute, pattern: str, answers: list[str]) -> None:
    cli.app(["gleif", "build", "golden_copy"], result_action="return_value")
    with open_lake() as con:
        con.execute("install rdf from community; load rdf; use lake.data.gleif.golden_copy")
        found: list[tuple[object, ...]] = con.execute(
            "from execute_sparql($query, $mapping)",
            {"query": f"{PREFIXES} SELECT ?x {{ {pattern} }}", "mapping": str(MAPPING)},
        ).fetchall()
    assert sorted(str(x) for (x,) in found) == sorted(answers)


def test_both_parents_are_read_by_column_name(lake: Execute) -> None:
    cli.app(["gleif", "build", "golden_copy"], result_action="return_value")
    # the extension gives v_u before v_d here
    pattern = "lei:BOTTOM dd:hasUltimateParent ?u OPTIONAL { lei:BOTTOM dd:hasDirectParent ?d }"
    with open_lake() as con:
        con.execute("install rdf from community; load rdf; use lake.data.gleif.golden_copy")
        parents: list[tuple[object, ...]] = con.execute(
            "select v_d, v_u from execute_sparql($query, $mapping)",
            {"query": f"{PREFIXES} SELECT ?d ?u {{ {pattern} }}", "mapping": str(MAPPING)},
        ).fetchall()
    assert parents == [
        ("https://rdf.gleif.org/L1/L-MIDDLE", "https://rdf.gleif.org/L1/L-TOP"),
    ]


def test_an_event_sent_twice_is_two_events(lake: Execute) -> None:
    cli.app(["gleif", "build", "golden_copy"], result_action="return_value")
    with open_lake() as con:
        keys: list[tuple[object, ...]] = con.sql(
            "select event_key from lake.data.gleif.golden_copy.lei_events order by all"
        ).fetchall()
    key = "80a9959c30a1d2598843b3724ea03c18"
    assert keys == [(key,), (f"{key}-2",)]


@pytest.mark.parametrize(
    ("raw", "column", "sent", "changed"),
    [
        ("rr", "relationship", "IFRS", "BEANS"),
        ("lei2", "entity", '"LegalEntityEvent"', '"Happening"'),
    ],
)
def test_what_the_build_does_not_know_stops_it(  # noqa: PLR0917
    lake: Execute, logs: list[str], raw: str, column: str, sent: str, changed: str
) -> None:
    cli.app(["gleif", "build", "golden_copy"], result_action="return_value")
    lake(
        f"update lake.raw.gleif.golden_copy.{raw} set {column} = "  # noqa: S608
        f"replace({column}::varchar, '{sent}', '{changed}')::json"
    )
    with pytest.raises(SystemExit):
        cli.app(["gleif", "build", "golden_copy"], result_action="return_value")
    assert changed in logs[-1]
    with open_lake() as con:
        kept: list[tuple[object, ...]] = con.sql(
            "select count(*) from lake.data.gleif.golden_copy.lei_events"
        ).fetchall()
    assert kept == [(2,)]


def test_a_column_that_empties_stops_the_build(lake: Execute, logs: list[str]) -> None:
    cli.app(["gleif", "build", "golden_copy"], result_action="return_value")
    lake(
        "update lake.raw.gleif.golden_copy.lei2 set entity = "
        "replace(entity::varchar, '\"EntityCreationDate\"', '\"Founded\"')::json"
    )
    with pytest.raises(SystemExit):
        cli.app(["gleif", "build", "golden_copy"], result_action="return_value")
    assert "column_emptied" in logs[-1]
