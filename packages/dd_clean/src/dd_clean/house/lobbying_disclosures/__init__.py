"""Builds ``lake.data.house.lobbying_disclosures`` from the filings raw holds, all of it at once.

A form is a table with a row per filing; what a form lists, a table with a row per item, the form's
blank lines left out. ``source_files`` says which ZIPs the filings are from. All are built from one
lake snapshot and of each ZIP's current landing. See
``docs/knowledge-base/house/lobbying_disclosures/clean_tables.md``.
"""

import re
from collections.abc import Mapping
from datetime import date
from typing import Final

import duckdb
import narwhals as nw
import polars as pl
from loguru import logger

from dd_clean._lake import Table
from dd_clean._polars import refuse, snapshot
from dd_clean.gleif._write import stage, swap
from dd_clean.house.lobbying_disclosures._tables import BUILDS, MACROS, Build
from dd_flock.staging import transaction
from dd_scrape.house.lobbying_disclosures._forms import FORMS, FormName, Value, read, schema
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, current
from duckdata.registry import KnownDatasetName, table

NAME: Final[KnownDatasetName] = "house.lobbying_disclosures"
_REFERENCE: Final = re.compile(rb"&#(?:x([0-9a-fA-F]+)|([0-9]+));")
_SOURCE_FILES: Final = Build(
    ("source_file",),
    f"""
    select coalesce(a.filename, l.source_file) as source_file,
        case left(coalesce(a.filename, l.source_file), 2) when 'LD' then 'LD-1 and LD-2'
            else 'LD-203' end as forms,
        l.row_no as list_row_no, l.name as listed_name,
        a.name as landed_name, a.url, a.last_modified as modified_at, a.bytes, a.sha256,
        a.contents_sha256, a.files,
        a.unreadable_files - len(coalesce(lost.filing_ids, [])) as repaired_files,
        case when a.filename is not null then coalesce(lost.filing_ids, []) end as lost_filing_ids,
        {", ".join(f"coalesce(a.{column}, l.{column}) as {column}" for column in LINEAGE)}
    from archives as a
    full join (select *, left(filename, 3) || file as source_file from listings) as l
        on a.filename = l.source_file
    left join (
        select filename, list(filing_id(filename, member_name) order by all) as filing_ids
        from lost group by filename
    ) as lost on a.filename = lost.filename""",  # noqa: S608
)
_UNREAD: Final = 100
"""Dates and amounts of a column that read as none, 9 at most so far: more is a new way to type."""


def _repaired(con: duckdb.DuckDBPyConnection) -> dict[FormName, pl.DataFrame]:
    """The files of ``landed_unreadable`` not in ``lost``, as rows of ``raw_<form>``, by form.

    What the House's files are refused for is a reference to a character that XML 1.0 has no place
    for, such as ``&#x2;``, pasted into a text: they are read without it. A file that is not read
    then either is a ``ValueError``.
    """

    def without(found: re.Match[bytes]) -> bytes:
        n: int = int(found[1], 16) if found[1] else int(found[2])
        allowed: bool = n in {9, 10, 13} or 0x20 <= n <= 0xD7FF or 0xE000 <= n <= 0xFFFD
        return found[0] if allowed or 0x10000 <= n <= 0x10FFFF else b""

    rows: dict[FormName, list[dict[str, Value | date]]] = {name: [] for name, _ in FORMS.values()}
    failed: list[str] = []
    for filename, member, error, content, effective, as_at, sourced_at in con.execute(
        f"select filename, member_name, error, content, {', '.join(LINEAGE)} "  # noqa: S608
        "from landed_unreadable anti join lost using (filename, member_name) order by all"
    ).fetchall():
        try:
            form, row = read(_REFERENCE.sub(without, content))
        except (SyntaxError, ValueError) as e:  # ET.ParseError is a SyntaxError
            failed.append(f"{filename} {member}: {e}")
            continue
        rows[form].append(
            {"filename": filename, "member_name": member, "xml_error": error}
            | row
            | {EFFECTIVE_DATE: effective, AS_AT_DATE: as_at, SOURCED_AT: sourced_at}
        )
    if failed:
        raise ValueError(f"{len(failed)} filings cannot be read: {'; '.join(failed[:5])}")
    text, lineage = pl.String(), pl.Datetime("us", "UTC")
    return {
        name: pl.DataFrame(
            rows[name],
            {"filename": text, "member_name": text, "xml_error": text}
            | schema(layout)
            | {"error_elements": pl.List(text), EFFECTIVE_DATE: pl.Date()}
            | {AS_AT_DATE: lineage, SOURCED_AT: lineage},
        )
        for name, layout in FORMS.values()
    }


def build(con: duckdb.DuckDBPyConnection) -> Mapping[str, int]:
    """Replace every table by what raw now holds; the rows of each. All keep theirs if one fails."""
    target: str = f"lake.data.{NAME}"

    def require(check: str, invariant: str, offending: str) -> None:
        refuse(target, check, invariant, pl.DataFrame(con.sql(offending)).lazy())

    con.execute("set memory_limit = '4GB'; set threads = 4; set preserve_insertion_order = false")
    con.execute(MACROS)
    version: int = snapshot(con)
    for leaf in ("listings", "archives"):
        rows: str = current(table("raw", NAME, leaf), version=version)
        con.execute(f"create or replace temp view {leaf} as select * from {rows}")  # noqa: S608
    if not con.sql("from archives limit 1").fetchall():
        raise ValueError(
            f"{table('raw', NAME, 'archives')} holds nothing: just scrape --from-scratch "
            f"{NAME.replace('.', ' ')}"
        )
    # not each's current rows: a ZIP landed again without an unreadable file has no newer row there
    for leaf in ("unreadable", *(name for name, _ in FORMS.values())):
        con.execute(
            f"create or replace temp view landed_{leaf} as select t.* from (from "  # noqa: S608
            f"{table('raw', NAME, leaf)} at (version => {version})) as t semi join archives as a "
            f"on t.filename = a.filename and t.{SOURCED_AT} = a.{SOURCED_AT}"
        )
    # 700739441.xml is 1,018 zero bytes
    con.execute(
        "create or replace temp view lost as select filename, member_name from landed_unreadable "
        "where regexp_full_match(hex(content), '(00)*')"
    )
    for form, repaired in _repaired(con).items():
        con.register("repaired", repaired.lazy().collect_batches(lazy=True))
        con.execute(f"create or replace temp table repaired_{form} as from repaired")
        con.unregister("repaired")
        con.execute(
            f"create or replace temp view raw_{form} as select *, null::varchar as xml_error "  # noqa: S608
            f"from landed_{form} union all by name select * replace (least({EFFECTIVE_DATE}, "
            f"day(split_part(tidy(signed_date), ' ', 1))) as {EFFECTIVE_DATE}) from repaired_{form}"
        )
    filings: str = " union all ".join(
        f"select filename from {name}"  # noqa: S608
        for name in ("lost", *(f"raw_{form}" for form, _ in FORMS.values()))
    )
    require(
        "landings_whole",
        "a ZIP has as many filings as files.",
        "select filename, files, count(n.filename) as filings from archives left join "  # noqa: S608
        f"({filings}) as n using (filename) group by all having files <> filings",
    )
    require(
        "submit_url_blank",
        "submit_url, which no table has, says nothing.",
        "select filename, member_name, submit_url from raw_reports where submit_url <> ''",
    )
    tables: dict[str, Table] = {}
    built: dict[str, int] = {}
    for name, made in {**BUILDS, "source_files": _SOURCE_FILES}.items():
        path: str = table("data", NAME, name)
        declared: pl.Schema = pl.DataFrame(con.sql(f"from {path} limit 0")).schema
        tables[name] = Table(path, nw.Schema.from_polars(declared), made.key)
        # a lake with some of the ZIPs may have no filing of a form, or none that lists an item
        rowless: bool = name != "source_files"
        built[path] = stage(con, tables[name], made.select, sparse=made.sparse, rowless=rowless)
        staged: pl.Schema = pl.DataFrame(con.sql(f"from {name} limit 0")).schema
        if staged != declared:
            raise ValueError(f"{path}: the migration has {declared}, the build {staged}")
        logger.info(f"{path}: built {built[path]:,} rows")
    typed: str = " union all ".join(
        f"select '{name}.{text}' as typed, count({text}) - count({read_as}) as unread from {name}"  # noqa: S608
        for name, text, read_as in (
            ("registrations", "effective_date_text", "effective_date"),
            ("reports", "termination_date_text", "termination_date"),
            ("convictions", "conviction_date_text", "conviction_date"),
            ("contributions", "contribution_date_text", "contribution_date"),
            ("contributions", "amount_text", "amount_usd"),
        )
    )
    require(
        "texts_read",
        f"at most {_UNREAD} dates or amounts of a column are typed as none.",
        f"from ({typed}) where unread > {_UNREAD}",
    )
    with transaction(con):
        for one in tables.values():
            swap(con, one)
    return built
