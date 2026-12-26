"""CES: ``CE`` (national) and ``SM`` (state and metro, the dataset ``SAE``), in one module.

They share mapping layouts and the series tail. See
``docs/sourcing/bls/CES_current_employment_statistics_national.md`` and its SAE sibling.
"""

from typing import Final

import polars as pl

from dd_scrape._dataset import Dataset, then
from dd_scrape.bls._common import TimeSeries

_SERIES_COLUMNS_TAIL: Final = {
    "begin_year": pl.Int16,
    "begin_period": pl.String,
    "end_year": pl.Int16,
    "end_period": pl.String,
}

CE: Final = TimeSeries(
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
CES: Final = Dataset(
    key="bls.ces",
    about="CES national employment, hours and earnings (8 files)",
    grammar="file names, e.g. ce.series ce.data.0.AllCESSeries",
    check=CE.schema,
    parts=CE.parts,
    discover=CE.discover,
    download=CE.download,
    land=CE.land,
    scrape=then(CE.download, CE.land),
)

SM: Final = TimeSeries(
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
SAE: Final = Dataset(
    key="bls.sae",
    about="CES state and metro employment, hours and earnings (10 files)",
    grammar="file names, e.g. sm.series sm.data.1.AllData",
    check=SM.schema,
    parts=SM.parts,
    discover=SM.discover,
    download=SM.download,
    land=SM.land,
    scrape=then(SM.download, SM.land),
)
