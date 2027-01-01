"""``notices``: the e-filed letters, which have no schedules. Extensions above all.

They are the requests for more time, the notices of a candidate who withdraws or has not yet raised
$5,000, those of a Member who leaves for another federal post, and requests to waive the disclosure
of gifts. ``parse`` turns one PDF as it is drawn (``_forms``) into a ``Notice``; ``write_notices``
reads those that are new (``_reading``). There is a row for every such filing held, scans too.
"""

import re
from collections.abc import Iterable, Mapping
from datetime import date
from typing import Final, Literal, NamedTuple

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._lake import LINEAGE_COLUMNS, Table
from dd_clean._polars import replace_together
from dd_clean.house.financial_disclosures._filings import DATASET
from dd_clean.house.financial_disclosures._forms import (
    Form,
    Run,
    as_day,
    form_lines,
    heading_shape,
    joined,
    line_text,
)
from dd_clean.house.financial_disclosures._reading import columns_of, frame, newly_read
from dd_clean.house.financial_disclosures._trades import FILING_ID
from duckdata.registry import table

type NoticeType = Literal[
    "extension", "withdrawal", "below_threshold", "termination_exemption", "gift_waiver"
]
type Field = Literal[
    "printed_name",
    "filer_status",
    "state_district",
    "request_date",
    "extension_days",
    "original_due_date",
    "new_due_date",
    "report_type_due",
    "report_year",
    "termination_date",
    "withdrawal_state",
    "withdrawal_date",
    "new_position",
    "position_start",
    "waiver_granted_date",
    "occasion",
    "occasion_date",
    "signed_by",
    "signed_date",
]

PARSER_VERSION: Final = 1
"""Goes up with any change of ``_forms`` or of ``parse`` that reads a PDF otherwise."""
TYPES: Final = ("X", "W", "D", "E", "G", "R", "B")
"""The letters of ``filings`` that have no schedules and no trades. ``R`` and ``B``, waivers for
PTRs and papers of blind trusts, have been scans only."""
LABELS: Final[Mapping[str, Field]] = {
    "Name:": "printed_name",
    "Status:": "filer_status",
    "State/District:": "state_district",
    "Request Date:": "request_date",
    "Extension Length:": "extension_days",
    "New Due Date:": "new_due_date",
    "Report Type Due:": "report_type_due",
    "Filing Year:": "report_year",
    "Original Due Date:": "original_due_date",
    "Filer Termination": "termination_date",  # its second line is Date:
    "Filing Date:": "signed_date",
    "Date gift rule waiver granted:": "waiver_granted_date",
    "Occasion for which a gift rule waiver is requested:": "occasion",
    "Date (or anticipated date) of occasion:": "occasion_date",
}
"""What stands in bold before a field, or above it in a request for a waiver."""
SIGNATURE: Final = heading_shape("Signature")
WITHDREW: Final = re.compile(
    r"under the laws of the state of (.*?), I withdrew my candidacy for the U\.S\. House of "
    r"Representatives on ?(\S*?)\. \[Note"
)
ASSUMED: Final = re.compile(
    r"My new federal government position is with (.*?) ?effective ?(\S*?), which is within"
)
BELOW: Final = re.compile(r"I have not yet raised .* or spent in excess of \$5,000")
FIELDS: Final[Mapping[NoticeType, tuple[Field, ...]]] = {
    "extension": ("request_date", "original_due_date", "new_due_date", "report_type_due",
                  "report_year"),
    "withdrawal": ("withdrawal_date", "signed_by", "signed_date"),
    "below_threshold": ("signed_by", "signed_date"),
    "termination_exemption": ("new_position", "position_start", "signed_by", "signed_date"),
    "gift_waiver": ("waiver_granted_date", "occasion", "occasion_date", "signed_by",
                    "signed_date"),
}  # fmt: skip
"""What a letter must have, beside who it is from. Filers leave out the length of an extension and
the state whose laws they withdraw under, which the system lets them."""


class Notice(NamedTuple):
    """What a letter says; None where its kind has no such field, or it is left empty."""

    notice_type: str | None
    printed_name: str | None
    filer_status: str | None
    state_district: str | None
    request_date: date | None
    extension_days: int | None
    original_due_date: date | None
    new_due_date: date | None
    report_type_due: str | None
    report_year: int | None
    termination_date: date | None
    withdrawal_state: str | None
    withdrawal_date: date | None
    new_position: str | None
    position_start: date | None
    waiver_granted_date: date | None
    occasion: str | None
    occasion_date: date | None
    signed_by: str | None
    signed_date: date | None
    problems: tuple[str, ...]


NOTICES: Final = Table(
    table("data", DATASET, "notices"),
    nw.Schema(
        {
            "document_id": nw.String(),
            "parse_status": nw.String(),
            "parse_problems": nw.String(),
            **columns_of(Notice),
            "sha256": nw.String(),
            "parser_version": nw.Int64(),
            **LINEAGE_COLUMNS,
        }
    ),
    ("document_id",),
    nullable=frozenset({"parse_problems", *columns_of(Notice)}),
)


def _said(
    lines: Iterable[tuple[tuple[str, ...], list[Run]]],
) -> tuple[dict[Field, str], str, str, set[str], list[str]]:
    """The fields by label, the text, the signature, the numbers printed and the unknown labels."""
    said: dict[Field, str] = {}
    text = signature = ""
    printed: set[str] = set()
    problems: list[str] = []
    last: Field | None = None
    for shape, line in lines:
        whole: str = line_text(line)
        label: str = line_text(run for run in line if run.bold).strip()
        if found := FILING_ID.fullmatch(whole):
            printed.add(found[1])
        elif shape == SIGNATURE:
            signature = joined(signature, whole.strip("_ "))
        elif field := LABELS.get(label):
            last = field
            said[last] = joined("", line_text(run for run in line if not run.bold))
        elif label == whole == "Date:" and last == "termination_date":
            continue
        elif label.endswith(":") and line[0].bold:
            problems.append(f"page {line[0].page_no}: {whole!r} is an unknown label")
        elif last and not label and (line[0].left > 90 or last in FIELDS["gift_waiver"]):
            said[last] = joined(said[last], whole)
        else:
            last = None
            text = joined(text, whole)
    return said, text, signature, printed, problems


def parse(form: Form, doc_id: str) -> Notice:
    """The letter that ``form`` draws; ``ValueError`` if it is none of those known."""
    said, text, signature, printed, problems = _said(form_lines(form))
    withdrew, assumed = WITHDREW.search(text), ASSUMED.search(text)
    notice_type: NoticeType
    if "original_due_date" in said:
        notice_type = "extension"
    elif withdrew:
        notice_type = "withdrawal"
        said |= {"withdrawal_state": withdrew[1], "withdrawal_date": withdrew[2]}
    elif assumed:
        notice_type = "termination_exemption"
        said |= {"new_position": assumed[1], "position_start": assumed[2]}
    elif BELOW.search(text):
        notice_type = "below_threshold"
    elif "waiver_granted_date" in said:
        notice_type = "gift_waiver"
    else:
        raise ValueError("it is no letter that is known")
    if printed != {doc_id}:
        problems.append(f"it says it is filing {', '.join(sorted(printed)) or 'nothing'}")
    signer, _, signed = signature.removeprefix("Digitally Signed: ").rpartition(",")
    days = re.fullmatch(r"(?:(\d+) )?days?", said.get("extension_days", "days"))
    if days is None:
        problems.append(f"its extension length cannot be read: {said.get('extension_days')}")
    year: str = said.get("report_year", "")

    def day(field: Field) -> date | None:
        return as_day(said.get(field, ""))

    notice = Notice(
        notice_type=notice_type,
        printed_name=said.get("printed_name") or None,
        filer_status=said.get("filer_status") or None,
        state_district=said.get("state_district") or None,
        request_date=day("request_date"),
        extension_days=int(days[1]) if days and days[1] else None,
        original_due_date=day("original_due_date"),
        new_due_date=day("new_due_date"),
        report_type_due=said.get("report_type_due") or None,
        report_year=int(year) if year.isdecimal() else None,
        termination_date=day("termination_date"),
        withdrawal_state=said.get("withdrawal_state") or None,
        withdrawal_date=day("withdrawal_date"),
        new_position=said.get("new_position") or None,
        position_start=day("position_start"),
        waiver_granted_date=day("waiver_granted_date"),
        occasion=said.get("occasion") or None,
        occasion_date=day("occasion_date"),
        signed_by=signer.strip() or None,
        signed_date=as_day(signed.strip()),
        problems=(),
    )
    due: tuple[Field, ...] = (
        "printed_name",
        "filer_status",
        "state_district",
        *FIELDS[notice_type],
    )
    lacks: list[str] = [
        f"its {name.replace('_', ' ')} cannot be read: {said.get(name, '')!r}"
        for name, value in notice._asdict().items()
        if value is None and name in due
    ]
    return notice._replace(problems=(*problems, *lacks))


def write_notices(con: duckdb.DuckDBPyConnection, version: int, workers: int) -> dict[str, int]:
    """Read the letters in ``documents`` not read yet, by this parser; the rows there are then.

    ``version`` is the lake's snapshot to take ``documents`` and the PDFs of it from.
    """
    unread: dict[str, None] = dict.fromkeys(f for f in Notice._fields if f != "problems")
    for some, came_of in newly_read(
        con,
        NOTICES,
        parse,
        empty=Notice(**unread, problems=()),
        types=TYPES,
        parser_version=PARSER_VERSION,
        version=version,
        workers=workers,
    ):
        rows: pl.DataFrame = (
            frame(
                [
                    {
                        **notice._asdict(),
                        "document_id": document_id,
                        "parse_status": status,
                        "parse_problems": "\n".join(problems) or None,
                    }
                    for document_id, (status, problems, notice) in came_of.items()
                ],
                NOTICES.schema.to_polars(),
            )
            .join(some.lazy(), on="document_id")
            .select(NOTICES.schema.names())
            .collect()
        )
        ids: str = ", ".join(f"'{i}'" for i in some["document_id"])
        replace_together(con, [(NOTICES, rows)], where=f"document_id in ({ids})")
        logger.info(
            f"{NOTICES.name}: {rows.height:,} letters, "
            f"{dict(rows['parse_status'].value_counts().sort('parse_status').iter_rows())}"
        )
    counted = con.sql(f"select count(*) from {NOTICES.name}").fetchall()  # noqa: S608
    return {NOTICES.name: counted[0][0]}
