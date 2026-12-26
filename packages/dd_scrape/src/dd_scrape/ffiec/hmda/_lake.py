"""HMDA into ``lake.raw.ffiec.hmda``: the streaming sink of one file, and the dataset.

Each table (``lar``, ``ts``; ``incubator/V6__raw_ffiec_hmda.sql``) holds every file of its kind, one
``filename`` partition per file; a sink inserts one upload into one partition in one DuckLake
transaction, beside the uploads it holds, and readers take the current one (``duckdata.current``).
"""

from collections.abc import Iterator
from datetime import date
from typing import Final, override

import polars as pl

from dd_flock.staging import transaction
from dd_scrape._dataset import Files
from dd_scrape._lineage import stamp
from dd_scrape._run import Landed, Listed, RawFile, Run, insert, uploads
from dd_scrape.ffiec.hmda._files import PRODUCTS, HmdaFile, discover, download, head
from dd_scrape.ffiec.hmda._schemas import COLUMNS, SCHEMAS
from duckdata import claim, open_lake


class Hmda(Files[HmdaFile]):
    """A zip per product, year and kind, at a URL its name gives."""

    @override
    def check(self, token: str) -> None:
        """A file name, a year, ``snapshot`` or ``dynamic``."""
        if token not in PRODUCTS:
            HmdaFile.parse(f"hmda.snapshot_{token}_ts" if token.isdigit() else token)

    @override
    def published(self) -> Iterator[Listed]:
        return discover()

    @override
    def parts(self, subset: tuple[str, ...]) -> dict[str, HmdaFile]:
        """The files named and the published ones of the years and products named, all for ``()``.

        Years and products intersect: ``2024 snapshot`` is that year's snapshot files. A year with
        no file is a ``LookupError``.
        """
        files: list[HmdaFile] = [HmdaFile.parse(t) for t in subset if t.startswith("hmda.")]
        years: list[int] = [int(t) for t in subset if t.isdigit()]
        products = tuple(p for p in PRODUCTS if p in subset) or PRODUCTS
        if len(files) < len(subset) or not subset:
            found: list[HmdaFile] = [HmdaFile.parse(f.name) for f in discover(products)]
            if none := [y for y in years if not any(f.year == y for f in found)]:
                raise LookupError(f"FFIEC publishes no {' or '.join(products)} file of {none}")
            files += [f for f in found if not years or f.year in years]
        return {f.name: f for f in files}

    @override
    def fetch(self, part: HmdaFile, run: Run, *, if_changed: bool) -> RawFile | None:
        """Nothing where ``--if-changed`` finds the upload served held.

        A HEAD that is a 404 for a file the lake holds is a ``FileNotFoundError``.
        """
        if if_changed and (held := uploads(part.table, filename=part.name)):
            if (served := head(part)) is None:
                raise FileNotFoundError(f"{part.name}: HTTP 404 for a file the lake holds")
            if served.modified in held:
                return None
        return download(part, run)

    @override
    def sink(self, raw: RawFile) -> list[Landed]:
        """Land ``raw`` in the ``filename = raw.name`` partition of its kind's table.

        ``raw`` is the gzipped member ``download`` wrote. Every row is stamped by ``stamp``:
        ``dd_as_at_date`` is ``raw.as_at`` (the zip's ``Last-Modified``), ``dd_sourced_at`` is its
        run's start and ``dd_effective_date`` is March 1 of the year after the file's activity year,
        the filing deadline (12 CFR 1003.5(a)), so the snapshot and the dynamic file of one year
        share it and differ only in ``dd_as_at_date``. The line pass below proves the file name's
        year is every row's ``activity_year``.

        Refused before the lake is opened (each a ``ValueError``): a header that is not the kind's
        ``COLUMNS`` exactly, once the 2018 snapshot's is renamed; a naive stamp (by ``stamp``); and,
        in one pass over the physical lines (no quoting, so it is independent of the parser), any
        row without exactly ``len(columns) - 1`` pipes or not starting ``<year>|``
        (``activity_year`` is the first column of both kinds). A short row is caught here because
        polars pads a missing trailing field with ``""``, which would otherwise commit invented
        empty strings; a ``|`` inside a quoted field is refused the same way (none seen). That pass
        also counts the rows the insert must equal.

        polars then streams the ``.gz`` (pipe-separated, ``"`` quoting so the 2018/2019 snapshots'
        ``""`` reads as the empty string, everything String, empty strings kept, strict UTF-8):
        ``activity_year`` strict to Int16, TS ``lar_count`` strict to Int64, every other column
        verbatim, so no value can become null. One transaction adds one landing (``duckdata.claim``,
        then ``insert``, which commits only the line count). A failed cast arrives as
        ``duckdb.InvalidInputException`` and rolls back. The connection runs with 2 threads and a
        65,536-row partitioned-write flush: at DuckDB's defaults (16 threads x 524,288 rows buffered
        per partition) the partitioned insert holds about 6 GB per million rows
        (``docs/dev/lake-patterns.md``). The table is never created here: a lake not migrated
        through V6 raises ``duckdb.CatalogException``.
        """
        name, sourced_at = raw.name, raw.run.sourced_at
        file: HmdaFile = HmdaFile.parse(name)
        columns: tuple[str, ...] = COLUMNS[file.kind]
        lf: pl.LazyFrame = pl.scan_csv(
            raw.path,
            separator="|",
            quote_char='"',
            infer_schema=False,
            encoding="utf8",
            empty_string_is_null=False,
            raise_if_empty=True,
        ).rename(  # the 2018 snapshot's name for it
            {"loan_to_value_ratio": "combined_loan_to_value_ratio"}, strict=False
        )
        if (got := tuple(lf.collect_schema().names())) != columns:
            raise ValueError(f"{name}: columns {list(got)} != expected {list(columns)}")
        line: pl.Expr = pl.col("line")
        match (
            pl.scan_csv(
                raw.path,
                separator="\x1f",
                quote_char=None,
                infer_schema=False,
                encoding="utf8",
                new_columns=["line"],
            )
            .select(
                pl.len().alias("rows"),
                (line.str.count_matches("|", literal=True) != len(columns) - 1)
                .sum()
                .alias("ragged"),
                line.str.starts_with(f"{file.year}|").not_().sum().alias("other_year"),
            )
            .collect()
            .rows()
        ):
            case [(int(rows), 0, 0)] if rows > 0:
                pass
            case [(int(rows), int(ragged), int(other_year))]:
                raise ValueError(
                    f"{name}: of {rows:,} rows, {ragged:,} have not {len(columns)} fields and "
                    f"{other_year:,} are not activity_year {file.year}"
                )
            case counted:
                raise ValueError(f"{name}: counting the file's lines gave {counted!r}")
        frame: pl.LazyFrame = stamp(
            lf.select(
                *(pl.col(c).cast(SCHEMAS[file.kind][c]) for c in columns),
                pl.lit(name, pl.String).alias("filename"),
            ),
            effective_date=pl.lit(date(file.year + 1, 3, 1), pl.Date),
            as_at=raw.as_at,
            sourced_at=sourced_at,
        )
        with open_lake("write") as con:
            con.execute("set threads = 2")
            con.execute("set partitioned_write_flush_threshold = 65536")
            with transaction(con):
                claim(con, file.table, sourced_at, filename=name)
                return [insert(con, file.table, frame, rows)]


DATASET: Final = Hmda(
    key="ffiec.hmda",
    about="HMDA mortgage applications, LAR and TS files from 2018 (32 files, ~15 GB zipped)",
    grammar="file names (hmda.snapshot_2024_lar), years (2024), and snapshot (the yearly files the "
    "clean tables read) or dynamic (rebuilt weekly); 2024 snapshot is that year's snapshot",
)
