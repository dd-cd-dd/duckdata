"""Rows of the clean ``house.members.name_keys``, which the other House and Senate builds read.

The days are made to fit the filings of the other seeds.
"""

from datetime import UTC, date, datetime
from typing import Final

import polars as pl

_READ: Final = datetime(2026, 11, 7, tzinfo=UTC)
NAME_KEYS: Final = pl.DataFrame(
    [
        ("B001149", "house", "burton", ["dan"], "IN", date(1983, 1, 3), date(2013, 1, 3)),
        ("B001305", "senate", "budd", ["ted"], "NC", date(2021, 1, 3), date(2027, 1, 3)),
        ("B001320", "senate", "butler", ["laphonza"], "CA", date(2021, 1, 20), date(2024, 12, 9)),
        ("D000628", "house", "dunn", ["neal"], "FL", date(2017, 1, 3), date(2027, 1, 3)),
        ("G000377", "house", "granger", ["kay"], "TX", date(1997, 1, 7), date(2025, 1, 3)),
        ("H001071", "house", "hice", ["jody"], "GA", date(2015, 1, 3), date(2023, 1, 3)),
        ("L000287", "house", "lewis", ["john"], "GA", date(1987, 1, 3), date(2020, 7, 17)),
        ("L000562", "house", "lynch", ["stephen"], "MA", date(2001, 10, 16), date(2027, 1, 3)),
        ("M000725", "house", "miller", ["george"], "CA", date(1975, 1, 3), date(2015, 1, 3)),
        ("M001244", "senate", "moody", ["ashley"], "FL", date(2025, 1, 21), date(2027, 1, 3)),
        ("R000001", "house", "roe", ["jane"], "AS", date(2009, 1, 3), date(2013, 1, 3)),
        ("R000002", "senate", "roe", ["jane"], "NC", date(2025, 1, 3), date(2027, 1, 3)),
        ("R000575", "house", "rogers", ["mike"], "AL", date(2003, 1, 3), date(2027, 1, 3)),
        ("R000572", "house", "rogers", ["mike"], "MI", date(2001, 1, 3), date(2015, 1, 3)),
        ("R000595", "senate", "rubio", ["marco"], "FL", date(2011, 1, 5), date(2025, 1, 20)),
        ("T000461", "senate", "toomey", ["pat"], "PA", date(2011, 1, 5), date(2023, 1, 3)),
    ],
    ("bioguide_id", "chamber", "last_name_key", "first_name_keys", "state", "valid_from",
     "valid_to"),
    orient="row",
).with_columns(
    congress=119,
    last_name_keys=pl.concat_list("last_name_key"),
    first_initials=pl.col("first_name_keys").list.eval(pl.element().str.head(1)),
    last_name="last_name_key",
    is_stated=True,
    same_name_in_state=0,
    same_name_in_congress=0,
    dd_effective_date=pl.lit(_READ.date()),
    dd_as_at_date=pl.lit(_READ),
    dd_sourced_at=pl.lit(_READ),
)  # fmt: skip
