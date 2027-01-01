"""Writing ``lake.data.house.foreign_travel``: every table from one lake snapshot, checked, at once.

A day's reports come from the Record's own text where there is one and from the Clerk's copy where
there is not; the other printings of a report are kept in ``printings`` and ``text_lines``. The
checks, and what to do when one refuses:
``docs/knowledge-base/house/foreign_travel/clean_tables.md``.
"""

import re
from calendar import monthrange
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Final, Literal, NamedTuple

import duckdb
import polars as pl
from loguru import logger

from dd_clean._documents import documents_table, pages_table, write_documents
from dd_clean._lake import Table
from dd_clean._polars import read, refuse, replace_together, snapshot, unique_key
from dd_clean.house.foreign_travel import _tables as t
from dd_clean.house.foreign_travel._lines import (
    Heading,
    Line,
    committee_code,
    name_of,
    read_heading,
    read_rows,
)
from dd_clean.house.foreign_travel._texts import (
    COSTS,
    MONTHS,
    Money,
    Period,
    Report,
    Text,
    read_text,
)
from duckdata import LINEAGE

type Lineage = tuple[date, datetime, datetime]
type Cells = tuple[object, ...]
"""A row of a table, in the order of its columns."""

DATASET: Final = "house.foreign_travel"
_MILITARY: Final = re.compile(
    r"\bmil\w*t\w*ry?\b|\bmil+iary|\bmil ?air|\bDOD\b|Department of Defense|government aircraft",
    re.IGNORECASE,
)
"""A footnote to the cost of transport that says it was the military's, as often misspelt."""
_SCANNED: Final = re.compile(
    r"REPORTS? OF EXPENDITURES? (?:FO ?R|OF) (?:OFFICIAL )?FOREIGN (?:TRAVEL|CURRENC)"
    r"(?!.{0,40}INCURRED).{0,420}?(?:\b(?:19\d\d|19 \d\d)(?!\d\d)(?:.{1,3}Continued)?"
    r"|(?=Name of Member|Name and country|\bDate\b|Per diem))",
    re.IGNORECASE | re.DOTALL,
)
"""A heading in the text of a scanned page, up to the year that ends it."""


class File(NamedTuple):
    """A text file of a day's reports."""

    name: str
    url: str
    media_type: str
    encoding: str
    bytes: int
    sha256: str
    content: str
    printed: date
    lineage: Lineage
    text: Text


class Known(NamedTuple):
    """A report, as the text that it is taken from has it."""

    report_id: str
    number: int
    file: File
    report: Report
    heading: Heading
    lines: list[Line]
    totals: list[Cells]
    """Without ``report_id`` and the lineage."""
    statuses: list[str]


def _letters(text: str) -> str:
    """``text`` as it compares: two printings differ in blanks, stops and case."""
    return re.sub(r"[^a-z0-9]", "", text.lower().replace("--continued", ""))


def _rows_of(report: Report) -> tuple[Cells, ...]:
    """What the table of ``report`` says, to compare two printings."""
    return tuple(
        (_letters(row.label), row.arrival, _letters(row.country), *(m.amount for m in row.money))
        for row in report.rows
        if not row.empty
    )


def _unread(money: Sequence[Money]) -> str | None:
    """The cells that hold figures but no amount, each after the column it is in."""
    names: list[str] = [f"{cost}_{in_}" for cost in COSTS for in_ in ("foreign", "usd")]
    return (
        "; ".join(f"{n}: {m.unread}" for n, m in zip(names, money, strict=True) if m.unread) or None
    )


def spent_on(line: Line) -> float | None:
    """The dollars of a line: of its three costs, or its total where none of them is printed.

    Or where the total shows one of them to have a digit too many or its point lost: 1,600,000 and
    6,845.60, which make 8,445.60.
    """
    parts: list[float] = [m.amount for m in line.row.money[1:6:2] if m.amount is not None]
    total: float | None = line.row.money[7].amount
    if not parts:
        return total
    added: float = round(sum(parts), 2)
    for part in parts if total and added > total else []:
        meant: float = round(part - (added - (total or 0.0)), 2)
        if meant >= 1 and (
            any(abs(part / 10**places - meant) < 1.01 for places in (1, 2, 3))
            or re.fullmatch(rf"\d{{1,2}}0*{re.escape(f'{meant:.2f}')}", f"{part:.2f}")
        ):
            return total
    return added


def _sums(lines: Sequence[Line]) -> list[float]:
    """The dollars of ``lines``: of each of the four columns as printed."""
    return [round(sum(line.row.money[n].amount or 0.0 for line in lines), 2) for n in (1, 3, 5, 7)]


def _known(file: File, report: Report, number: int) -> Known:
    """``report`` read, each printed total compared with the lines above it.

    A total is taken for that of the lines since the one before, or of all above it, whichever it is
    nearer to. It agrees to a dollar, as some are rounded.
    """
    heading: Heading = read_heading(report.heading, file.printed)
    near: Period = heading.period or (file.printed - timedelta(days=150), file.printed)
    if near[0] > file.printed or (file.printed - near[1]).days > 1000:  # a misprint: 1977
        near = (file.printed - timedelta(days=150), file.printed)
    lines, totals = read_rows(report.rows, near, file.printed)
    compared: list[Cells] = []
    statuses: list[str] = []
    for no, total in enumerate(totals, 1):
        usd: list[float | None] = [m.amount for m in total.row.money[1::2]]
        # a few rows are set a column to the left
        printed: list[float | None] = usd if any(usd) else [m.amount for m in total.row.money[::2]]
        section, whole = lines[total.first_line : total.lines], lines[: total.lines]
        ranked: list[tuple[int, float, str, list[float]]] = []
        for covers, of in (("report", whole), ("section", section)):
            sums: list[float] = _sums(of)
            off: list[float] = [abs(p - s) for p, s in zip(printed, sums, strict=True) if p]
            grand: bool = (
                bool(printed[3])
                and min(
                    abs((printed[3] or 0.0) - sums[3]), abs((printed[3] or 0.0) - sum(sums[:3]))
                )
                < 1.01
            )
            rank: int = 0 if all(o < 1.01 for o in off) else 1 if grand else 2
            ranked.append((rank, sum(off), covers, sums))
        rank, _, covers, sums = min(ranked, key=lambda of: of[:2])
        status: str = (
            "agrees", "grand total agrees", "differs"
        )[rank] if any(printed) else "blank"  # fmt: skip
        statuses.append(status)
        first: int = 1 if covers == "report" else total.first_line + 1
        compared.append(
            (
                *(no, total.row.label, covers),
                *((first, total.lines) if total.lines >= first else (None, None)),
                status,
                *(m.amount for m in total.row.money),
                *sums,
                _unread(total.row.money),
                total.row.first_line,
            )
        )
    final: int = max((n for n, status in enumerate(statuses) if status != "blank"), default=0)
    compared = [  # a total is of the whole report where no other follows
        (*of[:2], "section" if n < final else of[2], *of[3:]) for n, of in enumerate(compared)
    ]
    return Known(
        f"{file.printed:%Y-%m-%d}-{number:02d}",
        *(number, file, report, heading, lines, compared, statuses),
    )


def _whole(totals: Sequence[Cells]) -> float | None:
    """The US dollars that the totals of a report give for all of it, if they do.

    The last of them, and where that is of a part, those of the parts before it too: some reports
    are two tables, each with its total.
    """
    dollars: float = 0.0
    until: int | None = None
    for _, _, _, first, last, *_, amount in reversed([total[:14] for total in totals]):
        if not isinstance(amount, float) or not amount or until not in {None, last}:
            continue
        dollars += amount
        if not isinstance(first, int) or first == 1:
            return round(dollars, 2)
        until = first - 1
    return None


def _match(files: Sequence[File]) -> tuple[list[Known], list[Cells]]:
    """Every report once, and where each was printed.

    Of the Record's own texts first, then of the Clerk's. A printing is of the report of its day
    with the same rows, or else with the same heading; or of one of the year around it with the
    same of both, as some of the Clerk's files hold the section of another day than they say. The
    Clerk's copies of 1998 cut long headings off.
    """
    known: list[Known] = []
    by_day: defaultdict[date, list[Known]] = defaultdict(list)
    printings: list[Cells] = []
    for file in files:
        record: bool = file.name.startswith("CREC-")
        copies: dict[int, tuple[Known, str]] = {}
        shown = [(_letters(r.heading), _rows_of(r)) for r in file.text.reports]
        near: list[Known] = [
            k
            for days in sorted([0] if record else range(-366, 367), key=abs)
            for k in by_day.get(file.printed + timedelta(days=days), [])
        ]
        taken: set[str] = set()
        for rule in ("same", "heading differs", "rows differ"):
            for n, (heading, rows) in enumerate(shown):
                if n in copies:
                    continue
                for k in near:
                    whole: str = _letters(k.report.heading)
                    alike: bool = whole == heading
                    equal: bool = _rows_of(k.report) == rows
                    today: bool = k.file.printed == file.printed
                    if k.report_id not in taken and (
                        (alike and equal)
                        if rule == "same"
                        else (equal and today and (bool(rows) or whole.startswith(heading)))
                        if rule == "heading differs"
                        else (alike and today and not record)
                    ):
                        copies[n] = (k, rule)
                        taken.add(k.report_id)
                        break
        for n, report in enumerate(file.text.reports):
            of, agreement = copies.get(n, (None, "kept"))
            if of is None:
                day: list[Known] = by_day[file.printed]
                of = _known(file, report, len(day) + 1)
                day.append(of)
                known.append(of)
            printings.append(
                (
                    *(file.name, n + 1, report.first_line, report.last_line, report.heading),
                    *(of.report_id, agreement, *file.lineage),
                )
            )
    return known, printings


class Followed(NamedTuple):
    """How reports follow on each other."""

    earlier: Mapping[str, tuple[str, Literal["replaces", "adds to"]]]
    """By ``report_id``, the last report before it that it replaces or else adds to."""
    replaced: Mapping[str, set[int]]
    """By ``report_id``, the places of the lines that a later report prints again."""
    elsewhere: Mapping[tuple[str, int], str]
    """By ``report_id`` and place of a visit, the first other report that has it too."""
    gone: set[str]
    """The reports that a later one replaces."""


def _follow(known: Sequence[Known]) -> Followed:
    """Which lines a later report takes the place of, and which another has as well.

    Headings do not tell: many a report headed as amended has only what is new, and others are
    printed again without a word. So a visit is the same where the person, the country and the day
    of arrival are. A later report of the same committee, or of a delegation both, that has half the
    visits of an earlier one or more is that report printed whole again, and replaces it. One of the
    same body and period that has fewer replaces the lines it repeats and adds the rest.
    """

    def said(line: Line) -> Cells:
        where: Cells = (_letters(line.row.country), line.arrival or line.row.arrival)
        cost: Cells = (_letters(line.item), spent_on(line)) if line.kind == "cost" else ()
        return (_letters(name_of(line.traveler)), *where, *cost)

    in_order: list[Known] = sorted(  # an amended report may be set above the one it amends
        known, key=lambda k: (k.file.printed, k.heading.amended, k.number)
    )
    lines: dict[str, list[Cells]] = {k.report_id: [said(x) for x in k.lines] for k in in_order}
    visits: dict[str, set[Cells]] = {  # those with a day, as two without one may be any two
        k.report_id: {said(x) for x in k.lines if x.kind == "visit" and x.arrival} for k in in_order
    }
    holders: defaultdict[Cells, list[str]] = defaultdict(list)
    committee: dict[str, str | None] = {k.report_id: committee_code(k.heading) for k in in_order}
    printed: dict[str, date] = {k.report_id: k.file.printed for k in in_order}
    same_form: defaultdict[Cells, list[str]] = defaultdict(list)
    earlier: dict[str, tuple[str, Literal["replaces", "adds to"]]] = {}
    replaced: defaultdict[str, set[int]] = defaultdict(set)
    gone: set[str] = set()
    for k in in_order:
        later: str = k.report_id
        form: Cells = (
            committee[later] or _letters(k.heading.body),
            k.heading.period or _letters(k.heading.period_printed),
        )
        shared: Counter[str] = Counter(of for visit in visits[later] for of in holders[visit])
        for of in sorted({*shared, *same_form[form]} - gone):
            if committee[of] != committee[later] or (printed[later] - printed[of]).days > 1000:
                continue
            repeated: set[Cells] = set(lines[later])
            whole: bool = (
                2 * shared[of] >= len(visits[of]) if visits[of] else repeated >= set(lines[of])
            )
            if whole or of in same_form[form]:
                if whole or earlier.get(later, ("", ""))[1] != "replaces":
                    earlier[later] = (of, "replaces" if whole else "adds to")
                replaced[of] |= {n for n, line in enumerate(lines[of]) if whole or line in repeated}
                gone |= {of} if whole else set()
        same_form[form].append(later)
        for visit in visits[later]:
            holders[visit].append(later)
    still: dict[tuple[str, int], Cells] = {
        (k.report_id, n): said(line)
        for k in in_order
        for n, line in enumerate(k.lines)
        if line.kind == "visit" and line.arrival and n not in replaced[k.report_id]
    }
    current: defaultdict[Cells, list[str]] = defaultdict(list)
    for (report_id, _), visit in still.items():
        current[visit].append(report_id)
    elsewhere: dict[tuple[str, int], str] = {
        place: next(of for of in current[visit] if of != place[0])
        for place, visit in still.items()
        if len(set(current[visit])) > 1
    }
    return Followed(earlier, replaced, elsewhere, gone)


def _signer(signature: str) -> tuple[str | None, str | None, date | None]:
    """Name, title and day of ``HON. DAVE CAMP, Chairman, Jan. 13, 2011.``, as far as they stand."""
    signed: date | None = None
    who: str = signature
    for day in re.finditer(r"\b([A-Za-z]{3})[a-z]*\.?,? (\d{1,2})[,.]? +(\d{4})\b", signature):
        month: int = MONTHS.get(day[1].upper(), 0)
        if month and 1 <= int(day[2]) <= monthrange(int(day[3]), month)[1]:
            signed, who = date(int(day[3]), month, int(day[2])), signature[: day.start()]
    parts: list[str] = [
        p for p in re.split(r"[,;]\s*", who.strip(" ,.-")) if re.search(r"[A-Za-z]", p)
    ]
    if not parts:
        return None, None, signed
    of: re.Pattern[str] = re.compile(r"(?:JR|SR|I{1,3}|IV|M\.?D)\b", re.IGNORECASE)
    named: int = 1 + (len(parts) > 1 and bool(of.match(parts[1])))
    return ", ".join(parts[:named]), ", ".join(parts[named:]) or None, signed


def _scanned(pages: pl.DataFrame) -> list[Cells]:
    """The headings of reports in the text of scanned pages, whose effective day is the Record's."""
    rows: list[Cells] = []
    for document_id, page_no, text, *lineage in pages.iter_rows():
        for n, found in enumerate(_SCANNED.finditer(text), 1):
            words: str = re.sub(r"[\xad·]\s+", "", found[0])  # a word broken at the line's end
            words = re.sub(r"(?<=BETWEEN)\s*\.\s*", " ", words)
            words = re.sub(
                *(r"(?<=\b19) (?=\d\d\b)| (?=,)|(?<=\bFO) (?=R\b)", "", " ".join(words.split()))
            )
            of: Heading = read_heading(words.upper(), lineage[0])
            start, end = of.period or (None, None)
            rows.append(
                (
                    *(document_id, page_no, n, lineage[0], words, of.body.rstrip(" .") or None),
                    *(of.body_kind, committee_code(of), of.period_printed or None, start, end),
                    *lineage,
                )
            )
    return rows


def _frame(target: Table, rows: Sequence[Cells]) -> pl.DataFrame:
    return pl.DataFrame(rows, target.schema.to_polars(), orient="row")


def _check(built: Mapping[str, tuple[Table, pl.DataFrame]], files: Sequence[File]) -> None:
    """``CheckError`` for a build that lost a line, a report or a link, or read a table wrong."""
    for target, rows in built.values():
        unique_key(target.name, target.key, rows.lazy())
        for column in set(target.schema.names()) - target.nullable:
            refuse(
                target.name,
                "not_null",
                f"{column} is set.",
                rows.lazy().filter(pl.col(column).is_null()),
            )
    reports, lines, totals = (
        built[name][1].lazy() for name in ("reports", "travel_lines", "report_totals")
    )
    ends: dict[str, str] = {"crlf": "\r\n", "lf": "\n"}
    sent: dict[str, tuple[str, str]] = {file.name: (file.encoding, file.sha256) for file in files}
    wrong: list[str] = []
    for name, end, printed in (
        built["text_files"][1]
        .select("text_filename", "line_ending")
        .join(
            built["text_lines"][1]
            .group_by("text_filename", maintain_order=True)
            .agg(pl.col("line_text")),
            on="text_filename",
        )
        .iter_rows()
    ):
        encoding, digest = sent[name]
        if sha256(ends[end].join(printed).encode(encoding)).hexdigest() != digest:
            wrong.append(name)
    refuse(
        t.TEXT_LINES.name,
        "lines_rebuild_files",
        "the lines of a file put together are its bytes.",
        pl.LazyFrame({"text_filename": wrong}, {"text_filename": pl.String()}),
    )
    refuse(
        t.REPORTS.name,
        "one_kept_printing",
        "each report is kept from one printing.",
        built["printings"][1]
        .lazy()
        .group_by("report_id")
        .agg(kept=(pl.col("agreement") == "kept").sum())
        .filter(pl.col("kept") != 1),
    )
    refuse(
        t.TRAVEL_LINES.name,
        "stays_in_order",
        "99 in 100 departures are not before the arrival.",
        lines.select(right=(pl.col("departure_date") >= pl.col("arrival_date")).mean()).filter(
            pl.col("right") < 0.99
        ),
    )
    refuse(
        t.TRAVEL_LINES.name,
        "travel_before_print",
        "99 in 100 arrivals are of the three years before the day of the Record.",
        lines.filter(pl.col("arrival_date").is_not_null())
        .select(
            right=(pl.col("printed_date") - pl.col("arrival_date"))
            .dt.total_days()
            .is_between(0, 1100)
            .mean()
        )
        .filter(pl.col("right") < 0.99),
    )
    refuse(
        t.TEXT_FILES.name,
        "headings_read",
        "of a hundred headings in the texts, one at most heads no table that was found.",
        built["text_files"][1]
        .lazy()
        .select(pl.col("report_count", "unread_headings").sum())
        .filter(pl.col("unread_headings") * 100 > pl.col("report_count")),
    )
    refuse(
        t.REPORT_TOTALS.name,
        "totals_agree",
        "eight in ten printed totals or more are what the lines above them add up to.",
        totals.filter(pl.col("status") != "blank")
        .select(agree=(pl.col("status") != "differs").mean(), totals=pl.len())
        .filter(pl.col("agree") < 0.8),
    )
    refuse(
        t.TRAVEL_LINES.name,
        "amounts_read",
        "of a thousand lines, five at most hold an amount that could not be read.",
        lines.select(unread=pl.col("unread_amounts").is_not_null().mean()).filter(
            pl.col("unread") > 0.005
        ),
    )
    refuse(
        t.REPORTS.name,
        "reports_add_up",
        "the dollars of a report are those of its lines.",
        lines.group_by("report_id")
        .agg(pl.col("spent_usd").sum(), lines=pl.len())
        .join(reports, on="report_id", how="full", coalesce=True)
        .filter(
            (pl.col("spent_usd").fill_null(0) - pl.col("spent_usd_right")).abs().gt(0.01)
            | (pl.col("lines").fill_null(0) != pl.col("line_count"))
            | pl.col("spent_usd_right").is_null()
        ),
    )


def _texts(
    files: Sequence[File], printings: Sequence[Cells]
) -> list[tuple[Table, pl.DataFrame | list[Cells]]]:
    """``text_files`` and ``text_lines``, each line with the report it is a printing of."""
    text_files: list[Cells] = []
    of_line: dict[str, dict[int, str]] = defaultdict(dict)
    for name, _, first, last, _, report_id, *_ in printings:
        if isinstance(name, str) and isinstance(first, int) and isinstance(last, int):
            of_line[name] |= dict.fromkeys(range(first, last + 1), str(report_id))
    text_lines: list[pl.DataFrame] = []
    for file in files:
        top: str = "\n".join(file.text.lines[:30])
        issue = re.search(r"\[(Congressional Record[^\]]*)\]", top)
        pages = re.search(r"\[Pages? ([^\]]*)\]", top)
        text_files.append(
            (
                *(file.name, "record" if file.name.startswith("CREC-") else "clerk", file.printed),
                *(file.url, file.media_type, file.encoding, file.bytes, file.sha256),
                *(" ".join(issue[1].split()) if issue else None, pages[1] if pages else None),
                "crlf" if "\r\n" in file.content else "lf",
                *(len(file.text.lines), len(file.text.reports), len(file.text.stray_headings)),
                *file.lineage,
            )
        )
        held: dict[int, str] = of_line[file.name]
        text_lines.append(
            _frame(
                t.TEXT_LINES,
                [
                    (file.name, no, kind, held.get(no), line, *file.lineage)
                    for no, (line, kind) in enumerate(
                        zip(file.text.lines, file.text.kinds, strict=True), 1
                    )
                ],
            )
        )
    return [(t.TEXT_FILES, text_files), (t.TEXT_LINES, pl.concat(text_lines))]


def _reports(
    known: Sequence[Known], printings: Sequence[Cells], urls: Mapping[str, str]
) -> list[tuple[Table, pl.DataFrame | list[Cells]]]:
    """The tables of what the reports say, with ``urls`` those of the PDFs by ``document_id``.

    A report's PDF is that of the first of its ``printings`` that has one.
    """
    pdfs: dict[object, str] = {}
    for name, _, _, _, _, report_id, *_ in printings:
        if (pdf := re.sub(r"\.\w+$", ".pdf", str(name))) in urls:
            pdfs.setdefault(report_id, pdf)
    reports: list[Cells] = []
    travel: list[Cells] = []
    totals: list[Cells] = []
    notes: list[Cells] = []
    followed: Followed = _follow(known)
    for k in known:
        code: str | None = committee_code(k.heading)
        body: str | None = k.heading.body or None
        start, end = k.heading.period or (None, None)
        gone: set[int] = followed.replaced.get(k.report_id, set())
        footnotes: dict[str, str] = dict(reversed(k.report.notes))
        marked: Counter[str] = Counter()
        spent: list[float] = []
        for place, line in enumerate(k.lines):
            money: tuple[Money, ...] = line.row.money
            marks: list[str] = list(
                dict.fromkeys(
                    (
                        *(*line.row.label_marks, *line.row.country_marks),
                        *(mark for m in money for mark in m.marks),
                    )
                )
            )
            marked.update(marks)
            dollars: float | None = spent_on(line)
            spent.append(dollars or 0.0)
            by: str = " ".join(
                [
                    *(footnotes.get(mark, "") for m in money[2:4] for mark in m.marks),
                    money[3].words,
                    line.item,
                ]
            )
            said: list[str] = [line.remark, *(m.words for m in money[1::2])]
            travel.append(
                (
                    *(k.report_id, place + 1, line.kind, k.file.printed, body, code),
                    *(line.visit or None, line.traveler or None),
                    name_of(line.traveler) if line.traveler else None,
                    bool(re.match(r"Hon\b", line.traveler)),
                    *(line.item or None, line.row.arrival or None, line.row.departure or None),
                    *(line.arrival, line.departure, line.row.country or None),
                    *(m.amount for m in money),
                    dollars,
                    "; ".join(dict.fromkeys(m.words for m in money[::2] if m.words)) or None,
                    "; ".join(dict.fromkeys(filter(None, said))) or None,
                    *(_unread(money), bool(_MILITARY.search(by))),
                    *(marks, [footnotes.get(mark, "") for mark in marks]),
                    *(place not in gone, followed.elsewhere.get((k.report_id, place))),
                    *(line.row.first_line, line.row.last_line),
                    *k.file.lineage,
                )
            )
        totals += [(k.report_id, *total, *k.file.lineage) for total in k.totals]
        notes += [
            (k.report_id, n, mark or None, words, marked[mark] if mark else 0, *k.file.lineage)
            for n, (mark, words) in enumerate(k.report.notes, 1)
        ]
        statuses: list[str] = [status for status in k.statuses if status != "blank"]
        whole: float | None = _whole(k.totals)
        document_id: str | None = pdfs.get(k.report_id)
        name, title, signed = _signer(k.report.signature)
        before, relation = followed.earlier.get(k.report_id, (None, None))
        sums: list[float] = _sums(k.lines)
        reports.append(
            (
                *(k.report_id, k.file.printed, k.number, k.report.heading, body),
                *(k.heading.body_kind, code, k.heading.period_printed or None, start, end),
                *(k.heading.amended, before, relation, k.report_id not in followed.gone),
                *(name, title, signed, k.report.signature or None),
                "read" if k.lines else "nothing spent" if k.report.nothing_spent else "no lines",
                next(
                    (s for s in ("differs", "grand total agrees", "agrees") if s in statuses),
                    "none printed",
                ),
                len(k.lines),
                len({name_of(line.traveler) for line in k.lines if line.traveler}),
                *(*sums[:3], round(sum(spent), 2), whole),
                *(k.file.name, k.report.first_line, k.report.last_line, k.file.url),
                *(document_id, urls[document_id] if document_id else None),
                *k.file.lineage,
            )
        )
    return [
        (t.REPORTS, reports),
        (t.TRAVEL_LINES, travel),
        (t.REPORT_TOTALS, totals),
        (t.REPORT_NOTES, notes),
    ]


def build(con: duckdb.DuckDBPyConnection) -> Mapping[str, int]:
    """Replace the eleven tables of the dataset and bring its documents up to raw.

    Of what has landed: a crawl that is still under way leaves a build that lacks days, not one that
    is wrong. Documents already read are not read again.
    """
    version: int = snapshot(con)
    documents: dict[str, int] = write_documents(con, DATASET, workers=2)
    raw: dict[str, pl.DataFrame] = {
        of.name.rpartition(".")[2]: read(
            con, of, columns=of.schema.names(), version=version
        ).collect()
        for of in (t.SEARCHES, t.SEARCH_RESULTS, t.SECTIONS, t.REPORT_TEXTS)
    }
    urls: dict[str, str] = dict(
        read(con, documents_table(DATASET), columns=["document_id", "url"]).collect().iter_rows()
    )
    files: list[File] = []
    for name, url, media_type, encoding, size, digest, content, *lineage in sorted(
        raw["report_texts"].iter_rows(),
        key=lambda row: (
            not row[0].startswith("CREC-"),
            [int(n) if n.isdigit() else n for n in re.split(r"(\d+)", row[0])],
        ),
    ):
        stamped: Lineage = (lineage[0], lineage[1], lineage[2])
        files.append(
            File(
                *(name, url, media_type, encoding, size, digest, content, lineage[0]),
                *(stamped, read_text(content)),
            )
        )
    known, printings = _match(files)
    logger.info(f"{len(known):,} reports in {len(printings):,} printings of {len(files):,} files")
    linked: pl.Expr = pl.col("txt_href", "pdf_href").str.extract(r"([^/]+)$")
    day: pl.Expr = pl.col("line2").str.extract(r"(\w+ \d{1,2}, \d{4})\.$").str.to_date("%B %d, %Y")
    titled: pl.Expr = pl.col("title").str.extract(r"(\w+ \d{1,2}, \d{4})$")
    scans: pl.LazyFrame = read(
        con,
        pages_table(DATASET),
        columns=["document_id", "page_no", "page_text", *LINEAGE],
        where="document_id like 'GPO-CRECB-%'",
    )
    frames: list[tuple[Table, pl.DataFrame | list[Cells]]] = [
        (
            t.QUARTERS,
            raw["searches"].select(
                pl.col("year").cast(pl.Int32),
                pl.col("quarter").str.strip_prefix("q").cast(pl.Int32),
                "quarter_name",
                pl.col("reports").alias("days_listed"),
                pl.col("message").replace("", None),
                *LINEAGE,
            ),
        ),
        (
            t.CLERK_LISTINGS,
            raw["search_results"]
            .with_columns(linked)
            .select(
                pl.col("year").cast(pl.Int32),
                pl.col("quarter").str.strip_prefix("q").cast(pl.Int32),
                "row_no",
                pl.concat_str("report_date", pl.lit(", "), "year")
                .str.to_date("%B %d, %Y")
                .alias("printed_date"),
                "report_date",
                raw["search_results"]["pdf_href"],
                raw["search_results"]["txt_href"],
                pl.col("pdf_href").alias("document_id"),
                pl.col("txt_href").alias("text_filename"),
                *LINEAGE,
            ),
        ),
        (
            t.RECORD_SECTIONS,
            raw["record_sections"].select(
                pl.coalesce("granule_id", "package_id").alias("section_id"),
                pl.col("search").alias("edition"),
                pl.col("year").cast(pl.Int32),
                "title",
                pl.when(pl.col("search") == "daily")
                .then(day)
                .otherwise(titled.str.to_date("%B %d, %Y", strict=False))
                .alias("proceedings_date"),
                day.alias("issue_date"),
                *("package_id", "granule_id", "collection_code"),
                pl.col("line1").alias("citation"),
                pl.col("line2").alias("issue"),
                *("url", "pdf_file", "pdf_size", "html_file", "html_size"),
                pl.col("pdf_file").str.extract(r"([^/]+)$").alias("document_id"),
                pl.col("html_file").str.extract(r"([^/]+)$").alias("text_filename"),
                *LINEAGE,
            ),
        ),
        *_texts(files, printings),
        (t.PRINTINGS, printings),
        *_reports(known, printings, urls),
        (t.SCANNED_REPORTS, _scanned(scans.collect())),
    ]
    built: dict[str, tuple[Table, pl.DataFrame]] = {
        of.name.rpartition(".")[2]: (
            of,
            (rows if isinstance(rows, pl.DataFrame) else _frame(of, rows)).sort(of.key),
        )
        for of, rows in frames
    }
    _check(built, files)
    replace_together(
        con,
        [staged for name, staged in built.items() if name != "scanned_reports"],
    )
    replace_together(con, [built["scanned_reports"]], may_be_empty=True)
    return {of.name: len(rows) for of, rows in built.values()} | documents
