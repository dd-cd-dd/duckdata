"""``lake.data.fred.series._fred_tags``: FRED's own tags of each cleaned series, as served today.

One row per tag of a series of ``lake.data.fred.series.observations``: ``group_id`` says the kind
of tag (``freq`` frequency, ``geo`` place, ``src`` source, ``cc`` the licence class and so on, see
``TAG_GROUPS``) and ``name`` is the tag, which FRED keys by name alone (the tag has no id, and
``group_id`` is a function of ``name``). Find a series by filtering the tags wanted before joining
on ``series_id``; a series with no ``cc`` row has no licence stated. FRED keeps no history of a
series' tags: each pull of ``lake.raw.fred.series.tags`` replaces them, so the rows are the latest
pull's, and the tag's own notes, creation time and popularity are not read.

The build is row-preserving, so each row keeps the lineage of the raw tag row it states:
``dd_as_at_date`` is when FRED generated the tags response (never a vintage), ``dd_effective_date``
its UTC day (a tag names no period), ``dd_sourced_at`` the series pull's run. The columns:
``incubator/V19__data_fred_series_metadata.sql``.

DuckDB runs the build (``dd_clean._lake``): a lazy narwhals expression over relations pinned to one
lake snapshot, collected once. The checks restate it in DuckDB SQL over the same snapshot.
"""

from typing import Final, Literal

import duckdb
import narwhals as nw
import polars as pl

from dd_clean._lake import LakeFrame, collect, scan
from dd_clean._polars import DataTable, read, refuse, replace, snapshot, verified
from dd_clean.fred._series import OBSERVATIONS, RAW
from dd_scrape.fred import series
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, table

type TagGroup = Literal["cc", "freq", "gen", "geo", "geot", "rls", "seas", "src"]
"""The kinds FRED groups its tags in: ``cc`` the licence class, ``freq`` the frequency, ``gen``
general, ``geo`` the place, ``geot`` the kind of place, ``rls`` the release, ``seas`` the seasonal
adjustment, ``src`` the source."""
TAG_GROUPS: Final[tuple[TagGroup, ...]] = ("cc", "freq", "gen", "geo", "geot", "rls", "seas", "src")

FRED_TAGS: Final = DataTable(
    table("data", "fred.series", "_fred_tags"),
    pl.Schema(
        {
            "series_id": pl.String(),
            "group_id": pl.String(),
            "name": pl.String(),
            **{c: series.COLUMNS["observations"][c] for c in LINEAGE},
        }
    ),
    ("series_id", "name"),
)
FRED_TAGS_NULLABLE: Final[frozenset[str]] = frozenset()
"""No column is nullable: FRED states every tag's group and name."""


def build_fred_tags(con: duckdb.DuckDBPyConnection, version: int) -> LakeFrame:
    """One row per tag row of a series of ``OBSERVATIONS`` at lake snapshot ``version``, lazy.

    Sorted by ``FRED_TAGS.key``.

    Each raw row of ``raw.fred.series.tags`` whose series ``observations`` holds becomes one row:
    the series, the tag's group and name as sent, and the raw row's lineage unchanged. Every read
    is pinned to ``version``; nothing runs until the frame is collected.
    """
    return (
        scan(
            con,
            RAW["tags"],
            nw.Schema.from_polars(series.COLUMNS["tags"]),
            version=version,
        )
        .join(
            scan(
                con, OBSERVATIONS.name, nw.Schema.from_polars(OBSERVATIONS.schema), version=version
            )
            .select("series_id")
            .unique(),
            on="series_id",
            how="semi",
        )
        .select(*FRED_TAGS.schema.names())
        .sort(*FRED_TAGS.key)
    )


def fred_tags_checks(con: duckdb.DuckDBPyConnection, built: pl.DataFrame, version: int) -> None:
    """``AssertionError`` naming the first invariant the lake at ``version`` or ``built`` breaks.

    First what the build relies on: ``series_found`` (each series of ``observations`` has a tag
    row: fetch the series first). Then the build: ``unique_key``, ``nulls_where_documented`` (no
    null, no text ``''``), ``groups_known`` (``group_id`` is one of ``TAG_GROUPS``: a kind FRED
    adds fails by name), ``one_licence`` (at most one ``cc`` tag per series, so a join to the
    licence never fans out), ``one_pull`` (a series' rows share one lineage triple: no stale tag
    of an earlier pull mixed in) and ``effective_matches_period`` (``dd_effective_date`` is the
    UTC day of ``dd_as_at_date``). Last, against DuckDB SQL restating the build,
    ``rows_reconcile``. Being ``assert``s, they need a Python that is not run with ``-O``.
    """
    target, _, key = FRED_TAGS
    lf: pl.LazyFrame = built.lazy()
    refuse(
        target,
        "series_found",
        "each series of lake.data.fred.series.observations has a row in "
        "lake.raw.fred.series.tags. Fetch it: uv run --env-file .env dd-scrape fred series fetch.",
        read(con, OBSERVATIONS.name, OBSERVATIONS.schema, columns=["series_id"], version=version)
        .unique()
        .join(lf.select("series_id").unique(), on="series_id", how="anti")
        .sort("series_id"),
    )
    refuse(
        target,
        "unique_key",
        f"one row per {key} (FRED tags have no id: a series has a tag once).",
        lf.group_by(key).agg(rows=pl.len()).filter(pl.col("rows") > 1).sort(key),
    )
    refuse(
        target,
        "nulls_where_documented",
        f"no column is null but {sorted(FRED_TAGS_NULLABLE)} (none): FRED states every tag's "
        "group and name; no text is ''.",
        lf.filter(
            pl.any_horizontal(pl.exclude(FRED_TAGS_NULLABLE).is_null(), pl.col(pl.String) == "")
        ).select(*key, "group_id"),
    )
    refuse(
        target,
        "groups_known",
        f"group_id is one of {TAG_GROUPS}: add a kind FRED adds to TagGroup and to V19's comment.",
        lf.filter(~pl.col("group_id").is_in(TAG_GROUPS)).select(*key, "group_id").sort(key),
    )
    refuse(
        target,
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
        target,
        "one_pull",
        f"a series' rows share one {AS_AT_DATE} and one dd_sourced_at: each pull replaces a "
        "series' tags, so a row of an earlier pull is stale (fetch the series again).",
        lf.group_by("series_id")
        .agg(pulls=pl.struct(LINEAGE).n_unique())
        .filter(pl.col("pulls") > 1)
        .sort("series_id"),
    )
    refuse(
        target,
        "effective_matches_period",
        f"{EFFECTIVE_DATE}, which dates no period, is the UTC day of {AS_AT_DATE}.",
        lf.filter(pl.col(EFFECTIVE_DATE).ne_missing(pl.col(AS_AT_DATE).dt.date())).select(
            *key, EFFECTIVE_DATE, AS_AT_DATE
        ),
    )
    at: str = f"at (version => {version:d})"
    verified(con, RAW["tags"], series.COLUMNS["tags"], version=version)
    restated: pl.LazyFrame = pl.DataFrame(
        con.sql(
            "select t.series_id, t.group_id, t.name, t.dd_effective_date, t.dd_as_at_date, "  # noqa: S608
            f"t.dd_sourced_at from {RAW['tags']} as t {at} "
            f"where t.series_id in (select series_id from {OBSERVATIONS.name} {at})"
        )
    ).lazy()
    compared: list[str] = restated.collect_schema().names()
    refuse(
        target,
        "rows_reconcile",
        "the rows are those of lake.raw.fred.series.tags for the series of observations, one for "
        f"one, joined on {key} (side: where the row is).",
        lf.select(compared)
        .join(restated, on=key, how="full", nulls_equal=True, suffix="_restated")
        .filter(pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_restated")) for c in compared))
        .with_columns(
            side=pl.when(pl.col("series_id").is_null())
            .then(pl.lit("raw"))
            .when(pl.col("series_id_restated").is_null())
            .then(pl.lit("build"))
            .otherwise(pl.lit("both"))
        )
        .sort("series_id", "series_id_restated"),
    )


def write_fred_tags(con: duckdb.DuckDBPyConnection) -> int:
    """Build, check and replace every row of ``FRED_TAGS``; return the rows written.

    As ``write_observations``: one transaction, from one lake snapshot every read is pinned to; a
    failure keeps the previous rows. ``AssertionError`` is a failed ``fred_tags_checks``
    invariant, ``ValueError`` a drifted schema or an empty build (build ``series.observations``
    first).
    """
    target, schema, _ = FRED_TAGS
    version: int = snapshot(con)
    built: LakeFrame = build_fred_tags(con, version)
    verified(con, target, schema)  # the migration is applied and agrees with schema: before work
    if (got := built.collect_schema().to_polars()) != schema:
        raise ValueError(f"{target}: the build has drifted from its schema: {dict(got)}")
    staged: pl.DataFrame = collect(built)
    if staged.is_empty():
        raise ValueError(
            f"{target}: nothing to write, {OBSERVATIONS.name} holds no rows: build "
            "series.observations first"
        )
    fred_tags_checks(con, staged, version)
    return replace(con, target, schema, staged)
