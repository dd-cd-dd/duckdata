"""``dd_scrape.house.post_employment``: the ZIP's two lists land together, when they changed."""

import zipfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape._run import RUN_STAMP, Run
from dd_scrape.house import post_employment
from dd_scrape.house.post_employment import COLUMNS

type Lake = Callable[[str], pl.DataFrame]

ROWS: Final = [
    ['KUHL, JR.,JOHN R. "RANDY"', "KUHL, JR., JOHN R.", "01/03/2009", "01/03/2010"],
    ["KELLY,MARY, E", "COMMITTEE ON WAYS & MEANS", "1/14/2026", "1/14/2027"],
]


def held(run: Run, as_at: datetime, text: list[list[str]], markup: list[list[str]]) -> None:
    """The ZIP of these rows, in the run's directory, as ``download`` keeps it."""
    into = run.dir("house.post_employment")
    into.mkdir(parents=True)
    people = "".join(
        f"<Employee>{''.join(f'<{c}>{v}</{c}>' for c, v in zip(COLUMNS, row, strict=True))}"
        "</Employee>"
        for row in markup
    ).replace("&", "&amp;")
    with zipfile.ZipFile(into / f"PostEmployment_{as_at:{RUN_STAMP}}.zip", "w") as z:
        z.writestr(
            "PostEmployment.txt", "".join("\t".join(r) + "\r\n" for r in [[*COLUMNS], *text])
        )
        z.writestr("PostEmployment.xml", f"\ufeff<PostEmployment>{people}</PostEmployment>")


def spaced(rows: list[list[str]]) -> list[list[str]]:
    """The rows as the XML has them: a space after the surname's comma."""
    return [[name.replace(",", ", ", 1), *others] for name, *others in rows]


def test_both_lists_land_when_a_row_changed_and_not_when_only_the_file_is_new(
    lake: Lake, tmp_path: Path
) -> None:
    landings: list[int] = []
    for day, rows in ((1, ROWS[:1]), (2, ROWS[:1]), (3, ROWS)):
        run = Run(datetime(2026, 2, day, 9, tzinfo=UTC), tmp_path)
        held(run, datetime(2026, 2, day, tzinfo=UTC), rows, spaced(rows))
        landings.append(len(post_employment.scrape(run, "if-changed")))
    assert landings == [2, 0, 2]
    newest = lake(
        "select employee_name, termination_date, dd_effective_date::varchar "
        "from lake.raw.house.post_employment.notifications_txt "
        "where dd_sourced_at = '2026-02-03 09:00+00' order by row_no"
    )
    assert newest.rows() == [
        ('KUHL, JR.,JOHN R. "RANDY"', "01/03/2009", "2009-01-03"),
        ("KELLY,MARY, E", "1/14/2026", "2026-01-14"),
    ]


def test_lists_that_are_not_the_same_are_refused(tmp_path: Path) -> None:
    run = Run(datetime(2026, 2, 1, tzinfo=UTC), tmp_path)
    held(run, run.sourced_at, ROWS, spaced(ROWS[:1]))
    with pytest.raises(ValueError, match="2 rows as text and 1 as XML"):
        post_employment.scrape(run, "from-scratch")
