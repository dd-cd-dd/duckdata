"""OEWS: a history workbook lands as its cells read, a missing zip and a moved month do not."""

import io
import zipfile
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import polars as pl
import pytest

from dd_scrape._dataset import Flags, plan
from dd_scrape._run import Landed, Run
from dd_scrape.bls import OE, bls_table
from dd_scrape.bls._common import lacks
from dd_scrape.bls._oews import HISTORY_RENAMES
from duckdata import AS_AT_DATE, EFFECTIVE_DATE

type Lake = Callable[[str], pl.DataFrame]
type Serve = Callable[[int, Mapping[str, str], bytes], list[tuple[str, str, dict[str, str]]]]

NAME: Final = "oe.oesm11all"
URL: Final = "https://www.bls.gov/oes/special-requests/oesm11all.zip"
MODIFIED: Final = datetime(2026, 5, 15, 13, 7, 0, tzinfo=UTC)
LM: Final = {"Last-Modified": "Fri, 15 May 2026 13:07:00 GMT"}


def workbook(*rows: Sequence[str]) -> bytes:
    """A zip as BLS posts it: one ``.xlsx``, of one sheet of text cells, in a directory."""
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    kinds = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006"
    typed = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    text = '<c t="inlineStr"><is><t xml:space="preserve">'
    cells = "".join(f"<row>{''.join(f'{text}{v}</t></is></c>' for v in r)}</row>" for r in rows)
    book, posted = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(book, "w") as z:
        for path, xml in {
            "[Content_Types].xml": f'<Types xmlns="{package}/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Override PartName="/xl/workbook.xml" ContentType="{typed}.sheet.main+xml"/>'
            f'<Override PartName="/xl/s.xml" ContentType="{typed}.worksheet+xml"/></Types>',
            "_rels/.rels": f'<Relationships xmlns="{package}/relationships"><Relationship Id="r1" '
            f'Type="{kinds}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
            "xl/workbook.xml": f'<workbook xmlns="{main}" xmlns:r="{kinds}"><sheets>'
            '<sheet name="All May 2011 Data" sheetId="1" r:id="r1"/></sheets></workbook>',
            "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{package}/relationships">'
            f'<Relationship Id="r1" Type="{kinds}/worksheet" Target="s.xml"/></Relationships>',
            "xl/s.xml": f'<worksheet xmlns="{main}"><sheetData>{cells}</sheetData></worksheet>',
        }.items():
            z.writestr(path, xml)
    with zipfile.ZipFile(posted, "w") as z:
        z.writestr("oesm11all/oes_data_2011.xlsx", book.getvalue())
    return posted.getvalue()


def test_a_history_workbook_lands_as_text_and_what_is_not_one_does_not(
    serve: Serve, lake: Lake, tmp_path: Path
) -> None:
    run, later = (
        Run(OE.facts.key, datetime(2026, 11, day, tzinfo=UTC), tmp_path) for day in (7, 8)
    )
    for r in (run, later):
        r.dir.mkdir(parents=True)

    def scraped(name: str, run: Run, *, if_changed: bool = False) -> Sequence[Landed]:
        return plan(OE, OE.land, resumes=False).tasks((name,), Flags(if_changed=if_changed))[name](
            run
        )

    columns = OE.schema(NAME).names()
    spelled = {new: old for old, new in HISTORY_RENAMES.items() if old != "jobs_1000_orig"}
    header = [spelled.get(c, c).upper().replace("_", " ") for c in columns]
    row = [
        {"area": " 99 ", "h_mean": "*", "a_mean": "#", "annual": " "}.get(c, "x") for c in columns
    ]
    body = workbook(header, row, row)
    size = {"Content-Length": str(len(body))}

    # BLS answers a zip it lacks with a redirect to a page: never followed, never landed
    for if_changed in (False, True):
        sent = serve(301, {"Location": "https://www.bls.gov/oes/home.htm"} | LM, b"")
        with pytest.raises(ValueError, match="HTTP 301"):
            scraped(NAME, run, if_changed=if_changed)
        assert [(m, u) for m, u, _ in sent] == [("GET", URL)]
    serve(200, LM, workbook(header[1:], row[1:]))
    with pytest.raises(ValueError, match="columns"):
        scraped(NAME, run)
    assert lake("select 1 from duckdb_tables() where table_name = 'oesm11all'").is_empty()

    serve(200, size | LM, body)
    assert scraped(NAME, run) == [Landed(bls_table(OE.facts.key, NAME), 2)]
    held = lake(f"from {bls_table(OE.facts.key, NAME)}")
    assert (
        held.select("area", "loc_quotient", "h_mean", "a_mean", "annual").rows()
        == [("99", "x", "*", "#", None)] * 2
    )
    assert held.select(EFFECTIVE_DATE, AS_AT_DATE).unique().rows() == [(date(2012, 4, 1), MODIFIED)]
    sent = serve(200, size | LM, body)
    assert scraped(NAME, later, if_changed=True) == []
    assert [(m, u) for m, u, _ in sent] == [("HEAD", URL)]
    assert not lacks(OE.facts.key, NAME, OE.url(NAME))
    serve(301, {"Location": "https://www.bls.gov/oes/home.htm"} | LM, b"")
    with pytest.raises(ValueError, match="HEAD answered 301"):
        scraped(NAME, later, if_changed=True)

    # the one time.series file whose quotes are not data
    head = "\t".join(OE.current.schemas["oe.occupation"].names())
    quoted = f'{head}\r\n11-1011\tChief Executives\t"Plan, direct, or ""run"" it."\t3\tT\t1\r\n'
    serve(200, LM, quoted.encode())
    assert scraped("oe.occupation", run)[0].rows == 1
    occupation = bls_table(OE.facts.key, "oe.occupation")
    described = lake(f"select occupation_description from {occupation}")  # noqa: S608
    assert described.item() == 'Plan, direct, or "run" it.'

    # every period is May's: a release of another month has no effective date
    serve(200, LM, b"release_date\tdescription\r\n2025A01\tNovember 2025\r\n")
    with pytest.raises(ValueError, match="do not start with 'May '"):
        scraped("oe.release", run)
