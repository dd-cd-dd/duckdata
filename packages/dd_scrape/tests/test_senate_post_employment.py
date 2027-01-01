"""``dd_scrape.senate.post_employment``: the reports land as one list, its people by file."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape._run import Run
from dd_scrape.senate import post_employment
from dd_scrape.senate.post_employment import FOLDER, FRONT, Page

type Lake = Callable[[str], pl.DataFrame]

AT: Final = datetime(2026, 2, 1, tzinfo=UTC)


def page(*names: str, links: tuple[str, ...] = (), note: str = "") -> bytes:
    rows = "".join(
        f"<tr><td>{n}</td><td>A &amp; B</td><td>01/02/2026</td><td>01/01/2027</td></tr>"
        for n in names
    )
    return f"{rows}{note}{''.join(f'<a href="{FOLDER}{k}">{k[-8:]}</a>' for k in links)}".encode()


def xml(*names: str) -> bytes:
    """Of names ``First Last``, without a middle one."""
    people = "".join(
        f"<previous_employee><name><first>{n.split()[0]}</first><last>{n.split()[1]}</last></name>"
        "<office_name>A &amp; B</office_name><restriction_period><begin_date>01/02/2026"
        "</begin_date><end_date>01/01/2027</end_date></restriction_period></previous_employee>"
        for n in names
    )
    root = "post_employment_lobbying_restrictions"
    return f"<{root}>{people}</{root}>".encode()


def site(files: Mapping[str, bytes]) -> Callable[[str, Path], Page]:
    """An ``ask`` of a site that has these files under ``FOLDER`` and a front page of two links."""
    front = page(links=("report2026.htm", "report2025.htm"))
    return lambda path, _: Page(
        front if path == FRONT else files.get(path.removeprefix(FOLDER), b""), AT
    )


def test_a_later_run_lands_the_new_list_and_only_the_file_whose_people_changed(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = ("2025/report2025.htm",)
    files: dict[str, bytes] = {
        "report2026.htm": page("Roe, Ann ", links=archive),
        "report2026.xml": xml("Ann Roe"),
        "2025/report2025.htm": page("Poe, Bob *", note="<p>*Not required.</p>"),
        "2025/report2025.xml": xml("Bob Poe"),
    }
    later: dict[str, bytes] = files | {
        "report2026.htm": page("Roe, Ann", "Doe, Cy", links=archive),
        "report2026.xml": xml("Ann Roe", "Cy Doe"),
    }
    landings: list[list[int]] = []
    for day, now in ((2, files), (3, files), (4, later)):
        monkeypatch.setattr(post_employment, "ask", site(now))
        run = Run(datetime(2026, 2, day, tzinfo=UTC), tmp_path)
        landings.append([table.rows for table in post_employment.scrape(run, "if-changed")])
    assert landings == [[3, 2], [], [3, 2]]
    listed = lake(
        "select filename, served, people, note from lake.raw.senate.post_employment.reports "
        "where dd_sourced_at = '2026-02-04 00:00+00' order by row_no"
    )
    assert listed.rows() == [
        ("report2026.xml", True, 2, ""),
        ("report2025.xml", False, None, ""),
        ("2025/report2025.xml", True, 1, "*Not required."),
    ]
    people = lake(
        "select filename, last, mark, count(*) n from lake.raw.senate.post_employment.separations "
        "group by all order by all"
    )
    assert people.rows() == [
        ("2025/report2025.xml", "Poe", "*", 1),
        ("report2026.xml", "Doe", "", 1),
        ("report2026.xml", "Roe", "", 2),
    ]


def test_a_report_whose_page_and_xml_list_other_people_is_refused() -> None:
    with pytest.raises(ValueError, match="2 people, not those of its page"):
        post_employment.read("report2026.xml", page("Roe, Ann"), xml("Ann Roe", "Cy Doe"))
