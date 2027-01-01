"""The Bioguide ID of the Members that other House and Senate datasets have by name alone.

``house.members`` and ``senate.members`` know who sat when. ``bioguide_ids`` finds a name among them
in the clean table ``lake.data.house.members.name_keys``, by the rules of
``docs/knowledge-base/house/members/clean_tables.md#matching-a-name``, and gives an ID only where
one person is left. A name that no one has, as that of a Member who has just been sworn in, has none
until ``house.members`` is built again: it is logged, and never stops a build.
"""

from collections.abc import Mapping
from datetime import timedelta
from typing import Final

import duckdb
import polars as pl
from loguru import logger

from dd_clean._member_lists import MACROS, lay
from dd_flock import lakes
from duckdata.registry import table

NAME_KEYS: Final = table("data", "house.members", "name_keys")
PEOPLE: Final = pl.Schema(
    {
        "key": pl.String(),
        "last_name": pl.String(),
        "first_names": pl.String(),
        "chamber": pl.String(),
        "state_code": pl.String(),
        "day": pl.Date(),
        "least": pl.Int64(),
    }
)
"""A name to find, by any unique ``key``. A ``chamber`` and a ``state_code`` narrow the search
unless null. ``day`` is the one on which the person sat. ``least`` is how alike the first name must
be: 2, one of theirs; 1, an initial of theirs or, without a State, a name like one of theirs; 0, the
surname will do."""
SHORT: Final = (
    "ahn anh",
    "alexander ander",
    "bill william",
    "charles chuck",
    "jack john",
    "jacob jake",
    "james jim",
)
"""Two forms of one first name that are spelled less alike than ``david`` and ``deborah`` may be."""
SUFFIX: Final = r"(?i)(?:,? +(?:jr|sr|ii|iii|iv|md|facs)\b\.?)+$"
"""What may follow a surname and is no part of it: ``Dunn, MD, FACS``."""
SETTLED: Final = timedelta(days=30)
"""How long before ``house.members`` was last read a day must be for a first name that is not one of
theirs to pass: by then the lists had everybody who sat on it. On a later day a new Member could be
taken for a namesake, so the name must have passed on an earlier one, spelled the same."""
STAFF_STAY: Final = 70
"""Days that staff can still be paid, travel or leave after their Member has gone."""
CODES: Final[Mapping[str, str]] = {"AQ": "AS"}
"""The Clerk's code of American Samoa, and the one in ``name_keys``."""


def bioguide_ids(
    con: duckdb.DuckDBPyConnection,
    target: str,
    people: pl.DataFrame,
    *,
    version: int,
    before: int = 0,
    after: int = 0,
    all_sat: bool = True,
) -> pl.DataFrame:
    """The ``key`` and ``bioguide_id`` of each of ``people`` that is one person at ``version``.

    Of those with the surname in the chamber and State, who sat on the day or came at most
    ``before`` days later or left at most ``after`` days earlier, only the most alike by first name
    count. Logs how many of the names of ``target`` are found in nobody or in several, if
    ``all_sat``.

    ``FileNotFoundError`` unless the files of ``name_keys`` are on this machine.
    """
    lakes.require(con, NAME_KEYS)
    con.execute(MACROS)
    asked: pl.DataFrame = people.select(
        pl.col(name).cast(dtype) for name, dtype in PEOPLE.items()
    ).with_columns(
        pl.col("last_name").str.replace(SUFFIX, ""),
        pl.col("state_code").replace(CODES),
    )
    lay(con, "people", asked)
    if not con.sql(f"from {NAME_KEYS} at (version => {version:d}) limit 1").fetchall():
        logger.warning(f"{target}: no Bioguide IDs, as {NAME_KEYS} has not been built")
        return pl.DataFrame(schema={"key": pl.String(), "bioguide_id": pl.String()})
    found: pl.DataFrame = pl.DataFrame(
        con.sql(f"""
        with k as (
            select *, unnest(last_name_keys) as last_key,
                max(dd_sourced_at) over ()::date - {SETTLED.days} as settled
            from {NAME_KEYS} at (version => {version:d})
        ), a as (  -- part of a surname can stand with the first names: Bonnie Watson, Coleman
            select * exclude (last_name), name_words(first_names) as firsts,
                name_key(first_names)[1] as initial,
                length(regexp_extract(strip_accents(first_names), '[A-Za-z]+')) < 3 as is_initial,
                unnest([name_key(last_name),
                    name_key(list_aggregate(w[-1:], 'string_agg', '') || last_name),
                    name_key(list_aggregate(w[-2:], 'string_agg', '') || last_name)]) as last_key
            from (select *, string_split(trim(first_names), ' ') as w from people)
        ), alike as (
            select a.*, k.bioguide_id, k.settled,
                case when list_has_any(k.first_name_keys, a.firsts) then 2
                    when list_contains(k.first_initials, a.initial) and (
                        a.is_initial or a.state_code is not null or list_bool_or(flatten([[
                            f[:3] = g[:3] or jaro_winkler_similarity(f, g) > 0.75
                            or concat_ws(' ', least(f, g), greatest(f, g)) in {SHORT}
                            for g in k.first_name_keys] for f in a.firsts]))
                    ) then 1 else 0 end as likeness
            from a inner join k using (last_key)
            where coalesce(k.chamber = a.chamber, true)
                and coalesce(k.state = a.state_code, true)
                and a.day >= k.valid_from - {before:d} and a.day < k.valid_to + {after:d}
                and likeness >= a.least
        ), sure as (
            from alike
            qualify likeness = 2 or bool_or(day <= settled) over (
                partition by bioguide_id, last_key, firsts, initial, state_code)
        ), best as (
            from sure qualify likeness = max(likeness) over (partition by key)
        )
        select key, any_value(bioguide_id) as bioguide_id
        from best group by key having count(distinct bioguide_id) = 1
        """)  # noqa: S608
    )
    left: pl.DataFrame = asked.join(found, "key", "anti")
    if all_sat and len(left):
        names: pl.DataFrame = left.select("last_name", "first_names").unique().sort(pl.all())
        some: str = "; ".join(f"{last}, {first or '?'}" for last, first in names.head(10).rows())
        logger.warning(
            f"{target}: {len(left):,} of {len(asked):,} rows name {len(names):,} who are not one "
            f"person of {NAME_KEYS}, so have no Bioguide ID: {some}"
        )
    return found
