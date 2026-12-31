"""``dd_scrape.gleif.golden_copy``: a publish lands whole and as sent, or not at all."""

import json
import zipfile
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape._run import Run
from dd_scrape.gleif import golden_copy
from dd_scrape.gleif.golden_copy import File, Kind, scrape

type Lake = Callable[[str], pl.DataFrame]

AT: Final = datetime(2026, 12, 30, 16, tzinfo=UTC)
PUBLISH: Final[Mapping[Kind, Mapping[str, list[dict[str, object]]]]] = {
    "lei2": {
        "records": [
            {
                "LEI": {"$": "A"},
                "Entity": {"LegalName": {"@xml:lang": "en", "$": 'At \n},\n{ Home, "$" Ltd'}},
                "Registration": {},
                "Extension": {},
            },
            {"LEI": {"$": "B"}, "Entity": {"LegalName": {"$": "NULL"}}, "Registration": {}},
        ]
    },
    "rr": {"relations": [{"RelationshipRecord": {"Relationship": {}, "Registration": {}}}]},
    "repex": {
        "exceptions": [
            {
                "LEI": {"$": "B"},
                "ExceptionCategory": {"$": "DIRECT_ACCOUNTING_CONSOLIDATION_PARENT"},
                "ExceptionReason": [{"$": "NATURAL_PERSONS"}],
            }
        ]
    },
}


@pytest.fixture
def run(lake: Lake, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Run:
    """A run that finds ``PUBLISH`` at GLEIF, laid out as GLEIF lays out a file."""

    def listed(kind: Kind, path: str) -> Iterator[File]:
        (records,) = PUBLISH[kind].values()
        yield File(kind, AT, f"https://gleif.test/{kind}{path}", 0, len(records))

    def download(file: File, run: Run) -> Path:
        ((name, records),) = PUBLISH[file.kind].items()
        body: str = ",\n".join(json.dumps(record, indent=4) for record in records)
        with zipfile.ZipFile(tmp_path / f"{file.kind}.zip", "w") as zf:
            zf.writestr(f"{file.kind}.json", f'{{"{name}":[\n{body}]}}')
        return tmp_path / f"{file.kind}.zip"

    monkeypatch.setattr(golden_copy, "listed", listed)
    monkeypatch.setattr(golden_copy, "download", download)
    run = Run(datetime(2026, 12, 30, 18, tzinfo=UTC), tmp_path / "cache")
    run.dir("gleif.golden_copy").mkdir(parents=True)
    return run


def test_a_publish_lands_in_all_three_tables_as_sent(lake: Lake, run: Run) -> None:
    scrape("20261230-1600", run, "from-scratch")
    assert lake(
        "select lei, entity->>'/LegalName/$', extension::varchar "
        "from lake.raw.gleif.golden_copy.lei2 order by all"
    ).rows() == [("A", 'At \n},\n{ Home, "$" Ltd', "{}"), ("B", "NULL", None)]
    assert lake(
        " union ".join(
            f"select dd_effective_date, dd_as_at_date, dd_sourced_at "  # noqa: S608
            f"from lake.raw.gleif.golden_copy.{kind}"
            for kind in PUBLISH
        )
    ).rows() == [(AT.date(), AT, run.sourced_at)]


def test_a_publish_the_lake_holds_is_not_landed_again(lake: Lake, run: Run) -> None:
    scrape("20261230-1600", run, "from-scratch")
    assert scrape("20261230-1600", run, "if-changed") == []


@pytest.mark.parametrize(
    ("kind", "record"),
    [
        ("repex", {"LEI": {"$": "B"}, "Novel": {}}),
        ("repex", {"LEI": {"$": "B", "@Novel": ""}}),
        ("rr", {"RelationshipRecord": {}, "Novel": {}}),
    ],
)
def test_a_member_with_no_column_lands_nothing(
    lake: Lake,
    run: Run,
    monkeypatch: pytest.MonkeyPatch,
    kind: Kind,
    record: dict[str, object],
) -> None:
    monkeypatch.setitem(PUBLISH, kind, {"records": [record]})
    with pytest.raises(ValueError, match="Novel"):
        scrape("20261230-1600", run, "from-scratch")
    assert lake("from lake.raw.gleif.golden_copy.lei2").is_empty()
