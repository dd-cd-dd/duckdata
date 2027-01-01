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
    head = "<tr><td>Start Date</td><td>End Date</td></tr>"
    listed = "".join(f'<a href="{FOLDER}{k}">{k[-8:]}</a>' for k in links)
    return f"{head}{rows}{note}{listed}".encode()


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


def site(
    files: Mapping[str, bytes], after: Mapping[str, bytes] | None = None
) -> Callable[[str, Path], Page]:
    """An ``ask`` of a site that has these files under ``FOLDER`` and a front page of two links.

    ``after``: the files it has once the run asks for them again.
    """
    front = page(links=("report2026.htm", "report2025.htm"))

    def ask(path: str, into: Path) -> Page:
        there = after if after and into.name == "last" else files
        return Page(front if path == FRONT else there.get(path.removeprefix(FOLDER), b""), AT)

    return ask


def test_a_later_run_lands_the_new_list_and_only_the_files_whose_people_or_marks_changed(
    lake: Lake, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = ("2025/report2025.htm",)
    files: dict[str, bytes] = {
        "report2026.htm": page("Roe, Ann ", links=archive),
        "report2026.xml": xml("Ann Roe"),
        "2025/report2025.htm": page("Poe, Bob *", "Moe, Al", note="<p>*Not required.</p>"),
        "2025/report2025.xml": xml("Bob Poe", "Al Moe"),
    }
    later: dict[str, bytes] = files | {
        "report2026.htm": page("Roe, Ann", "Doe, Cy", links=archive),
        "report2026.xml": xml("Ann Roe", "Cy Doe"),
    }
    marked: dict[str, bytes] = later | {
        "2025/report2025.htm": page("Poe, Bob *", "Moe, Al *", note="<p>*Not required.</p>"),
    }
    landings: list[list[int]] = []
    for day, now in ((2, files), (3, files), (4, later), (5, marked)):
        monkeypatch.setattr(post_employment, "ask", site(now))
        run = Run(datetime(2026, 2, day, tzinfo=UTC), tmp_path)
        landings.append([table.rows for table in post_employment.scrape(run, "if-changed")])
    assert landings == [[3, 3, 3], [], [3, 2, 2], [3, 2, 2]]  # the list, pages, people
    listed = lake(
        "select filename, served, people, note from lake.raw.senate.post_employment.reports "
        "where dd_sourced_at = '2026-02-04 00:00+00' order by row_no"
    )
    assert listed.rows() == [
        ("report2026.xml", True, 2, ""),
        ("report2025.xml", False, None, ""),
        ("2025/report2025.xml", True, 2, "*Not required."),
    ]
    people = lake(
        "select filename, last, mark, count(*) n from lake.raw.senate.post_employment.separations "
        "group by all order by all"
    )
    assert people.rows() == [
        ("2025/report2025.xml", "Moe", "", 1),
        ("2025/report2025.xml", "Moe", "*", 1),
        ("2025/report2025.xml", "Poe", "*", 2),
        ("report2026.xml", "Doe", "", 1),
        ("report2026.xml", "Roe", "", 2),
    ]
    pages = lake(
        "select filename, content from lake.raw.senate.post_employment.pages "
        "where dd_sourced_at = '2026-02-05 00:00+00' order by filename"
    )
    assert pages.rows() == [
        ("2025/report2025.htm", marked["2025/report2025.htm"].decode()),
        ("post-employment.htm", page(links=("report2026.htm", "report2025.htm")).decode()),
    ]


def test_a_file_that_changes_while_the_run_reads_ends_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {"report2026.htm": page("Roe, Ann"), "report2026.xml": xml("Ann Roe")}
    after = files | {"report2026.xml": xml("Cy Doe")}
    monkeypatch.setattr(post_employment, "ask", site(files, after))
    with pytest.raises(ValueError, match="changed while the run read"):
        post_employment.snapshot(Run(AT, tmp_path))


def test_a_report_with_nobody_in_it_yet_is_read() -> None:
    people, note = post_employment.read("report2027.xml", page(), xml())
    assert (len(people), note) == (0, "")


def test_a_report_whose_page_and_xml_list_other_people_is_refused() -> None:
    with pytest.raises(ValueError, match="2 people, not those of its page"):
        post_employment.read("report2026.xml", page("Roe, Ann"), xml("Ann Roe", "Cy Doe"))
