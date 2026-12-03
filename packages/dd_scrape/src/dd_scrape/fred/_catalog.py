"""FRED's catalog from ``api.stlouisfed.org/fred``: the category tree, its series, and releases.

Self-contained: its own session and pacing, nothing from ``dd_scrape.bls`` or ``dd_scrape.ffiec``.
Every response is parsed by ``pl.read_json`` against an explicit schema (a field FRED omits reads
as null, a field it adds is ignored), so nothing untyped leaves ``Client.get``; the required
columns are then checked for nulls once, in ``catalog``.

Request plan (the cheapest that captures every series' release): one ``category/children`` and
``ceil(count / 1000)`` ``category/series`` pages per category, then ``releases`` and
``ceil(count / 1000)`` ``release/series`` pages per release, joined on series id. A
``series/release`` lookup per series would cost one request per series (~800k); this costs one per
thousand.
"""

import importlib.metadata
import io
import time
from collections import deque
from collections.abc import Iterator, Mapping
from typing import Final, Literal, NamedTuple

import attrs
import niquests
import polars as pl
from loguru import logger
from urllib3 import Retry

type Endpoint = Literal[
    "category", "category/children", "category/series", "releases", "release/series"
]

BASE: Final = "https://api.stlouisfed.org/fred"
ROOT_ID: Final = 0
"""The tree's root: ``category?category_id=0`` is ``Categories``, its own parent."""
PAGE_LIMIT: Final = 1000
"""FRED's maximum ``limit`` for the paginated endpoints."""
MIN_INTERVAL_S: Final = 0.51
"""Seconds between request starts: FRED allows 120 requests a minute per key."""
SESSION: Final = niquests.Session(
    headers={"User-Agent": f"dd-scrape/{importlib.metadata.version('dd-scrape')}"},
    timeout=120.0,
    retries=Retry(
        total=8,
        backoff_factor=2,
        backoff_max=120,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    ),
)
"""FRED's keep-alive session. Its urllib3 ``Retry`` covers connection failures and 408/429/5xx
(FRED sends transient 500s mid-crawl), honouring ``Retry-After``; a 400 (no such category) is
raised by ``Client.get``, not retried."""

CATEGORY: Final = pl.Struct(
    {"id": pl.Int64, "name": pl.String, "parent_id": pl.Int64, "notes": pl.String}
)
SERIES: Final = pl.Struct(
    {
        "id": pl.String,
        "title": pl.String,
        "observation_start": pl.String,
        "observation_end": pl.String,
        "frequency": pl.String,
        "frequency_short": pl.String,
        "units": pl.String,
        "units_short": pl.String,
        "seasonal_adjustment": pl.String,
        "seasonal_adjustment_short": pl.String,
        "last_updated": pl.String,
        "popularity": pl.Int64,
        "group_popularity": pl.Int64,
        "notes": pl.String,
    }
)
RELEASE: Final = pl.Struct(
    {
        "id": pl.Int64,
        "name": pl.String,
        "press_release": pl.Boolean,
        "link": pl.String,
        "notes": pl.String,
    }
)
RESPONSES: Final[Mapping[Endpoint, pl.Schema]] = {
    "category": pl.Schema({"categories": pl.List(CATEGORY)}),
    "category/children": pl.Schema({"categories": pl.List(CATEGORY)}),
    "category/series": pl.Schema({"count": pl.Int64, "seriess": pl.List(SERIES)}),
    "releases": pl.Schema({"count": pl.Int64, "releases": pl.List(RELEASE)}),
    "release/series": pl.Schema({"count": pl.Int64, "seriess": pl.List(SERIES)}),
}
"""What ``Client.get`` reads from each endpoint: the list it pages, and ``count`` where it pages."""

CATEGORIES_SCHEMA: Final = pl.Schema(
    {
        "category_id": pl.Int64,
        "name": pl.String,
        "parent_id": pl.Int64,
        "depth": pl.Int32,
        "path": pl.List(pl.String),
        "ancestor_ids": pl.List(pl.Int64),
        "notes": pl.String,
        "n_children": pl.UInt32,
        "n_series": pl.UInt32,
        "n_series_subtree": pl.UInt32,
    }
)
"""One row per category reached. ``path`` and ``ancestor_ids`` run from the root to the category
itself, inclusive; ``depth`` is the root's 0. ``n_series`` is the series filed directly under it,
``n_series_subtree`` the distinct series under it or any descendant. Only ``notes`` is nullable:
most categories have none."""
CATEGORY_SERIES_SCHEMA: Final = pl.Schema({"category_id": pl.Int64, "series_id": pl.String})
"""Category membership, many-to-many: a series can be filed under several categories."""
SERIES_SCHEMA: Final = pl.Schema(
    {
        "series_id": pl.String,
        "title": pl.String,
        "frequency": pl.String,
        "frequency_short": pl.String,
        "units": pl.String,
        "units_short": pl.String,
        "seasonal_adjustment": pl.String,
        "seasonal_adjustment_short": pl.String,
        "observation_start": pl.Date,
        "observation_end": pl.Date,
        "last_updated": pl.Datetime("us", "UTC"),
        "popularity": pl.Int64,
        "group_popularity": pl.Int64,
        "release_id": pl.Int64,
        "release_name": pl.String,
        "n_categories": pl.UInt32,
        "notes": pl.String,
    }
)
"""One row per distinct series seen under a category or a release. ``release_id`` and
``release_name`` are null only for a series no release lists; ``notes`` is null where FRED has
none, and for a series only a release lists (``release/series`` carries no notes)."""
RELEASES_SCHEMA: Final = pl.Schema(
    {
        "release_id": pl.Int64,
        "name": pl.String,
        "press_release": pl.Boolean,
        "link": pl.String,
        "n_series": pl.UInt32,
        "notes": pl.String,
    }
)
"""One row per release; ``link`` and ``notes`` are null where FRED has none."""
FAILURES_SCHEMA: Final = pl.Schema(
    {"endpoint": pl.String, "id": pl.Int64, "offset": pl.Int64, "error": pl.String}
)
"""Requests that still failed after every retry; a failed ``category/children`` loses that
category's whole subtree."""


class Catalog(NamedTuple):
    """Everything ``catalog`` crawled: one frame per output file, each in its ``*_SCHEMA``."""

    categories: pl.DataFrame
    category_series: pl.DataFrame
    series: pl.DataFrame
    releases: pl.DataFrame
    failures: pl.DataFrame
    requests: int


class Tree(NamedTuple):
    """What ``crawl_categories`` gathered, untouched but for ``category_id`` on each series row."""

    categories: list[pl.DataFrame]
    """``CATEGORY`` rows: the root, then every ``category/children`` response."""
    series: list[pl.DataFrame]
    """``SERIES`` rows plus ``category_id``, one frame per ``category/series`` page."""
    lineage: dict[int, tuple[list[int], list[str], int, int]]
    """category id -> ancestor ids and names (root first, itself last), children, direct series."""


@attrs.define
class Client:
    """The API key, the pacing clock, and the tally of requests sent and failed."""

    key: str
    last: float = 0.0
    """When the previous request started (``time.monotonic``)."""
    requests: int = 0
    failures: list[tuple[str, int, int, str]] = attrs.Factory(list)
    """``FAILURES_SCHEMA`` rows."""

    def get(self, endpoint: Endpoint, params: Mapping[str, int]) -> pl.DataFrame:
        """One paced GET of ``endpoint``, read as a one-row frame in ``RESPONSES[endpoint]``.

        Raises ``OSError`` once the session's retries are spent; the key never reaches it.
        """
        time.sleep(max(0.0, self.last + MIN_INTERVAL_S - time.monotonic()))
        self.last = time.monotonic()
        self.requests += 1
        query: dict[str, str] = {k: str(v) for k, v in params.items()}
        try:
            resp = SESSION.get(
                f"{BASE}/{endpoint}", params={**query, "api_key": self.key, "file_type": "json"}
            ).raise_for_status()
        except niquests.exceptions.RequestException as e:
            raise OSError(f"{endpoint} {query}: {str(e).replace(self.key, '***')}") from None
        if resp.content is None:
            raise OSError(f"{endpoint} {query}: empty body")
        return pl.read_json(io.BytesIO(resp.content), schema=RESPONSES[endpoint])

    def pages(
        self,
        endpoint: Literal["category/series", "releases", "release/series"],
        rows: Literal["seriess", "releases"],
        params: Mapping[str, int],
    ) -> Iterator[pl.DataFrame]:
        """Every ``rows`` of a paginated endpoint, ``PAGE_LIMIT`` at a time, until ``count``.

        A page that fails after its retries ends the iteration: it is logged and recorded in
        ``failures`` (id is ``params``' only value, or 0) with its offset.
        """
        offset: int = 0
        while True:
            try:
                page = self.get(endpoint, {**params, "limit": PAGE_LIMIT, "offset": offset})
            except OSError as e:
                logger.error(str(e))
                self.failures.append((endpoint, next(iter(params.values()), 0), offset, str(e)))
                return
            if not isinstance(count := page.item(0, "count"), int):
                self.failures.append((endpoint, next(iter(params.values()), 0), offset, "no count"))
                return
            yield page.select(pl.col(rows).explode()).unnest(rows)
            offset += PAGE_LIMIT
            if offset >= count:
                return


def crawl_categories(client: Client) -> Tree:
    """Walk ``category/children`` breadth-first from the root, paging each category's series."""
    root = (
        client.get("category", {"category_id": ROOT_ID})
        .select(pl.col("categories").explode())
        .unnest("categories")
    )
    tree = Tree([root], [], {})
    tree.lineage[ROOT_ID] = (
        [ROOT_ID],
        [n for n in root.get_column("name") if isinstance(n, str)],
        0,
        0,
    )
    queue: deque[int] = deque([ROOT_ID])
    while queue:
        cid: int = queue.popleft()
        ids, names, _, _ = tree.lineage[cid]
        n_children: int = 0
        try:
            children = (
                client.get("category/children", {"category_id": cid})
                .select(pl.col("categories").explode())
                .unnest("categories")
            )
        except OSError as e:
            logger.error(str(e))
            client.failures.append(("category/children", cid, 0, str(e)))
        else:
            tree.categories.append(children)
            for child_id, child_name in children.select("id", "name").iter_rows():
                if not isinstance(child_id, int) or not isinstance(child_name, str):
                    client.failures.append(("category/children", cid, 0, "child without id/name"))
                elif child_id in tree.lineage:
                    logger.warning(f"category {child_id} under {cid} was already reached")
                else:
                    tree.lineage[child_id] = ([*ids, child_id], [*names, child_name], 0, 0)
                    queue.append(child_id)
                    n_children += 1
        series = [
            rows.with_columns(category_id=pl.lit(cid, pl.Int64))
            for rows in client.pages("category/series", "seriess", {"category_id": cid})
        ]
        tree.series.extend(series)
        n_series: int = sum(rows.height for rows in series)
        tree.lineage[cid] = (ids, names, n_children, n_series)
        logger.info(
            f"category {cid} ({' > '.join(names)}): {n_children} children, {n_series} series; "
            f"{len(tree.lineage) - len(queue)} done, {len(queue)} queued, "
            f"{client.requests} requests"
        )
    return tree


def catalog(key: str) -> Catalog:
    """Crawl the whole category tree, then every release, and join them into ``Catalog``.

    Keeps going past a request that fails after every retry: it is logged and becomes a row of
    ``failures``. Raises ``ValueError`` if a required field came back null (FRED's schema moved).
    """
    client = Client(key)
    tree = crawl_categories(client)
    release_pages: list[pl.DataFrame] = list(client.pages("releases", "releases", {}))
    release_series_pages: list[pl.DataFrame] = []
    for rid in pl.concat([pl.DataFrame(schema=RELEASE.to_schema()), *release_pages]).get_column(
        "id"
    ):
        if isinstance(rid, int):
            release_series_pages.extend(
                rows.with_columns(release_id=pl.lit(rid, pl.Int64))
                for rows in client.pages("release/series", "seriess", {"release_id": rid})
            )
            logger.info(f"release {rid}: done; {client.requests} requests")

    series_cols: Final = SERIES.to_schema()
    by_category = pl.concat(
        [pl.DataFrame(schema={**series_cols, "category_id": pl.Int64}), *tree.series]
    ).lazy()
    by_release = pl.concat(
        [pl.DataFrame(schema={**series_cols, "release_id": pl.Int64}), *release_series_pages]
    ).lazy()
    releases = pl.concat([pl.DataFrame(schema=RELEASE.to_schema()), *release_pages]).lazy()
    edges = by_category.select("category_id", series_id="id").unique()
    lineage = pl.DataFrame(
        [(i, *v) for i, v in tree.lineage.items()],
        schema={
            "id": pl.Int64,
            "ancestor_ids": pl.List(pl.Int64),
            "path": pl.List(pl.String),
            "n_children": pl.UInt32,
            "n_series": pl.UInt32,
        },
        orient="row",
    ).lazy()
    subtree = (
        lineage.select(pl.col("id").alias("category_id"), "ancestor_ids")
        .join(edges, on="category_id")
        .select(pl.col("ancestor_ids").explode().alias("id"), "series_id")
        .group_by("id")
        .agg(n_series_subtree=pl.col("series_id").n_unique().cast(pl.UInt32))
    )
    categories_out = (
        pl.concat(tree.categories)
        .lazy()
        .unique("id", keep="first")
        .join(lineage, on="id")
        .join(subtree, on="id", how="left")
        .select(
            pl.col("id").alias("category_id"),
            "name",
            "parent_id",
            (pl.col("ancestor_ids").list.len() - 1).cast(pl.Int32).alias("depth"),
            "path",
            "ancestor_ids",
            pl.col("notes").replace("", None),
            "n_children",
            "n_series",
            pl.col("n_series_subtree").fill_null(0),
        )
        .sort("ancestor_ids")
    )
    release_of = (
        by_release.select(pl.col("id").alias("series_id"), "release_id")
        .unique()
        .sort("release_id")
        .unique("series_id", keep="first")
        .join(releases.select(release_id="id", release_name="name"), on="release_id", how="left")
    )
    multi_release = (
        by_release.group_by("id")
        .agg(pl.col("release_id").n_unique())
        .filter(pl.col("release_id") > 1)
        .select(pl.len())
    )
    series_out = (
        pl.concat(
            [
                by_category.drop("category_id").with_columns(rank=pl.lit(0)),
                by_release.drop("release_id").with_columns(rank=pl.lit(1)),
            ]
        )
        .sort("rank", maintain_order=True)
        .unique("id", keep="first", maintain_order=True)
        .rename({"id": "series_id"})
        .join(release_of, on="series_id", how="left")
        .join(
            edges.group_by("series_id").agg(n_categories=pl.len().cast(pl.UInt32)),
            on="series_id",
            how="left",
        )
        .with_columns(
            pl.col("observation_start", "observation_end").str.to_date("%Y-%m-%d"),
            pl.col("last_updated").str.to_datetime("%Y-%m-%d %H:%M:%S%#z", time_zone="UTC"),
            pl.col("n_categories").fill_null(0),
            pl.col("notes").replace("", None),
        )
        .select(SERIES_SCHEMA.names())
        .sort("series_id")
    )
    releases_out = (
        releases.unique("id", keep="first")
        .join(
            release_of.group_by("release_id").agg(n_series=pl.len().cast(pl.UInt32)),
            left_on="id",
            right_on="release_id",
            how="left",
        )
        .select(
            pl.col("id").alias("release_id"),
            "name",
            "press_release",
            pl.col("link").replace("", None),
            pl.col("n_series").fill_null(0),
            pl.col("notes").replace("", None),
        )
        .sort("release_id")
    )
    categories, category_series, series, releases_df, multi = pl.collect_all(
        [
            categories_out,
            edges.sort("category_id", "series_id"),
            series_out,
            releases_out,
            multi_release,
        ]
    )
    if n_multi := multi.item():
        logger.warning(f"{n_multi} series are in several releases: release_id is the lowest")
    out = Catalog(
        categories.match_to_schema(CATEGORIES_SCHEMA),
        category_series.match_to_schema(CATEGORY_SERIES_SCHEMA),
        series.match_to_schema(SERIES_SCHEMA),
        releases_df.match_to_schema(RELEASES_SCHEMA),
        pl.DataFrame(client.failures, schema=FAILURES_SCHEMA, orient="row"),
        client.requests,
    )
    nullable: set[str] = {"notes", "link", "release_id", "release_name"}
    for frame in (out.categories, out.category_series, out.series, out.releases):
        if nulls := {
            c: n
            for c, n in frame.null_count().row(0, named=True).items()
            if n and c not in nullable
        }:
            raise ValueError(f"required fields came back null: {nulls}")
    return out
