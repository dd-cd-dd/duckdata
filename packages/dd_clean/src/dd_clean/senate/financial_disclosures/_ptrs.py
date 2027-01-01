"""The trades of each periodic transaction report (PTR), and how the reading of each report went.

The page of a PTR filed online is one table of nine columns under the totals of its lines, the same
since the first of 2014. A page is read whole or not at all: where anything in the table is not as
known, the report is ``unparsed_layout``, has no trades, and the build goes on. A PTR on paper
has no words.
"""

import html
import re
from collections.abc import Mapping
from datetime import date
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._documents import ParseStatus
from dd_clean._financial_disclosures import (
    SENATE_ASSET_TYPES,
    SENATE_OWNERS,
    SENATE_TRANSACTION_TYPES,
)
from dd_clean._lake import LakeFrame, Table, columns
from dd_clean._polars import read
from dd_clean.senate.financial_disclosures._pages import CUT, words
from dd_clean.senate.financial_disclosures._reports import (
    DATASET,
    REPORT_PAGES,
    ReportsRows,
    staged,
)
from duckdata import LINEAGE
from duckdata.registry import table

type ReportStatus = ParseStatus | Literal["not_opened", "not_fetched"]
"""``checks_failed`` if the page says that it has other numbers of trades, in all or by owner, than
it lists; ``unparsed_layout`` if the table is not as known, which then has no rows. The last two
have no page in raw, and the fetch of it says why."""

HEADER: Final = (
    "#",
    "Transaction Date",
    "Owner",
    "Ticker",
    "Asset Name",
    "Asset Type",
    "Type",
    "Amount",
    "Comment",
)
TOTALS: Final = re.compile(
    r"\((\d+) transactions? total\) (\d+) Self (\d+) Joint (\d+) Spouse (\d+) Dependent Child"
)
BAND: Final = re.compile(r"\$([\d,]+) - \$([\d,]+)|Over \$([\d,]+)")
DETAILS: Final[Mapping[str, frozenset[str]]] = {
    label: group
    for group in (
        frozenset({"Rate/Coupon", "Matures"}),
        frozenset({"Option Type", "Strike price", "Expires"}),
        frozenset({"Company", "Description"}),
        frozenset({"Exchange/Platform"}),
    )
    for label in group
}
"""The labels of what stands in grey under the name of an asset, each with those beside it."""


class Totals(NamedTuple):
    """How many lines the page says it has, and of whom."""

    stated_transaction_count: int
    stated_self_count: int
    stated_joint_count: int
    stated_spouse_count: int
    stated_child_count: int


class Trade(NamedTuple):
    """A line of the table: None where the page has nothing, or ``--``."""

    line_no: int
    transaction_no: int
    transaction_date: date
    owner: str
    owner_as_published: str
    transaction_type: str
    transaction_type_as_published: str
    ticker: str | None
    asset_name: str
    asset_type: str | None
    asset_type_as_published: str | None
    amount: str
    amount_low: float
    amount_high: float | None
    comment: str | None
    received_ticker: str | None
    received_asset_name: str | None
    bond_coupon: str | None
    bond_coupon_percent: float | None
    bond_maturity: str | None
    bond_maturity_date: date | None
    option_type: str | None
    option_strike_price: float | None
    option_expiry: str | None
    option_expiry_date: date | None
    company: str | None
    company_location: str | None
    asset_description: str | None
    crypto_platform: str | None


def typed_day(typed: str | None) -> date | None:
    """A day a filer typed, ``9/29/2017`` or ``12/01/29``, or None if it is none.

    Bonds and options traded since 2012 end in this century, so two digits of a year are 20xx.
    """
    if not typed or not (m := re.fullmatch(r"(\d\d?)/(\d\d?)/((?:19|20)?\d\d)", typed)):
        return None
    try:
        return date(int(m[3]) + (2000 if len(m[3]) == 2 else 0), int(m[1]), int(m[2]))
    except ValueError:
        return None


def read_trade(
    line_no: int,
    *,
    number: str,
    day: str,
    owner: str,
    tickers: str,
    asset: str,
    asset_type: str,
    kind: str,
    amount: str,
    comment: str,
) -> Trade:
    """A line of a PTR, or of Part 4a or 4b of an annual report, which write a trade alike.

    ``tickers`` and ``asset`` are the cells as served, the others their words. A ``ValueError`` if
    anything in them is not as known.
    """
    name, *grey = re.split(r'<div class="(?:text-)?muted">', asset)
    # a label ends in a colon, within its <em> or after it; Option Type has no <em>
    details: dict[str, str] = {}
    for block in grey:
        before, *labelled = re.split(
            r"(?:<em>([^<:]+):?</em>:?|(Option Type):)", block.partition("</div>")[0]
        )
        if words(before) or words(block.partition("</div>")[2]):
            raise ValueError(f"line {line_no}: words without a label: {words(block)!r}")
        for em, plain, said in zip(*[iter(labelled)] * 3, strict=True):
            details[em or plain] = said
    names, symbols = (
        [words(part) for part in re.split(r"<br\s*/?>", cell)] for cell in (name, tickers)
    )
    given, received = names[0], names[1] if len(names) == 2 else None
    if received is not None:
        got = re.fullmatch(r"(.+) (?:\(Received\)|Received)", received)  # bare in Part 4a
        if not given.endswith(" (Exchanged)") or not got:
            raise ValueError(f"line {line_no}: two assets, but no exchange: {names}")
        given, received = given.removesuffix(" (Exchanged)"), got[1]
    band = BAND.fullmatch(amount)
    labels: frozenset[str] = frozenset(details)
    strike = re.fullmatch(r"\$([\d,]*\.?\d+)", words(details.get("Strike price", "$0")))
    place = re.fullmatch(
        r"(.*?)\s*\xa0\s*\((.*)\)", html.unescape(details.get("Company", "")).strip(), re.DOTALL
    )
    if (
        not band
        or not strike
        or not given
        or owner not in SENATE_OWNERS
        or kind not in SENATE_TRANSACTION_TYPES
        or len(names) > 2
        or len(symbols) > len(names)
        or (received is not None and kind != "Exchange")
        or not labels <= DETAILS.get(min(labels, default=""), labels)
    ):
        line: tuple[str, ...] = (number, day, owner, words(tickers), words(asset), asset_type, kind)
        raise ValueError(f"line {line_no}: {'|'.join((*line, amount, comment))}")
    said: dict[str, str] = {
        label: text
        for label, markup in details.items()
        if (text := words(markup)) not in {"", "--"}
    }
    rate = re.fullmatch(r"(\d*\.?\d+) ?%", said.get("Rate/Coupon", ""))
    ticker, received_ticker, *_ = (None if s in {"", "--"} else s for s in (*symbols, ""))
    return Trade(
        line_no=line_no,
        transaction_no=int(number),
        transaction_date=date.strptime(day, "%m/%d/%Y"),
        owner=SENATE_OWNERS[owner],
        owner_as_published=owner,
        transaction_type=SENATE_TRANSACTION_TYPES[kind],
        transaction_type_as_published=kind,
        ticker=ticker,
        asset_name=given,
        asset_type=SENATE_ASSET_TYPES.get(asset_type),
        asset_type_as_published=asset_type or None,
        amount=amount,
        amount_low=float((band[1] or band[3]).replace(",", "")),
        amount_high=float(band[2].replace(",", "")) if band[2] else None,
        comment=None if comment in {"", "--"} else comment,
        received_ticker=received_ticker,
        received_asset_name=received,
        bond_coupon=said.get("Rate/Coupon"),
        bond_coupon_percent=float(rate[1]) if rate else None,
        bond_maturity=said.get("Matures"),
        bond_maturity_date=typed_day(said.get("Matures")),
        option_type=said.get("Option Type"),
        option_strike_price=float(strike[1].replace(",", "")) if "Strike price" in said else None,
        option_expiry=said.get("Expires"),
        option_expiry_date=typed_day(said.get("Expires")),
        company=words(place[1]) if place else said.get("Company"),
        company_location=words(place[2]) if place else None,
        asset_description=said.get("Description"),
        crypto_platform=said.get("Exchange/Platform"),
    )


def read_trades(page: str) -> tuple[Totals, list[Trade]]:
    """The totals and the lines of a PTR's ``page``; a ``ValueError`` if it is laid out anew."""
    main: str = CUT.sub("", page.partition('id="content"')[2].partition("</main>")[0])
    stated = TOTALS.search(words(main.partition("<table")[0]))
    head, _, body = main.partition("<table")[2].partition("</table>")[0].partition("<tbody")
    header = tuple(words(cell) for cell in re.findall(r"<th\b.*?</th>", head, re.DOTALL))
    if not stated or header != HEADER or main.count("<table") != 1:
        raise ValueError(f"no totals or other columns: {stated}, {header}")
    lines: list[str] = re.findall(r"<tr\b[^>]*>(.*?)</tr>", body, re.DOTALL)
    if len(lines) != body.count("<tr"):
        raise ValueError(f"{body.count('<tr')} lines begin and {len(lines)} end")
    trades: list[Trade] = []
    for line_no, line in enumerate(lines, 1):
        cells: list[str] = re.findall(r"<td\b[^>]*>(.*?)</td>", line, re.DOTALL)
        if len(cells) != len(HEADER):
            raise ValueError(f"line {line_no} has {len(cells)} cells")
        number, day, owner, _, _, asset_type, kind, amount, comment = map(words, cells)
        trades.append(
            read_trade(
                line_no,
                number=number,
                day=day,
                owner=owner,
                tickers=cells[3],
                asset=cells[4],
                asset_type=asset_type,
                kind=kind,
                amount=amount,
                comment=comment,
            )
        )
    return Totals(*map(int, stated.groups())), trades


class PtrReports(TypedDict, closed=True):
    """The columns of ``lake.data.senate.financial_disclosures.ptr_reports``."""

    report_id: nw.String
    parse_status: nw.String
    parse_problems: nw.String
    transaction_count: nw.Int64
    stated_transaction_count: nw.Int64
    stated_self_count: nw.Int64
    stated_joint_count: nw.Int64
    stated_spouse_count: nw.Int64
    stated_child_count: nw.Int64
    title: nw.String
    report_date: nw.Date
    filing_date: nw.Date
    filer_name: nw.String
    bioguide_id: nw.String
    state_code: nw.String
    is_amendment: nw.Boolean
    amendment_no: nw.Int64
    amends_report_id: nw.String
    amended_by_report_id: nw.String
    is_superseded: nw.Boolean
    url: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


class PtrTransactions(TypedDict, closed=True):
    """The columns of ``lake.data.senate.financial_disclosures.ptr_transactions``."""

    report_id: nw.String
    line_no: nw.Int64
    transaction_no: nw.Int64
    transaction_date: nw.Date
    owner: nw.String
    owner_as_published: nw.String
    transaction_type: nw.String
    transaction_type_as_published: nw.String
    ticker: nw.String
    asset_name: nw.String
    asset_type: nw.String
    asset_type_as_published: nw.String
    amount: nw.String
    amount_low: nw.Float64
    amount_high: nw.Float64
    comment: nw.String
    received_ticker: nw.String
    received_asset_name: nw.String
    bond_coupon: nw.String
    bond_coupon_percent: nw.Float64
    bond_maturity: nw.String
    bond_maturity_date: nw.Date
    option_type: nw.String
    option_strike_price: nw.Float64
    option_expiry: nw.String
    option_expiry_date: nw.Date
    company: nw.String
    company_location: nw.String
    asset_description: nw.String
    crypto_platform: nw.String
    filer_name: nw.String
    bioguide_id: nw.String
    state_code: nw.String
    report_date: nw.Date
    filing_date: nw.Date
    is_amendment: nw.Boolean
    amendment_no: nw.Int64
    amends_report_id: nw.String
    is_superseded: nw.Boolean
    url: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type PtrReportsRows = Annotated[pl.DataFrame, PtrReports]
type PtrTransactionsRows = Annotated[pl.DataFrame, PtrTransactions]

PTR_REPORTS: Final = Table[LakeFrame, PtrReportsRows](
    table("data", DATASET, "ptr_reports"),
    columns(PtrReports),
    ("report_id",),
    nullable=frozenset(
        {
            "parse_problems",
            "transaction_count",
            *Totals._fields,
            "bioguide_id",
            "state_code",
            "amendment_no",
            "amends_report_id",
            "amended_by_report_id",
            "is_superseded",
        }
    ),
)
PTR_TRANSACTIONS: Final = Table[LakeFrame, PtrTransactionsRows](
    table("data", DATASET, "ptr_transactions"),
    columns(PtrTransactions),
    ("report_id", "line_no"),
    nullable=frozenset(
        {
            "ticker",
            "asset_type",
            "asset_type_as_published",
            "amount_high",
            "comment",
            "received_ticker",
            "received_asset_name",
            "bond_coupon",
            "bond_coupon_percent",
            "bond_maturity",
            "bond_maturity_date",
            "option_type",
            "option_strike_price",
            "option_expiry",
            "option_expiry_date",
            "company",
            "company_location",
            "asset_description",
            "crypto_platform",
            "bioguide_id",
            "state_code",
            "amendment_no",
            "amends_report_id",
            "is_superseded",
        }
    ),
)


def build_ptrs(
    con: duckdb.DuckDBPyConnection, version: int, reports: ReportsRows
) -> tuple[PtrReportsRows, PtrTransactionsRows]:
    """The two tables at the lake's snapshot ``version``, of the PTRs among ``reports``, checked.

    A PTR that cannot be read or whose totals differ is logged, and does not stop the build.
    """
    pages: pl.DataFrame = read(
        con,
        REPORT_PAGES,
        columns=["report_id", "html", *LINEAGE],
        where="url like '%/search/view/ptr/%'",
        version=version,
    ).collect()
    status: dict[str, tuple[ReportStatus, str | None, int | None, *tuple[int | None, ...]]] = {}
    trades: list[tuple[str | int | float | date | None, ...]] = []
    new: set[str] = set()
    for report_id, page in pages.select("report_id", "html").iter_rows():
        try:
            totals, lines = read_trades(page)
        except ValueError as e:
            status[report_id] = ("unparsed_layout", f"{e}", None, *(None for _ in Totals._fields))
            continue
        owners: list[str] = [trade.owner_as_published for trade in lines]
        counted = Totals(len(lines), *(owners.count(owner) for owner in SENATE_OWNERS))
        differ: str | None = (
            None if counted == totals else f"stated {(*totals,)}, read {(*counted,)}"
        )
        status[report_id] = (
            "checks_failed" if differ else "parsed",
            differ,
            len(lines),
            *totals,
        )
        trades += [(report_id, *trade) for trade in lines]
        new |= {t.asset_type_as_published or "" for t in lines if t.asset_type is None} - {""}
    for report_id, (read_as, error, *_) in status.items():
        if error:
            logger.warning(f"{PTR_REPORTS.name}: {report_id} {read_as}: {error}")
    counts: dict[str, pl.DataType] = dict.fromkeys(
        ("transaction_count", *Totals._fields), pl.Int64()
    )
    parsed = pl.DataFrame(
        [(report_id, *of) for report_id, of in status.items()],
        {**dict.fromkeys(("report_id", "parse_status", "parse_problems"), pl.String()), **counts},
        orient="row",
    )
    if new:
        logger.warning(f"{PTR_TRANSACTIONS.name}: not in SENATE_ASSET_TYPES yet: {sorted(new)}")
    dtypes: pl.Schema = PTR_TRANSACTIONS.schema.to_polars()
    ptrs: pl.LazyFrame = reports.lazy().filter(pl.col("report_kind") == "ptr")
    return (
        staged(
            PTR_REPORTS,
            ptrs.join(parsed.lazy(), on="report_id", how="left").with_columns(
                parse_status=pl.coalesce(
                    pl.when("is_paper").then(pl.lit("unparsed_scan")), "parse_status", "page_status"
                )
            ),
        ),
        staged(
            PTR_TRANSACTIONS,
            pl.LazyFrame(
                trades, {c: dtypes[c] for c in ("report_id", *Trade._fields)}, orient="row"
            )
            .join(ptrs.drop(LINEAGE), on="report_id")
            .join(pages.lazy().select("report_id", *LINEAGE), on="report_id"),
        ),
    )
