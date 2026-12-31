"""eFD: what the search form offers, the files a page shows, and a run landed from its cache."""

import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final
from urllib.parse import quote

import polars as pl
import pytest
from canned import Canned, Sent

from dd_scrape._run import Landed, Mode, Run
from dd_scrape.senate import financial_disclosures as efd

type Lake = Callable[[str], pl.DataFrame]
type Row = tuple[str, str, str, str, str]

RUNS: Final = [Run(datetime(2026, 12, day, tzinfo=UTC), Path(".cache")) for day in (1, 2, 3)]
AS_AT: Final = datetime(2026, 12, 1, 9, tzinfo=UTC)
STATES: Final = '<option value="" selected>All States</option><option value="AL">Alabama</option>'
FORM: Final = f"""<form id="searchForm"><input name="first_name"/><input name="last_name"/>
<label><input name="filer_type" value="1" type="checkbox" /> Senator
</label><select name="senator_state">{STATES}</select>
<label><input name="filer_type" value="4" type="checkbox"
 class="a" /> Candidate </label><select name="candidate_state">{STATES}</select>
<label><input name="report_type" value="7" type="checkbox"/> Annual </label>
<input name="submitted_start_date"/><input name="submitted_end_date"/>
<input type="hidden" name="csrfmiddlewaretoken" value="t"/></form>"""
PAPER, ONLINE, GONE = (f"{n}2345678-0000-4000-8000-000000000000" for n in "ABC")
IMAGE: Final = f"{efd.IMAGES}2012/0/000/562/1.gif"
PDF: Final = f"{efd.ATTACHMENTS}production/A-1/2014/{ONLINE}/x.pdf"
SCAN: Final = f"""<h1>Filing Document</h1><img class="filingImage"  style="margin-top:220px;"
 src="{IMAGE}" alt="" /><strong>Page 1 of 1</strong></html>"""
TYPED: Final = f"""<h1>Annual Report</h1><caption>List of supporting documents for this report.
</caption><thead><tr><th>Document Title</th></tr></thead><tbody><tr class="nowrap"><td>
<a href="{PDF}?AWSAccessKeyId=A&amp;Expires=1" target="_blank">Gifts.pdf</a></td></tr></tbody>
</table></html>"""


def row(report_id: str, view: str) -> Row:
    link = f'<a href="/search/view/{view}/{report_id}/" target="_blank">Annual Report </a>'
    return "Pat ", "Roberts", "Roberts, Pat (Senator)", link, "05/15/2014"


ROWS: Final = [row(PAPER, "paper"), row(ONLINE, "annual"), row(GONE, "annual")]


def cache(run: Run, turn: int, whole: list[Row], again: list[Row]) -> None:
    """One reading of the list, as a run keeps it: the last report a candidate's, of no state."""
    into: Path = run.dir(efd.NAME) / "list" / f"{turn}"
    efd.keep(into, "form", FORM.encode(), AS_AT)
    for name, rows in {
        "all": whole,
        "again": again,
        "filer_type-1": whole[:-1],
        "filer_type-4": whole[-1:],
        "report_type-7": whole,
        "state-AL": whole[:-1],
    }.items():
        sent = {"recordsTotal": len(rows), "recordsFiltered": len(rows), "data": rows}
        body = json.dumps({"draw": 1, "result": "ok", **sent}).encode()
        efd.keep(into, f"{name}.0.0", body, AS_AT)


def scrape(run: Run, mode: Mode = "from-scratch") -> dict[str, int]:
    [task] = efd.DATASET.tasks(())
    done: list[Landed] = task.scrape(run, mode)
    return {name.rpartition(".")[2]: rows for name, rows in done}


def test_a_run_lands_from_its_cache_and_the_next_only_what_is_new(lake: Lake) -> None:
    cache(RUNS[0], 1, ROWS[:2], ROWS)  # a report came while the list was read: it is read again
    cache(RUNS[0], 2, ROWS, ROWS)
    pages: Path = RUNS[0].dir(efd.NAME) / "pages"
    efd.keep(pages, f"{PAPER}.html", SCAN.encode(), AS_AT)
    efd.keep(pages, f"{ONLINE}.html", TYPED.encode(), AS_AT)
    efd.keep(pages, f"{GONE}.answer", b"302 /search/", AS_AT)
    files: Path = RUNS[0].dir(efd.NAME) / "documents"
    for name in (f"paper/{PAPER}/1", f"attachment/{ONLINE}/x.pdf"):
        kind = "pdf" if name.endswith("pdf") else "gif"
        efd.keep(files, f"{quote(name, safe='')}.{kind}", b"%PDF or GIF89a", AS_AT)
    assert scrape(RUNS[0]) == {
        "reports": 3,
        "searches": 5,
        "report_pages": 2,
        "reports_not_opened": 1,
        "documents": 2,
    }
    schema = "lake.raw.senate.financial_disclosures"
    assert lake(
        f"select first_name, title, date_filed, filer_type_code, state_code from {schema}.reports "  # noqa: S608
        "order by report_id"
    ).rows() == [
        ("Pat ", "Annual Report ", date(2014, 5, 15), "1", "AL"),
        ("Pat ", "Annual Report ", date(2014, 5, 15), "1", "AL"),
        ("Pat ", "Annual Report ", date(2014, 5, 15), "4", None),
    ]
    assert lake(f"select url from {schema}.documents order by url").to_series().to_list() == [  # noqa: S608
        IMAGE,
        PDF,
    ]

    assert scrape(RUNS[0]) == {}  # resumed once it is done
    cache(RUNS[1], 1, ROWS, ROWS)
    assert scrape(RUNS[1], "if-changed") == {}
    cache(RUNS[2], 1, ROWS[:2], ROWS[:2])  # one was taken down: the list alone lands
    assert scrape(RUNS[2], "if-changed") == {"reports": 2, "searches": 5}


def test_what_is_not_laid_out_as_known_is_refused() -> None:
    with pytest.raises(ValueError, match=r"other fields: \['office_id'\]"):
        efd.searches_of(FORM.replace("</form>", '<select name="office_id"></select></form>'))
    with pytest.raises(ValueError, match="files not laid out as known"):
        efd.files_of(f"/search/view/paper/{PAPER}/", "<h1>Filing</h1>", date(2014, 5, 15))
    with pytest.raises(ValueError, match="not a page of the list"):
        efd.rows_of(b'{"draw": 1, "result": "error", "data": []}')


def test_other_words_are_not_agreed_to(monkeypatch: pytest.MonkeyPatch, naps: list[float]) -> None:
    sent: Sent = []
    page = b"<html><p>You agree to pay a fee.</p></html>"
    monkeypatch.setitem(efd.SITE.adapters, f"{efd.HOST}/", Canned(200, {}, page, sent))
    with pytest.raises(PermissionError, match="read it, agree to it anew"):
        efd.ask(efd.SEARCH)
    assert [method for method, _, _ in sent] == ["GET"]
