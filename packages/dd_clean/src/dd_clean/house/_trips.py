"""The trips as their own forms tell them, from the PDFs of ``house.gift_travel``.

``trip_documents`` has a row per PDF of ``documents``: which of its pages are the two forms and the
Committee's letter, and whether each was read. The others have what was read, by document and page.
The reading is ``dd_clean.house._trip_forms``, the columns are in
``incubator/V52__data_house_gift_travel_trips.sql``.
"""

from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from typing import Final, Literal, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._documents import COMMIT_BYTES, WINDOW_BYTES, documents_table, pages_table
from dd_clean._lake import Table, columns
from dd_clean._polars import read, refuse, replace_together, snapshot, unique_key
from dd_clean.house._trip_forms import (
    Filing,
    FormStatus,
    form_of,
    read_filing,
)
from duckdata import LINEAGE, SOURCED_AT
from duckdata.registry import KnownDatasetName, table

type DocumentStatus = FormStatus | Literal["no_form"]

_DATASET: Final[KnownDatasetName] = "house.gift_travel"


class TripDocuments(TypedDict, closed=True):
    """The columns of ``lake.data.house.gift_travel.trip_documents``."""

    document_id: nw.String
    parse_status: nw.String
    traveler_form_status: nw.String
    traveler_form_page_no: nw.Int32
    sponsor_form_status: nw.String
    sponsor_form_page_no: nw.Int32
    approval_status: nw.String
    approval_page_no: nw.Int32
    official_purpose: nw.String
    official_purpose_page_no: nw.Int32
    sha256: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class TravelerForms(TypedDict, closed=True):
    """The columns of ``lake.data.house.gift_travel.traveler_forms``."""

    document_id: nw.String
    page_no: nw.Int32
    form: nw.String
    form_version: nw.String
    parse_status: nw.String
    unread_answers: nw.List
    is_amendment: nw.Boolean
    traveler_name: nw.String
    has_relative: nw.Boolean
    relative_name: nw.String
    relative_relation: nw.String
    departure_date: nw.Date
    return_date: nw.Date
    personal_dates: nw.String
    departure_city: nw.String
    destination: nw.String
    return_city: nw.String
    sponsors: nw.String
    meetings_attended: nw.String
    attended_all: nw.Boolean
    not_attended_reason: nw.String
    signed_date: nw.Date
    supervisor_name: nw.String
    supervisor_signed_date: nw.Date
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class SponsorForms(TypedDict, closed=True):
    """The columns of ``lake.data.house.gift_travel.sponsor_forms``."""

    document_id: nw.String
    page_no: nw.Int32
    form_version: nw.String
    parse_status: nw.String
    unread_answers: nw.List
    is_amendment: nw.Boolean
    sponsors: nw.String
    destination: nw.String
    departure_date: nw.Date
    return_date: nw.Date
    travelers: nw.String
    is_actual_cost: nw.Boolean
    signer_name: nw.String
    signer_title: nw.String
    signer_organization: nw.String
    signed_date: nw.Date
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class TripExpenses(TypedDict, closed=True):
    """The columns of ``lake.data.house.gift_travel.trip_expenses``."""

    document_id: nw.String
    page_no: nw.Int32
    person: nw.String
    expense_type: nw.String
    item_no: nw.Int32
    amount_status: nw.String
    amount_usd: nw.Float64
    description: nw.String
    cell_text: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class TripApprovals(TypedDict, closed=True):
    """The columns of ``lake.data.house.gift_travel.trip_approvals``."""

    document_id: nw.String
    page_no: nw.Int32
    parse_status: nw.String
    unread_answers: nw.List
    letter_date: nw.Date
    addressee: nw.String
    is_relative_approved: nw.Boolean
    relative_relation: nw.String
    destination: nw.String
    departure_date: nw.Date
    return_date: nw.Date
    sponsors: nw.String
    is_late_request: nw.Boolean
    is_retroactive: nw.Boolean
    conditions: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class FormEntries(TypedDict, closed=True):
    """The columns of ``lake.data.house.gift_travel.form_entries``."""

    document_id: nw.String
    page_no: nw.Int32
    entry_no: nw.Int32
    entry_kind: nw.String
    field_name: nw.String
    question: nw.String
    entry_text: nw.String
    left_pt: nw.Float64
    bottom_pt: nw.Float64
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


_ALWAYS: Final = frozenset({"document_id", "page_no", "form", "parse_status", *LINEAGE})
"""Of a form or a letter; its answers are null where they are empty or cannot be read."""


def _table(name: str, declared: nw.Schema, *key: str, filled: Sequence[str]) -> Table:
    """A table of this dataset in which every column may be null but ``filled`` and the key."""
    return Table(
        table("data", _DATASET, name),
        declared,
        ("document_id", *key),
        frozenset(declared) - _ALWAYS - {*key, *filled},
    )


_TEXTS: Final = nw.List(nw.String())
TRIP_DOCUMENTS: Final = _table("trip_documents", columns(TripDocuments), filled=["sha256"])
TRAVELER_FORMS: Final = _table(
    "traveler_forms",
    columns(TravelerForms, unread_answers=_TEXTS),
    "page_no",
    filled=["unread_answers"],
)
SPONSOR_FORMS: Final = _table(
    "sponsor_forms",
    columns(SponsorForms, unread_answers=_TEXTS),
    "page_no",
    filled=["unread_answers"],
)
TRIP_EXPENSES: Final = _table(
    "trip_expenses",
    columns(TripExpenses),
    "page_no",
    "person",
    "expense_type",
    "item_no",
    filled=["amount_status", "cell_text"],
)
TRIP_APPROVALS: Final = _table(
    "trip_approvals",
    columns(TripApprovals, unread_answers=_TEXTS),
    "page_no",
    filled=["unread_answers"],
)
FORM_ENTRIES: Final = _table(
    "form_entries",
    columns(FormEntries),
    "page_no",
    "entry_no",
    filled=["entry_kind", "entry_text", "left_pt", "bottom_pt"],
)
TABLES: Final = (
    TRIP_DOCUMENTS, TRAVELER_FORMS, SPONSOR_FORMS, TRIP_EXPENSES, TRIP_APPROVALS, FORM_ENTRIES
)  # fmt: skip


class _Chosen(NamedTuple):
    """Of a document's pages of one kind, the one to use, and whether it was read."""

    status: FormStatus | None
    page_no: int | None


def _chosen(pages: Sequence[tuple[int, FormStatus, bool]]) -> _Chosen:
    """Of ``(page, status, amended)`` the first of the best read, of the amended if there are any.

    An amendment that cannot be read is the one to use all the same: the older page beside it has
    answers that no longer hold.
    """
    best: tuple[FormStatus, ...] = ("parsed", "parsed_with_gaps")
    amended = [page for page in pages if page[2]] or pages
    for page_no, status, _ in sorted(
        amended, key=lambda p: (best.index(p[1]) if p[1] in best else len(best), p[0])
    ):
        return _Chosen(status, page_no)
    return _Chosen(None, None)


def _summary(document_id: str, sha256: str, text_status: str, filing: Filing) -> tuple[object, ...]:
    """The row of ``trip_documents`` without its lineage."""
    forms: list[_Chosen] = [
        _chosen([(f.page_no, f.parse_status, f.is_amendment is True) for f in found])
        for found in (filing.traveler_forms, filing.sponsor_forms)
    ]
    statuses: list[FormStatus | None] = [form.status for form in forms]
    status: DocumentStatus
    if filing.failed or text_status in {"unreadable", "not_pdf"}:
        status = "unparsed_file"
    elif all(s == "parsed" for s in statuses):
        status = "parsed"
    elif any(s in {"parsed", "parsed_with_gaps"} for s in statuses):
        status = "parsed_with_gaps"
    elif "unparsed_layout" in statuses:
        status = "unparsed_layout"
    elif "unparsed_blank" in statuses:
        status = "unparsed_blank"
    elif "unparsed_scan" in statuses or text_status != "text":
        status = "unparsed_scan"
    else:
        status = "no_form"
    # question 8 of the Traveler Form, which asks the Committee's leave: three fields, one a line
    purpose: list[tuple[int, str]] = sorted(
        ((e.page_no, f"{e.field_name}\n{e.entry_text}") for e in filing.entries
         if e.entry_kind == "field" and "relate to their duties" in (e.field_name or "")),
    )  # fmt: skip
    first: int | None = purpose[0][0] if purpose else None
    return (
        document_id,
        status,
        *(value for form in forms for value in form),
        *_chosen([(a.page_no, a.parse_status, False) for a in filing.approvals]),
        " ".join(said.split("\n", 1)[1] for page_no, said in purpose if page_no == first) or None,
        first,
        sha256,
    )


def write_trips(
    con: duckdb.DuckDBPyConnection, *, workers: int = 2, afresh: bool = False
) -> dict[str, int]:
    """Read the forms of the PDFs in ``documents`` not read yet; the rows each table then has.

    All of them where ``afresh``, for a change to ``_trip_forms``. Everything read of a document
    changes together, a transaction per ``COMMIT_BYTES``, and a build killed goes on where it
    stopped. A PDF without any text is not opened: it is a scan from end to end.
    """
    version: int = snapshot(con)
    marks: list[str] = ["document_id", "sha256", SOURCED_AT]
    about: pl.LazyFrame = read(
        con,
        documents_table(_DATASET),
        columns=[*marks[:2], "bytes", "text_status", *LINEAGE],
        version=version,
    )
    if not afresh:
        about = about.join(
            read(con, TRIP_DOCUMENTS, columns=marks, version=version), on=marks, how="anti"
        )
    left: pl.DataFrame = about.sort(SOURCED_AT, "document_id").collect()
    found: dict[str, Filing] = {}

    def commit() -> None:
        new: pl.LazyFrame = left.lazy().filter(pl.col("document_id").is_in(list(found)))
        rows: dict[str, list[tuple[object, ...]]] = {
            TRIP_DOCUMENTS.name: [
                _summary(i, sha256, status, found[i])
                for i, sha256, status in new.select("document_id", "sha256", "text_status")
                .collect()
                .iter_rows()
            ],
            TRAVELER_FORMS.name: [(i, *r) for i, f in found.items() for r in f.traveler_forms],
            SPONSOR_FORMS.name: [(i, *r) for i, f in found.items() for r in f.sponsor_forms],
            TRIP_EXPENSES.name: [(i, *r) for i, f in found.items() for r in f.expenses],
            TRIP_APPROVALS.name: [(i, *r) for i, f in found.items() for r in f.approvals],
            FORM_ENTRIES.name: [(i, *r) for i, f in found.items() for r in f.entries],
        }
        staged: list[tuple[Table, pl.DataFrame]] = []
        for t in TABLES:
            schema: pl.Schema = t.schema.to_polars()
            own = pl.DataFrame(
                rows[t.name], {c: d for c, d in schema.items() if c not in LINEAGE}, orient="row"
            )
            frame = own.lazy().join(new.select("document_id", *LINEAGE), "document_id")
            staged.append((t, frame.select(schema.names()).sort(t.key).collect()))
            unique_key(t.name, t.key, staged[-1][1].lazy())
        refuse(
            TRIP_EXPENSES.name,
            "amounts_stated",
            "a row has an amount, not below 0, if its status is stated, and only then.",
            staged[TABLES.index(TRIP_EXPENSES)][1]
            .lazy()
            .filter(
                (pl.col("amount_status") == "stated")
                != pl.col("amount_usd").is_not_null() | (pl.col("amount_usd") < 0)
            ),
        )
        new_layout: list[str] = [
            f"{i} p. {form.page_no}"
            for i, f in found.items()
            for form in (*f.traveler_forms, *f.sponsor_forms)
            if form.parse_status == "unparsed_layout"
        ]
        if new_layout:  # perhaps a version of the form that _trip_forms has no places for
            logger.warning(f"forms laid out like none we know: {', '.join(new_layout[:20])}")
        if lost := [f"{i} p. {n}" for i, f in found.items() for n in f.lost]:
            logger.warning(f"pages that cannot be read: {', '.join(lost[:20])}")
        ids: str = ", ".join(f"'{i}'" for i in found)
        replace_together(con, staged, where=f"document_id in ({ids})", may_be_empty=True)
        logger.info(f"{TRIP_DOCUMENTS.name}: {len(found):,} documents read")
        found.clear()

    raw: str = table("raw", _DATASET, "documents")
    textless: pl.DataFrame = left.filter(~pl.col("text_status").is_in(["text", "partial"]))
    found |= {i: Filing([], [], [], [], [], []) for i in textless["document_id"]}
    readable = left.filter(pl.col("text_status").is_in(["text", "partial"])).with_columns(
        window=(pl.col("bytes").cum_sum() - 1) // WINDOW_BYTES
    )
    read_since: int = 0
    with ProcessPoolExecutor(workers) as pool:
        for window in readable.partition_by("window", maintain_order=True):
            ids: str = ", ".join(f"'{i}'" for i in window["document_id"])
            bodies = (
                pl.DataFrame(
                    con.sql(
                        f"select document_id, {SOURCED_AT}, part_no, content "  # noqa: S608
                        f"from {raw} at (version => {version:d}) where document_id in ({ids})"
                    )
                )
                .sort("part_no")
                .join(window, on=["document_id", SOURCED_AT], how="semi")
                .group_by("document_id", maintain_order=True)
                .agg("content")
            )
            texts: dict[str, dict[int, str]] = {i: {} for i in window["document_id"]}
            for i, page_no, text in (
                read(
                    con,
                    pages_table(_DATASET),
                    columns=["document_id", "page_no", "page_text"],
                    where=f"document_id in ({ids}) and page_text <> ''",
                    version=version,
                )
                .collect()
                .iter_rows()
            ):
                if form_of(text) is not None:
                    texts[i][page_no] = text
            named: list[str] = bodies["document_id"].to_list()
            found |= zip(
                named,
                pool.map(
                    read_filing,
                    (b"".join(parts) for parts in bodies["content"]),
                    [texts[i] for i in named],
                ),
                strict=True,
            )
            read_since += sum(len(part) for parts in bodies["content"] for part in parts)
            if read_since >= COMMIT_BYTES:
                commit()
                read_since = 0
    if found:
        commit()
    return {
        t.name: con.sql(f"select count(*) from {t.name}").fetchall()[0][0]  # noqa: S608
        for t in TABLES
    }
