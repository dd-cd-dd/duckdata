"""The seeded crawl of the lobbyist register with some of it told otherwise, for a check to refuse:
the frames a ``Crawl`` holds are changed and no lake is written, which takes ten times as long."""

from collections.abc import Mapping
from typing import Final

import polars as pl

from dd_clean._lake import Declared
from dd_clean._polars import read
from dd_clean.orcl.rcl._raw import Crawl

GONE: Final[Mapping[str, str]] = {}
"""What ``retold`` is told of rows to leave out: ``**GONE``."""


def retold(crawl: Crawl, raw: Declared, where: pl.Expr, **told: pl.Expr | str | int) -> Crawl:
    """``crawl`` with the rows of ``raw`` that are ``where`` having ``told``'s values in the columns
    it names; without ``told``, without those rows."""
    con, version, held = crawl
    rows: pl.DataFrame = (
        held[raw.name]
        if raw.name in held
        else read(con, raw, columns=list(raw.schema), version=version).collect()
    )
    changed: pl.DataFrame = (
        rows.with_columns(
            pl.when(where)
            .then(value if isinstance(value, pl.Expr) else pl.lit(value, rows.schema[column]))
            .otherwise(column)
            .alias(column)
            for column, value in told.items()
        )
        if told
        else rows.filter(~where)
    )
    return Crawl(con, version, {**held, raw.name: changed})
