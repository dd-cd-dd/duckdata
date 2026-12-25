"""``lake.data.fred.series._fred_tags``: FRED's own tags of each cleaned series, as served today.

One row per tag of a series of ``lake.data.fred.series.observations``: ``group_id`` says the kind
of tag (``freq`` frequency, ``geo`` place, ``src`` source, ``cc`` the licence class; the others:
``docs/knowledge-base/fred/series/series_data_dictionary.md``) and ``name`` is the tag, which FRED
keys by name alone (the tag has no id, and ``group_id`` is a function of ``name``). Find a series by
filtering the tags wanted before joining on ``series_id``; a series with no ``cc`` row has no
licence stated. FRED keeps no history of a series' tags: the rows are those of each series' current
landing in ``lake.raw.fred.series.tags`` (``duckdata.current``). The tag's own notes, creation time
and popularity are not read.

The build is row-preserving, so each row keeps the lineage of the raw tag row it states:
``dd_as_at_date`` is when FRED generated the tags response (never a vintage), ``dd_effective_date``
its UTC day (a tag names no period), ``dd_sourced_at`` the scrape's run. The columns:
``incubator/V19__data_fred_series_metadata.sql``.

DuckDB runs the build (``dd_clean._lake``): a lazy narwhals expression over relations pinned to one
lake snapshot, collected once. The checks restate it in DuckDB SQL over the same snapshot.
"""

from typing import Annotated, Final, TypedDict

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, Table, columns, scan, verified
from dd_clean._polars import read, refuse
from dd_clean.fred._raw import RAW, current_rows
from dd_clean.fred._series import OBSERVATIONS, carried_checks
from duckdata import AS_AT_DATE, LINEAGE
from duckdata.registry import table

TAG_GROUPS: Final = ("cc", "freq", "gen", "geo", "geot", "rls", "seas", "src")


class FredTags(TypedDict, closed=True):
    """The columns of ``lake.data.fred.series._fred_tags``."""

    series_id: nw.String
    group_id: nw.String
    name: nw.String
    dd_effective_date: nw.Date
    dd_as_at_date: nw.Datetime
    dd_sourced_at: nw.Datetime


type FredTagsRows = Annotated[pl.DataFrame, FredTags]

FRED_TAGS: Final = Table[Annotated[LakeFrame, FredTags], FredTagsRows](
    table("data", "fred.series", "_fred_tags"),
    columns(FredTags),
    ("series_id", "name"),
)


def build_fred_tags(con: duckdb.DuckDBPyConnection, version: int) -> LakeFrame:
    """One row per tag row of a series of ``OBSERVATIONS`` at lake snapshot ``version``, lazy.

    Sorted by ``FRED_TAGS.key``. Each raw row of ``raw.fred.series.tags`` whose series
    ``observations`` holds becomes one row: the series, the tag's group and name as sent, and the
    raw row's lineage unchanged. Every read is pinned to ``version``; nothing runs until the frame
    is collected.
    """
    return (
        scan(con, RAW.tags, version=version)
        .join(
            scan(con, OBSERVATIONS, version=version).select("series_id").unique(),
            on="series_id",
            how="semi",
        )
        .select(*FRED_TAGS.schema)
        .sort(*FRED_TAGS.key)
    )


def fred_tags_checks(con: duckdb.DuckDBPyConnection, built: FredTagsRows, version: int) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    Its own: ``series_found`` (scrape the series again), ``groups_known`` (add the kind FRED added
    to ``TAG_GROUPS``), ``one_licence`` and ``one_landing``.
    """
    lf: Annotated[pl.LazyFrame, FredTags] = built.lazy()
    refuse(
        FRED_TAGS.name,
        "series_found",
        "each series of lake.data.fred.series.observations has a row in "
        "lake.raw.fred.series.tags. Scrape it: just scrape --from-scratch fred series <id>.",
        read(con, OBSERVATIONS, columns=["series_id"], version=version)
        .unique()
        .join(lf.select("series_id").unique(), on="series_id", how="anti")
        .sort("series_id"),
    )
    refuse(
        FRED_TAGS.name,
        "groups_known",
        f"group_id is one of {TAG_GROUPS}: add a kind FRED adds to TAG_GROUPS and to V19's "
        "comment.",
        lf.filter(~pl.col("group_id").is_in(TAG_GROUPS))
        .select(*FRED_TAGS.key, "group_id")
        .sort(FRED_TAGS.key),
    )
    refuse(
        FRED_TAGS.name,
        "one_licence",
        "each series has at most one tag of group cc, the licence class, so a join to it never "
        "fans out.",
        lf.filter(group_id="cc")
        .group_by("series_id")
        .agg(licences=pl.len(), names=pl.col("name").sort())
        .filter(pl.col("licences") > 1)
        .sort("series_id"),
    )
    refuse(
        FRED_TAGS.name,
        "one_landing",
        f"a series' rows share one {AS_AT_DATE} and one dd_sourced_at: the build reads one landing "
        "of a series' tags, whole.",
        lf.group_by("series_id")
        .agg(landings=pl.struct(LINEAGE).n_unique())
        .filter(pl.col("landings") > 1)
        .sort("series_id"),
    )
    at: str = f"at (version => {version:d})"
    verified(con, RAW.tags, version=version)
    carried_checks(
        con,
        FRED_TAGS,
        built,
        version,
        "select t.series_id, t.group_id, t.name, "  # noqa: S608
        f"{', '.join(f't.{c}' for c in LINEAGE)} from {current_rows(RAW.tags, version)} as t "
        f"where t.series_id in (select series_id from {OBSERVATIONS.name} {at})",
    )
