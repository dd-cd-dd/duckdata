"""What the page of one eFD report says of itself: its heading, who filed it and when, its files.

Four layouts, told apart by the address: an annual report, a periodic transaction report (PTR), a
notice that a due date was extended, and the viewer of a report filed on paper, which says nothing
but where its images are. The parts of an annual report are not taken apart: their words are in
``Page.report_text``. The trades of a PTR are, in ``_ptrs``.
"""

import html
import re
from datetime import date, datetime, time
from typing import Final, Literal, NamedTuple

from dd_scrape.senate.financial_disclosures import files_of

type FileKind = Literal["page_image", "attachment"]

CUT: Final = re.compile(
    r"<!--.*?-->|<(style|script)\b.*?</\1>|<a [^>]*window\.print\(\).*?</a>", re.DOTALL
)
"""What is no part of a report: comments, styles and the button that prints it."""
TAG: Final = re.compile(r"""</?[A-Za-z](?:"[^"]*"|'[^']*'|[^'">])*>""")
"""An attribute may hold tags of its own: those of the help texts do."""
LINE: Final = re.compile(r"</(?:tr|p|h\d|li|label|caption)>")
"""The end of a line. A cell ends in a tab, and a break within one is a space."""
BOX: Final = re.compile(r'<input type="checkbox" name="(\w+)"([^>]*)>')
CLOCK: Final = re.compile(r"(\d\d/\d\d/\d{4}) @ (\d{1,2})(?::(\d\d))? ([AP]M)")
"""``12/20/2017 @ 3:27 PM``; ``3 PM`` on the hour."""
CANDIDACY: Final = re.compile(
    r"State of Candidacy:(?: ([A-Z]{2}))? \| Candidacy Commenced:(?: (\d\d/\d\d/\d{4}))?"
)
NOTICE: Final = re.compile(
    r"(.+) timely requested an extension of time for filing the annual Public Financial "
    r"Disclosure Report\. Pursuant to section 101\(g\) of the Ethics in Government Act of 1978, as "
    r"amended, a (\d+)-day extension was granted and the new due date for the report is no later "
    r"than ([A-Z][a-z]+ \d{1,2}, \d{4})\."
)
COMMENTS: Final = re.compile(
    r"(?:<h4 class=\"h5\">Comments</h4>(.*?)</div>|No comments added\.)", re.DOTALL
)


class File(NamedTuple):
    """A file the page of a report shows."""

    document_id: str
    report_id: str
    file_kind: FileKind
    file_no: int
    file_title: str | None
    added_at: datetime | None
    url: str


class Page(NamedTuple):
    """What the page of one report says: None where its layout has no such thing."""

    report_id: str
    heading: str
    page_year: int | None = None
    """The year in the title of the window, or in the heading of a notice."""
    filed_at: datetime | None = None
    """By the clock of the page, which names no zone."""
    name_on_page: str | None = None
    office_on_page: str | None = None
    candidacy_state_code: str | None = None
    candidacy_date: date | None = None
    filing_certified: bool | None = None
    filing_cannot_be_edited: bool | None = None
    filing_omitted_assets: bool | None = None
    filer_comments: str | None = None
    extension_days: int | None = None
    new_due_date: date | None = None
    report_text: str | None = None
    """A line for each paragraph and each row of a table, tabs between the cells of a row, ``[x]``
    or ``[ ]`` for a box."""


def words(markup: str) -> str:
    return " ".join(html.unescape(TAG.sub(" ", markup)).split())


def _clock(text: str) -> datetime:
    if not (m := CLOCK.fullmatch(text)):
        raise ValueError(f"no day and time: {text!r}")
    hour: int = int(m[2]) % 12 + (12 if m[4] == "PM" else 0)
    return datetime.combine(date.strptime(m[1], "%m/%d/%Y"), time(hour, int(m[3] or 0)))


def read_page(report_id: str, path: str, page: str) -> tuple[Page, list[File]]:
    """What ``page``, the HTML at ``path``, says and shows; a ``ValueError`` if laid out anew."""
    kind: str = path.split("/")[3]
    main: str = CUT.sub("", page.partition('id="content"')[2].partition("</main>")[0])
    main = main[main.index("<h1") :]
    heading: str = words(main.partition("</h1>")[0])
    files: list[File] = [
        File(file.id, report_id, "page_image", n, None, None, file.url)
        for n, file in enumerate(files_of(path, page, date.min)[0], 1)
    ]
    if kind == "paper":
        return Page(report_id, heading), files
    boxes: dict[str, bool] = {name: 'checked="checked"' in rest for name, rest in BOX.findall(main)}
    flat: str = BOX.sub(lambda box: "[x] " if boxes[box[1]] else "[ ] ", " ".join(main.split()))
    flat = LINE.sub("\n", re.sub(r"</t[dh]>", "\t", flat))
    lines: list[str] = []
    for line in html.unescape(TAG.sub(" ", flat)).split("\n"):
        cells: list[str] = [" ".join(cell.split()) for cell in line.split("\t")]
        if any(cells):
            lines.append("\t".join(cells[:-1] if len(cells) > 1 else cells))
    text: str = "\n".join(lines)
    if kind == "extension-notice":
        notice = NOTICE.fullmatch(" ".join(lines[1:]))
        year = re.search(r" Report for (\d{4}) Due Date Extension \d+$", heading)
        if not notice or not year:
            raise ValueError(f"{path}: another notice: {text!r}")
        return Page(
            report_id,
            heading,
            page_year=int(year[1]),
            name_on_page=notice[1],
            extension_days=int(notice[2]),
            new_due_date=date.strptime(notice[3], "%B %d, %Y"),
            report_text=text,
        ), files
    filer = re.fullmatch(r"(.+?)(?: \(([^()]+)\))?", lines[1])
    candidacy = CANDIDACY.fullmatch(lines[2])
    filed: str = lines[3 if candidacy else 2]
    asked: set[str] = {"filing_certified", "filing_cannot_be_edited"}
    if kind == "annual":
        asked.add("filing_omitted_assets")
    window = re.match(
        r"eFD: Annual Report for (\d{4}) -",
        words(page.partition("<title>")[2].partition("</title>")[0]),
    )
    comments = COMMENTS.search(main.rpartition("Attachments & Comments")[2])
    if (
        not filer
        or not filed.startswith("Filed ")
        or set(boxes) != asked
        or (kind == "annual") != bool(window)
        or (kind == "annual") != bool(comments)
    ):
        raise ValueError(f"{path}: laid out otherwise than known: {lines[:5]}")
    if files:  # of a report filed online: its attachments, each with a title and a time
        listed: str = main.partition("List of supporting documents")[2].partition("</table>")[0]
        rows: list[tuple[str, str]] = re.findall(
            r"<a\b[^>]*>(.*?)</a>\s*</td>\s*<td>(.*?)</td>", listed, re.DOTALL
        )
        files = [
            file._replace(
                file_kind="attachment", file_title=words(title), added_at=_clock(words(added))
            )
            for file, (title, added) in zip(files, rows, strict=True)
        ]
    return Page(
        report_id,
        heading,
        page_year=int(window[1]) if window else None,
        filed_at=_clock(filed.removeprefix("Filed ")),
        name_on_page=filer[1],
        office_on_page=filer[2],
        candidacy_state_code=candidacy[1] if candidacy else None,
        candidacy_date=date.strptime(candidacy[2], "%m/%d/%Y")
        if candidacy and candidacy[2]
        else None,
        filing_certified=boxes["filing_certified"],
        filing_cannot_be_edited=boxes["filing_cannot_be_edited"],
        filing_omitted_assets=boxes.get("filing_omitted_assets"),
        filer_comments=words(comments[1]) or None if comments and comments[1] else None,
        report_text=text,
    ), files
