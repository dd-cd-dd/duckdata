"""CES: ``CE`` (national) and ``SM`` (state and metro), in one module.

They share mapping layouts and the series tail, so every function takes the database. See
``docs/sourcing/bls/CES_current_employment_statistics_national.md`` and its SAE sibling.
"""

from functools import partial
from typing import Final

import polars as pl

from dd_scrape._run import Dataset, Landed, Mode, Run, Subset, Task
from dd_scrape.bls._common import BlsDatabase, download, fresh, sink_raw_table

_SERIES_COLUMNS_TAIL: Final = {
    "begin_year": pl.Int16,
    "begin_period": pl.String,
    "end_year": pl.Int16,
    "end_period": pl.String,
}

CE: Final = BlsDatabase(
    prefix="ce",
    # every fixed tabular file in /pub/time.series/ce/, in the order to scrape (mappings, then the
    # series file); the 55 ce.data.* files use DATA_SCHEMA
    schemas={
        "ce.datatype": pl.Schema({"data_type_code": pl.String, "data_type_text": pl.String}),
        "ce.footnote": pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String}),
        "ce.industry": pl.Schema(
            {
                "industry_code": pl.String,
                # free text: 236, "part 238", "21221,3,9", and the sentinel "-" on aggregates
                "naics_code": pl.String,
                "publishing_status": pl.String,
                "industry_name": pl.String,
                "display_level": pl.Int8,
                "selectable": pl.Boolean,
                "sort_sequence": pl.Int16,
            }
        ),
        "ce.period": pl.Schema({"period": pl.String, "mm": pl.String, "month": pl.String}),
        "ce.seasonal": pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String}),
        "ce.supersector": pl.Schema({"supersector_code": pl.String, "supersector_name": pl.String}),
        "ce.series": pl.Schema(
            {
                "series_id": pl.String,
                "supersector_code": pl.String,
                "industry_code": pl.String,
                "data_type_code": pl.String,
                "seasonal": pl.String,
                "series_title": pl.String,
                "footnote_codes": pl.String,
            }
            | _SERIES_COLUMNS_TAIL
        ),
    },
    # the union of the 50 per-supersector files plus 4 rate series found only here
    all_data=("ce.data.0.AllCESSeries",),
    docs=frozenset({"ce.txt", "ce.contacts"}),
)

SM: Final = BlsDatabase(
    prefix="sm",
    # every fixed tabular file in /pub/time.series/sm/, in the order to scrape (mappings, then the
    # series file); the 86 sm.data.* files use DATA_SCHEMA
    schemas={
        "sm.area": pl.Schema({"area_code": pl.String, "area_name": pl.String}),
        "sm.data_type": pl.Schema({"data_type_code": pl.String, "data_type_text": pl.String}),
        "sm.footnote": pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String}),
        "sm.industry": pl.Schema({"industry_code": pl.String, "industry_name": pl.String}),
        "sm.period": pl.Schema({"period": pl.String, "mm": pl.String, "month": pl.String}),
        "sm.seasonal": pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String}),
        "sm.state": pl.Schema({"state_code": pl.String, "state_name": pl.String}),
        "sm.supersector": pl.Schema({"supersector_code": pl.String, "supersector_name": pl.String}),
        "sm.series": pl.Schema(
            {
                "series_id": pl.String,
                "state_code": pl.String,
                "area_code": pl.String,
                "supersector_code": pl.String,
                "industry_code": pl.String,
                "data_type_code": pl.String,
                "seasonal": pl.String,
                "benchmark_year": pl.Int16,
                "footnote_codes": pl.String,
            }
            | _SERIES_COLUMNS_TAIL
        ),
    },
    # the union of the 61 per-state files; 0.Current is this from 2006 on
    all_data=("sm.data.1.AllData",),
    docs=frozenset({"sm.txt", "sm.contacts"}),
)


def scrape(db: BlsDatabase, name: str, run: Run, mode: Mode) -> list[Landed]:
    """Download ``name`` and land it; nothing where ``if-changed`` finds the upload served held."""
    if mode == "if-changed" and not fresh(name, db.url(name)):
        return []
    return [sink_raw_table(db, name, download(name, db.url(name), run), run.sourced_at)]


def tasks(db: BlsDatabase, subset: tuple[str, ...]) -> list[Task]:
    """The files named, or every fixed table and then the ``All*`` file; offline."""
    return [
        Task(n, partial(scrape, db, n), partial(fresh, n, db.url(n)))
        for n in dict.fromkeys(subset or db.defaults)
    ]


NATIONAL, STATE = (
    Dataset(
        about,
        partial(tasks, db),
        Subset(f"file names, e.g. {db.prefix}.series {db.all_data[0]}", db.schema),
        discover=db.discover,
    )
    for db, about in (
        (CE, "CES national employment, hours and earnings (8 files)"),
        (SM, "CES state and metro employment, hours and earnings (10 files)"),
    )
)
