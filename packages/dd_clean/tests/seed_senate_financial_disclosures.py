"""What two runs landed of the Senate's eFD: seven reports listed, one no longer, two files."""

import hashlib
import html
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Final

import polars as pl
from pdfs import pdf

from dd_clean.senate.financial_disclosures._annuals import PARTS
from dd_scrape._documents import COLUMNS
from dd_scrape._lineage import LINEAGE_SCHEMA
from dd_scrape.senate.financial_disclosures import ATTACHMENTS, HOST, IMAGES
from duckdata.registry import table

TRADES, RETRADED, ORIGINAL, AMENDED, PAPER, NOTICE, GONE, DELISTED = (
    f"{letter}2345678-0000-4000-8000-000000000000" for letter in "89abcdef"
)
RUN: Final = datetime(2026, 12, 31, 22, 33, 33, tzinfo=UTC)
BEFORE: Final = RUN - timedelta(days=30)
_GIFTS: Final = f"{ATTACHMENTS}production/Toomey-Pat-1/2015/{AMENDED}/gifts.pdf"
_IMAGE: Final = f"{IMAGES}2014/000/000/1.gif"


_NO_COMMENT: Final = '<div class="mb-2"><small><span class="text-muted">n/a</span></small></div>'
_ROWS: Final[Mapping[str, str]] = {
    "1": f"""<tr><td></td><td>1</td><td>05/01/2015</td><td>Speech</td><td>$300.00</td>
<td>A church <div class="muted">Casper, WY</div></td><td>A Charity</td>
<td>{_NO_COMMENT}</td></tr>""",
    "2": f"""<tr><td></td><td>1</td><td>Self</td><td>Other <br> <div class="muted">(Advance)</div>
</td><td>Curb Records<br> <div class="muted">Nashville, TN</div></td><td>$9,500.50</td>
<td>{_NO_COMMENT}</td></tr>""",
    "3": """<tr><td>1</td><td><strong>My IRA</strong><div></div></td>
<td>Retirement Plans<div class="muted">IRA</div></td><td>Joint</td><td>--</td><td> </td><td></td>
</tr><tr><td>1.1</td><td><strong><a href="q?s=T">T</a> - AT&amp;T Inc.</strong><div class="muted">
<em>Filer comment: </em>Sold</div></td><td>Corporate Securities<div class="muted">Stock</div></td>
<td>Joint</td><td>None (or less than $1,001)</td><td>Dividends, Other (Fee)</td>
<td>$201 - $1,000<br/>Other $-56.00</td></tr><tr><td>2</td><td><strong>Farm</strong>
<div class="muted"><em>Description:</em> Land (north) (Casper, WY)&nbsp;</div></td>
<td>Farm/Ranch</td><td>Spouse</td>
<td>Over $1,000,000 and held independently by spouse or dependent child</td>
<td>Rent/Royalties</td><td>None (or less than $201)</td></tr>""",
    "4a": """<tr><td></td><td>1</td><td>01/15/2015</td><td>Self</td><td>-- <br/> T</td>
<td>Time Warner (Exchanged) <br/> AT&amp;T Inc. Received</td><td>Exchange</td>
<td>Over $50,000,000</td><td>--</td></tr>""",
    "5": f"""<tr><td></td><td>1</td><td>07/21/2015</td><td>Self</td><td>A medal</td>
<td>$1,460.00</td><td>A museum <div class="muted">Oxford, UK</div></td>
<td>{_NO_COMMENT}</td></tr>""",
    "6": f"""<tr><td></td><td>1</td><td>02/19/2015 to 02/22/2015</td><td> Self , Spouse </td>
<td>Charity</td><td>DC to Oxford</td><td>Meals <span class="muted"> Amount: $90.00 </span></td>
<td>A museum <div class="muted">Oxford, UK</div></td><td>{_NO_COMMENT}</td></tr>""",
    "7": f"""<tr><td><i class="fa fa-flag text-error" title="Review before filing"></i></td>
<td>1</td><td>2012</td><td>Joint</td><td>Mortgage</td><td>-</td><td>3.5%<br> (30 years)</td>
<td>$250,001 - $500,000</td><td>Wells Fargo <div class="muted">Casper, WY</div></td>
<td>{_NO_COMMENT}</td></tr>""",
    "8": f"""<tr><td></td><td>1</td><td>Jan 2015 to present</td><td>Director</td>
<td>A museum <div class="muted">Oxford, UK</div></td><td>Firm</td><td>{_NO_COMMENT}</td></tr>""",
    "9": f"""<tr><td></td><td>1</td><td>Jul 2009</td><td>A press <div class="muted">Oxford, UK</div>
</td><td>Royalty Agreement</td><td>For a book</td><td>{_NO_COMMENT}</td></tr>""",
    "10": f"""<tr><td></td><td>1</td><td>Blue Yonder <div class="muted">Dallas, Texas</div>
<td>Software</td><td>{_NO_COMMENT}</td></tr>""",
}
"""By Part, the lines of both annual reports. The form leaves the second cell of Part 10 open."""


def _part(part: str, name: str, columns: tuple[tuple[str, str], ...]) -> str:
    header: str = "".join(f'<th scope="col">{html.escape(column)}</th>' for column, _ in columns)
    lines: str | None = _ROWS.get(part)
    answer: str = "" if part == "4a" else f"<strong> {'Yes' if lines else 'No'} </strong>"
    listed: str = f"<table><thead><tr>{header}</tr></thead><tbody>{lines}</tbody></table>"
    return f"""<section class="card"><h3 class="h4">Part {part}. {name}</h3><p>Any
 <button title="<b>help</b>">reportable</button>? {answer}</p>{listed if lines else ""}</section>"""


def _annual(amendment: str, filed: str, attached: str, comments: str) -> str:
    """The page of an annual report for 2015, with a line or more in all Parts but 4b."""
    parts: str = "".join(_part(part, *of) for part, of in PARTS.items())
    return f"""<title>eFD:
 Annual Report for 2015 - Toomey, Pat</title><main id="content"><h1>Annual Report for
 Calendar 2015 {amendment}</h1><h2 class="filedReport">The Honorable Patrick J Toomey (Senator)</h2>
<p>Filed {filed}</p><a href="javascript:window.print()">Print Report</a>
<label><input type="checkbox" name="filing_certified" checked="checked"/>I certify</label>
<label><input type="checkbox" name="filing_cannot_be_edited" checked="checked"/>Final</label>
<label><input type="checkbox" name="filing_omitted_assets" disabled="disabled"/>Omitted</label>
{parts}<section class="card"><h3 class="h4">Attachments & Comments</h3>{attached}{comments}
</section></main>"""


def _ptr(amendment: str, filed: str, comment: str) -> str:
    """The page of a PTR with two lines: an exchange of shares, and a bond bought."""
    names = ("&#35;", "Transaction Date", "Owner", "Ticker", "Asset Name", "Asset Type", "Type")
    header: str = "".join(f'<th scope="col">{name}</th>' for name in (*names, "Amount", "Comment"))
    return f"""<title>eFD: Periodic Transaction Report</title><main id="content"><h1>Periodic
 Transaction Report for 02/10/2015 {amendment}</h1><h2 class="filedReport">The Honorable Patrick J
 Toomey (Senator)</h2><p>Filed {filed}</p>
<label><input type="checkbox" name="filing_certified" checked="checked"/>I certify</label>
<label><input type="checkbox" name="filing_cannot_be_edited" checked="checked"/>Final</label>
<ul><li>(2 transactions total)</li> <li>1 Self</li> <li>0 Joint</li> <li>0 Spouse</li>
<li>1 Dependent Child</li></ul>
<table><thead><tr class="header">{header}</tr></thead><tbody><tr><td>2</td><td> 01/15/2015 </td>
<td>Self</td><td>-- <br/> <a href="https://finance.yahoo.com/quote/T" target="_blank">T</a></td>
<td>Time Warner (Exchanged) <br/> AT&amp;T Inc. (Received)</td><td>Stock</td><td>Exchange</td>
<td>Over $50,000,000</td><td>--</td></tr>
<tr><td>1</td><td>01/14/2015</td><td>Child</td><td>--</td><td>Penn Turnpike <div class="text-muted">
<em>Rate/Coupon:</em> 5.0%<br> <em>Matures:</em> 12/01/29</div></td><td></td><td>Purchase</td>
<td>$1,001 - $15,000</td><td>{comment}</td></tr></tbody></table></main>"""


_PAGES: Final[Mapping[str, str]] = {
    f"ptr/{TRADES}": _ptr("", "02/10/2015 @ 9:36 PM", "--"),
    f"ptr/{RETRADED}": _ptr("(Amendment 1)", "03/02/2015 @ 1 PM", "My son&#x27;s"),
    f"annual/{ORIGINAL}": _annual(
        "", "05/16/2016 @ 9 AM", "<em>No attachments added.</em>", "<em>No comments added.</em>"
    ),
    f"annual/{AMENDED}": _annual(
        "(Amendment 1)",
        "08/13/2016 @ 7:02 PM",
        f"""<table><caption>List of supporting documents for this report.</caption><tbody><tr><td>
<a href="{_GIFTS}?Signature=x&amp;Expires=1" target="_blank">Gifts.pdf</a> </td>
<td>08/12/2016 @ 12:05 AM</td></tr></tbody></table>""",
        '<div><h4 class="h5">Comments</h4> Sold in\n May &amp; June. </div>',
    ),
    f"paper/{PAPER}": f"""<main id="content"><h1>Filing Document - Print View</h1>
<img class="filingImage" src="{_IMAGE}" alt="" /><strong>Page 1 of 1</strong></main>""",
    f"extension-notice/regular/{NOTICE}": """<main id="content"><h1>Annual Report for 2016 Due
 Date Extension 1</h1><p>Patrick J Toomey timely requested an extension of time for filing the
 annual Public Financial Disclosure Report.</p><p>Pursuant to section 101(g) of the Ethics in
 Government Act of 1978, as amended, a 90-day extension was granted and the new due date for the
 report is no later than August 13, 2017.</p></main>""",
}


def _rows(columns: pl.Schema, *rows: tuple[object, ...]) -> pl.DataFrame:
    return pl.DataFrame(rows, {**columns, **LINEAGE_SCHEMA}, orient="row")


def _listed(
    view: str, title: str, name: tuple[str, str], day: date, codes: str, *, run: datetime = RUN
) -> tuple[object, ...]:
    """A line of the list; ``codes`` are the filer's type, the report's and the state."""
    filer, report, *state = codes.split()
    about = (view.rpartition("/")[2], f"/search/view/{view}/", title, *name, "Senator", day)
    return (*about, filer, report, "".join(state) or None, day, run, run)


def _file(document_id: str, url: str, media: str, body: bytes, day: date) -> tuple[object, ...]:
    sha256: str = hashlib.sha256(body).hexdigest()
    return (document_id, url, media, len(body), sha256, 1, 1, body, day, RUN, RUN)


_TEXT: Final = pl.String()
RAW: Final[Mapping[str, pl.DataFrame]] = {
    table("raw", "senate.financial_disclosures", name): rows
    for name, rows in {
        "searches": _rows(
            pl.Schema({"facet": _TEXT, "code": _TEXT, "label": _TEXT, "records_total": pl.Int64()}),
            *(
                (*of, RUN.date(), RUN, RUN)
                for of in (
                    ("all", "", "", 7),
                    ("filer_type", "4", "Candidate", 1),
                    ("filer_type", "5", "Former Senator", 6),
                    ("report_type", "7", "Annual", 3),
                    ("report_type", "10", "Due Date Extension", 1),
                    ("report_type", "11", "Periodic Transactions", 3),
                    ("report_type", "14", "Blind Trusts", 0),
                    ("state", "PA", "Pennsylvania", 6),
                )
            ),
        ),
        "reports": _rows(
            pl.Schema(
                {
                    **dict.fromkeys(
                        ("report_id", "path", "title", "first_name", "last_name", "office"), _TEXT
                    ),
                    "date_filed": pl.Date(),
                    **dict.fromkeys(("filer_type_code", "report_type_code", "state_code"), _TEXT),
                }
            ),
            _listed(f"ptr/{TRADES}", "Periodic Transaction Report for 02/11/2015",
                    ("Patrick J", "Toomey"), date(2015, 2, 10), "5 11 PA"),
            _listed(f"ptr/{RETRADED}", "Periodic Transaction Report for 02/10/2015 (Amendment 1)",
                    ("Patrick J", "Toomey"), date(2015, 3, 2), "5 11 PA"),
            _listed(f"annual/{ORIGINAL}", "Annual Report for CY 2015 ", ("Patrick J", "Toomey"),
                    date(2016, 5, 16), "5 7 PA"),
            _listed(f"annual/{AMENDED}", "Annual Report for CY 2015 (Amendment 1)",
                    ("Patrick J ", "Toomey,"), date(2016, 8, 13), "5 7 PA"),
            _listed(f"paper/{PAPER}", "Periodic Transaction Report for 03/04/2014",
                    ("PATRICK J", "TOOMEY"), date(2014, 3, 4), "5 11 PA"),
            _listed(f"extension-notice/regular/{NOTICE}",
                    "Annual  Report for 2016 Due Date Extension 1", ("Patrick J", "Toomey"),
                    date(2017, 5, 2), "5 10 PA"),
            _listed(f"annual/{GONE}", "Candidate Report ", ("Lucas T", "Kunce, Jr."),
                    date(2021, 5, 17), "4 7"),
            _listed(f"paper/{DELISTED}", "Blind Trust", ("PATRICK J", "TOOMEY"),
                    date(2013, 1, 2), "5 14 PA", run=BEFORE),
        ),
        "report_pages": _rows(
            pl.Schema(dict.fromkeys(("report_id", "url", "html"), _TEXT)),
            *(
                (view.rpartition("/")[2], f"{HOST}/search/view/{view}/", page, day, RUN, RUN)
                for (view, page), day in zip(
                    _PAGES.items(),
                    (date(2015, 2, 10), date(2015, 3, 2), date(2016, 5, 16), date(2016, 8, 13),
                     date(2014, 3, 4), date(2017, 5, 2)),
                    strict=True,
                )
            ),
        ),
        "reports_not_opened": _rows(
            pl.Schema(dict.fromkeys(("report_id", "url", "answer"), _TEXT)),
            (GONE, f"{HOST}/search/view/annual/{GONE}/", "302 /search/",
             date(2021, 5, 17), RUN, RUN),
        ),
        "documents": _rows(
            COLUMNS,
            _file(f"paper/{PAPER}/1", _IMAGE, "image/gif", b"GIF89a", date(2014, 3, 4)),
            _file(f"attachment/{AMENDED}/gifts.pdf", _GIFTS, "application/pdf",
                  pdf(["A watch"]), date(2016, 8, 13)),
        ),
    }.items()
}  # fmt: skip
