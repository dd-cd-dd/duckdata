"""What the builds of ``house.members`` and ``senate.members`` share.

The raw tables as views of one snapshot, the macros that fold names and count Congresses, the bytes
of a document, and the text of those that are no PDF. Each build reads raw tables of the other:
GPO's records, which the House dataset holds, name Senators too, and the Senate's pages tell IDs.
"""

import html
import re
from collections.abc import Mapping
from itertools import batched
from typing import Final, NamedTuple

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import Table
from dd_clean._polars import refuse, snapshot
from dd_clean.gleif._write import stage, swap
from dd_flock import lakes
from dd_flock.staging import transaction
from duckdata import LINEAGE, SOURCED_AT, current, tables
from duckdata.registry import KnownDatasetName, table

CARRIED: Final = ", ".join(LINEAGE)
LATEST: Final = ", ".join(f"max({c}) as {c}" for c in LINEAGE)
"""The lineage of a row made of several: the last of each."""
PASSAGE_LINES: Final = 50
"""Lines to a row of ``passages``, about a page of a printed book."""
HEADS: Final[Mapping[str, tuple[str, str]]] = {
    "members": ("member_files", "filename"),
    "committee_assignments": ("member_files", "filename"),
    "committees": ("member_files", "filename"),
    "subcommittees": ("member_files", "filename"),
    "directory_granules": ("directory_editions", "package_id"),
    "directory_members": ("directory_editions", "package_id"),
    "roll_call_members": ("roll_calls", "filename"),
    "gpo_record_members": ("gpo_records", "package_id"),
}
"""The raw tables of ``house.members`` whose unit another table heads, and its key. A
file may have no row in one, so it is read at the landing of its head: its own last could be an
older one."""
STATES: Final[Mapping[str, str]] = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota",
    "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island",
    "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "AS": "American Samoa", "DC": "District of Columbia",
    "GU": "Guam", "MP": "Northern Mariana Islands", "PR": "Puerto Rico", "VI": "Virgin Islands",
}  # fmt: skip
MACROS: Final = r"""
create or replace temp macro tidy(sent) as
    nullif(trim(regexp_replace(sent, '[\s\pZ]+', ' ', 'g')), '');
create or replace temp macro name_key(sent) as
    nullif(regexp_replace(lower(strip_accents(sent)), '[^a-z]', '', 'g'), '');
create or replace temp macro name_words(sent) as list_distinct(list_filter(
    list_transform(string_split_regex(coalesce(sent, ''), '[\s,()"“”/]+'), lambda w: name_key(w)),
    lambda w: length(w) > 1 and w not in ('jr', 'sr', 'ii', 'iii', 'iv', 'mr', 'mrs', 'ms', 'dr')));
create or replace temp macro bare_name(sent) as
    tidy(regexp_replace(sent, '\s*(\([^()]*\)|["“][^"”]*["”])|,? *\b(Jr|Sr|III|II|IV|1st|2d|3d)\b\.?', '', 'g'));
create or replace temp macro last_part(sent) as tidy(split_part(bare_name(sent), ',', 1));
create or replace temp macro first_part(sent) as
    tidy(trim(substr(bare_name(sent), length(split_part(bare_name(sent), ',', 1)) + 1), ' ,'));
create or replace temp macro suffix_part(sent) as case regexp_extract(
    regexp_replace(sent, '\([^()]*\)', '', 'g'), '\b(Jr|Sr|III|II|IV|1st|2d|3d)\b', 1)
    when '' then null when 'Jr' then 'Jr.' when 'Sr' then 'Sr.'
    else regexp_extract(sent, '\b(III|II|IV|1st|2d|3d)\b', 1) end;
create or replace temp macro nickname_part(sent) as
    tidy(regexp_extract(sent, '[("“]([^()"“”]+)[)"”]', 1));
create or replace temp macro congress_start(n) as
    make_date(1787 + 2 * n::int, case when n >= 74 then 1 else 3 end, case when n >= 74 then 3 else 4 end);
create or replace temp macro congress_of(d) as
    (year(d) - 1787) // 2 - (congress_start((year(d) - 1787) // 2) > d)::int;
"""  # noqa: E501
"""``tidy``: text without spare spaces, null for none. ``name_key``: its letters alone, in lower
case and without accents. ``bare_name`` and the ``_part`` macros take ``Last, First M. "Nick", Jr.``
apart. ``name_words``: the keys of its words, initials and suffixes left out. A Congress began on
March 4 of an odd year, and since the 74th begins on January 3 (the Twentieth Amendment)."""


class Build(NamedTuple):
    """How a clean table is made; its columns are the migration's."""

    key: tuple[str, ...]
    select: str
    sparse: tuple[str, ...] = ()
    """Columns that a list of a new Congress, or one without a vacancy, leaves empty."""
    rowless: bool = False
    """Whether a source that answers well can have no row, as for committees not yet named."""


def view_raw(
    con: duckdb.DuckDBPyConnection, dataset: KnownDatasetName, prefix: str, version: int
) -> None:
    """Every raw table of ``dataset`` as the temp table ``<prefix>_<its name>``, less bytes.

    Its current landing at the snapshot ``version``. ``FileNotFoundError`` where a file of it is not
    on this machine.
    """
    lakes.require(con, f"lake.raw.{dataset}")
    documents: str = current(table("raw", dataset, "documents"), version=version)
    con.execute(
        f"create or replace temp table {prefix}_documents as "  # noqa: S608
        f"select document_id, url, sha256, {CARRIED} from {documents} and part_no = 1"
    )
    for name in tables(con, "raw", dataset):
        if name == "documents":
            continue
        rows: str = f"select * from {current(table('raw', dataset, name), version=version)}"  # noqa: S608
        if dataset == "house.members" and name in HEADS:
            head, unit = HEADS[name]
            heads: str = current(table("raw", dataset, head), version=version)
            rows += f" and ({unit}, {SOURCED_AT}) in (select {unit}, {SOURCED_AT} from {heads})"  # noqa: S608
        con.execute(f"create or replace temp table {prefix}_{name} as {rows}")


def lay(con: duckdb.DuckDBPyConnection, name: str, rows: pl.DataFrame) -> None:
    """``rows`` as the temp table ``name``."""
    con.register("laid", rows.lazy().collect_batches(lazy=True))
    try:
        con.execute(f"create or replace temp table {name} as from laid")
    finally:
        con.unregister("laid")


def served(
    con: duckdb.DuckDBPyConnection, dataset: KnownDatasetName, document_id: str, version: int
) -> bytes:
    """The current bytes of a document, put together; a ``ValueError`` if raw has none."""
    of: str = current(table("raw", dataset, "documents"), version=version, document_id=document_id)
    parts: list[tuple[bytes]] = con.sql(
        f"select content from {of} order by part_no"  # noqa: S608
    ).fetchall()
    if not parts:
        raise ValueError(f"{dataset} holds no document {document_id}")
    return b"".join(content for (content,) in parts)


def plain(page: str) -> str:
    """The text that the HTML ``page`` shows, a line to a block or a row of a table."""
    shown: str = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>|<!--.*?-->", " ", page)
    shown = re.sub(r'(?is)<(\w+)[^>]*style="display: ?none"[^>]*>.*?</\1>', " ", shown)
    shown = re.sub(r"(?i)</t[dh]>\s*", " | ", re.sub(r"\s+", " ", shown))
    shown = re.sub(r"(?i)<(?:br|/?(?:p|div|li|ul|tr|table|h\d|option|title))\b[^>]*>", "\n", shown)
    lines: list[str] = [
        re.sub(r"\s+", " ", line).strip(" |")
        for line in html.unescape(re.sub(r"<[^>]+>", " ", shown)).split("\n")
    ]
    return "\n".join(line for line in lines if line)


def write_passages(con: duckdb.DuckDBPyConnection, dataset: KnownDatasetName) -> dict[str, int]:
    """Bring ``passages`` up to the documents of ``dataset`` that are no PDF; the rows it then has.

    A landing of a document is read once. ``UnicodeDecodeError`` where one is neither UTF-8 nor
    Windows-1252.
    """
    target: str = table("data", dataset, "passages")
    version: int = snapshot(con)
    raw: str = current(table("raw", dataset, "documents"), version=version)
    con.execute(
        f"create or replace temp table unread as select document_id, media_type, {CARRIED} "  # noqa: S608
        f"from {raw} and part_no = 1 and media_type in ('text/html', 'text/plain') "
        f"and (document_id, {SOURCED_AT}) not in (select document_id, {SOURCED_AT} from {target})"
    )
    con.execute(
        "create or replace temp table read_now "
        "(document_id varchar, passage_no integer, passage_text varchar)"
    )
    todo: list[tuple[str, str]] = con.sql(
        "select document_id, media_type from unread order by 1"
    ).fetchall()
    for document_id, media_type in todo:
        body: bytes = served(con, dataset, document_id, version)
        try:
            text: str = body.decode()
        except UnicodeDecodeError:  # GPO's texts of the Directory are in either
            text = body.decode("cp1252")
        lines: list[str] = (plain(text) if media_type == "text/html" else text).splitlines()
        passages = pl.DataFrame(
            [
                (document_id, n, "\n".join(some))
                for n, some in enumerate(batched(lines, PASSAGE_LINES, strict=False), 1)
            ],
            {"document_id": pl.String(), "passage_no": pl.Int32(), "passage_text": pl.String()},
            orient="row",
        )
        con.register("laid", passages.lazy().collect_batches(lazy=True))
        con.execute("insert into read_now from laid")
        con.unregister("laid")
    if todo:
        with transaction(con):
            con.execute(
                f"delete from {target} where document_id in (select document_id from unread)"  # noqa: S608
            )
            con.execute(
                f"insert into {target} by name select r.*, {CARRIED} "  # noqa: S608
                "from read_now as r join unread using (document_id)"
            )
    return {target: len(con.sql(f"select 1 from {target}"))}  # noqa: S608


def write(
    con: duckdb.DuckDBPyConnection,
    dataset: KnownDatasetName,
    builds: Mapping[str, Build],
    checks: Mapping[str, tuple[str, str]],
) -> dict[str, int]:
    """Make the tables of ``builds`` in their order, check them, replace them as one; their rows.

    A later ``select`` may read an earlier table by its name. ``checks`` are, by name,
        what must hold
    and a query of the rows that break it. ``CheckError`` or ``ValueError``
        and every table keeps its
    rows, also where a column has another type than the migration's.
    """
    targets: dict[str, Table] = {}
    built: dict[str, int] = {}
    for name, build in builds.items():
        full: str = table("data", dataset, name)
        schema: pl.Schema = pl.DataFrame(con.sql(f"from {full} limit 0")).schema
        targets[name] = Table(full, nw.Schema.from_polars(schema), build.key)
        built[full] = stage(
            con,
            targets[name],
            build.select,
            sparse=schema.names() if build.rowless else build.sparse,
            rowless=build.rowless,
        )
        made: pl.Schema = pl.DataFrame(con.sql(f"from {name} limit 0")).schema
        if made != schema:
            other = {c: d for c, d in made.items() if schema[c] != d}
            raise ValueError(f"{full}: the build makes {other}, the migration another type")
    for check, (invariant, offending) in checks.items():
        rows = pl.DataFrame(con.sql(offending).limit(5)).lazy()
        refuse(f"lake.data.{dataset}", check, invariant, rows)
    with transaction(con):
        for target in targets.values():
            swap(con, target)
    return built
