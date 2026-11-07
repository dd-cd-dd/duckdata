"""Every BLS database this package sinks into ``bls.raw``, as pure data.

The ``BlsDatabase`` descriptors ``OE``, ``CE`` and ``SM`` (``time.series`` databases) and ``QCEW``
(the program's zipped CSVs), the exact output schemas they wrap, and the null tokens. Imports only
polars and typing, so ``_common`` (the engine that runs on a ``BlsDatabase``) imports from here
without a cycle. The schema dicts name the *fixed* tables only (mapping files and the series file):
data files are recognised by name pattern (``BlsDatabase.data``) and listed nowhere in code
(``_common.discover`` finds them and ``_common.is_data_file`` recognises them). See
``docs/oews-extraction-plan.md``, ``docs/ces-extraction-plan.md`` and
``docs/qcew-extraction-plan.md`` for the reasoning behind every column.
"""

from collections.abc import Mapping
from typing import Final, Literal, NamedTuple

import polars as pl

type Prefix = Literal["oe", "ce", "sm", "qcew"]
"""The directory/listing and file-name prefix."""

TIME_SERIES_URLS: Final[Mapping[str, str]] = {
    r"(?P<prefix>[a-z]+)\..+": r"https://download.bls.gov/pub/time.series/\g<prefix>/\g<0>"
}
"""A ``time.series`` file lives in the directory named after its prefix, under its own name."""


class BlsDatabase(NamedTuple):
    """Everything that differs between two BLS databases.

    Data files are not enumerated here: any name matching a ``data`` pattern is one
    (``_common.is_data_file``) and the listing (``_common.discover``) is their universe. (No field
    may be called ``index`` or ``count``: those are tuple methods.)
    """

    prefix: Prefix
    schemas: Mapping[str, pl.Schema]
    """Exact output schema of every fixed table, in fetch order. Codes stay String (leading zeros,
    ``11--12``)."""
    data: Mapping[str, pl.Schema]
    """``{full-match name regex: schema}`` of the data files. Every pattern admits only
    ``[A-Za-z0-9._]``, spelt out (never ``\\d`` or ``\\w``, which match any Unicode digit or
    letter), so a data-file name is ASCII and can never escape a URL or a cache path."""
    all_data: tuple[str, ...]
    """The data files that are the union of every other: the only data files in a bare ``fetch``.
    Empty means there is no superset, so every listed data file is a default
    (``_common.defaults``)."""
    quoted: frozenset[str] = frozenset()
    """Files with RFC-4180 quoted fields (read with ``quote_char='"'``); every other file has no
    quoting at all (unless ``dialect`` is ``csv``)."""
    docs: frozenset[str] = frozenset()
    """Prose files: ``discover`` lists them, nothing sinks them."""
    dialect: Literal["tsv", "csv"] = "tsv"
    """``tsv``: tab-separated, quoting only in ``quoted``. ``csv``: comma-separated with RFC-4180
    quoting in every file."""
    listing: Literal["iis", "links"] = "iis"
    """``iis``: ``index_url`` is an IIS ``<pre>`` directory listing with sizes and times. ``links``:
    an HTML page whose hrefs name the data files, sized and dated by a HEAD per file."""
    index_url: str = "https://download.bls.gov/pub/time.series/{prefix}/"
    """Where ``discover`` lists the database, ``.format(prefix=)``-ed. The trailing slash matters:
    without it the IIS server redirects."""
    urls: Mapping[str, str] = TIME_SERIES_URLS
    """``{full-match name regex: re.Match.expand template}``: the first match is the file's URL."""

    @property
    def defaults(self) -> tuple[str, ...]:
        """Every fixed table and ``all_data``, offline: oe/ce/sm only, kept for ``dd_clean``.

        That is what a bare ``fetch`` pulls when there is an ``all_data`` superset (``dd_clean``
        reads ``OE.defaults`` for its raw contract). Without one (``qcew``) the data files come
        from the listing, which only ``_common.defaults`` (what the CLI uses) reads, so this raises
        ``ValueError`` rather than quietly answer with the fixed tables alone.
        """
        if not self.all_data:
            raise ValueError(
                f"{self.prefix} has no all_data superset: use _common.defaults(db), which reads "
                "the listing"
            )
        return (*self.schemas, *self.all_data)


# Shared by every database

DATA_SCHEMA: Final = pl.Schema(
    {
        "series_id": pl.String,
        "year": pl.Int16,
        "period": pl.String,
        "value": pl.Float64,
        "footnote_codes": pl.String,
    }
)
"""Every ``<prefix>.data.*`` file in every ``time.series`` database has exactly these five
columns."""
NULL_TOKENS: Final[Mapping[str, str]] = {
    "value": "-",
    "footnote_codes": "",
    "disclosure_code": "",
    "lq_disclosure_code": "",
    "oty_disclosure_code": "",
}
"""``{column: null token}``, by column name, in whatever file the column appears: a ``value`` of
``-`` is a suppressed observation (the footnote says why) and an empty ``footnote_codes`` (data and
series files) is no footnote. An empty QCEW ``*disclosure_code`` is "disclosed, no flag" (these
names occur only in qcew files, so oe/ce/sm reads are untouched); ``N`` (not disclosable, measures
written as ``0``) and ``-`` (no such cell) stay text. No other column may be null;
``ce.industry.naics_code`` keeps its ``-`` sentinel as text.
"""

OE_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "oe.area": pl.Schema(
        {
            "state_code": pl.String,
            "area_code": pl.String,
            "areatype_code": pl.String,
            "area_name": pl.String,
        }
    ),
    "oe.areatype": pl.Schema({"areatype_code": pl.String, "areatype_name": pl.String}),
    "oe.datatype": pl.Schema({"datatype_code": pl.String, "datatype_name": pl.String}),
    "oe.footnote": pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String}),
    "oe.industry": pl.Schema(
        {
            "industry_code": pl.String,
            "industry_name": pl.String,
            "display_level": pl.Int8,
            "selectable": pl.Boolean,
            "sort_sequence": pl.Int16,
        }
    ),
    "oe.occupation": pl.Schema(
        {
            "occupation_code": pl.String,
            "occupation_name": pl.String,
            "occupation_description": pl.String,
            "display_level": pl.Int8,
            "selectable": pl.Boolean,
            "sort_sequence": pl.Int16,
        }
    ),
    "oe.release": pl.Schema({"release_date": pl.String, "description": pl.String}),
    "oe.seasonal": pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String}),
    "oe.sector": pl.Schema({"sector_code": pl.String, "sector_name": pl.String}),
    "oe.series": pl.Schema(
        {
            "series_id": pl.String,
            "seasonal": pl.String,
            "areatype_code": pl.String,
            "industry_code": pl.String,
            "occupation_code": pl.String,
            "datatype_code": pl.String,
            "state_code": pl.String,
            "area_code": pl.String,
            "sector_code": pl.String,
            "series_title": pl.String,
            "footnote_codes": pl.String,
            "begin_year": pl.Int16,
            "begin_period": pl.String,
            "end_year": pl.Int16,
            "end_period": pl.String,
        }
    ),
}
"""Every fixed tabular file in ``/pub/time.series/oe/`` (the data files ``oe.data.0.Current`` and
``oe.data.1.AllData`` use ``DATA_SCHEMA``); key order is fetch order. Codes stay String (leading
zeros, ``11--12``); nothing uses ``pl.Enum``.
"""
OE: Final = BlsDatabase(
    prefix="oe",
    schemas=OE_SCHEMAS,
    data={r"oe\.data\.[A-Za-z0-9.]+": DATA_SCHEMA},
    # oe.data.0.Current is a byte-identical subset: fetch it only by name
    all_data=("oe.data.1.AllData",),
    quoted=frozenset({"oe.occupation"}),  # 6 occupation descriptions are RFC-4180 quoted
    docs=frozenset({"oe.txt", "oe.contacts"}),
)
"""OEWS, ``/pub/time.series/oe/``: occupational employment and wages, annual (``A01``), 25-char
``series_id``."""

# Shared by both CES databases

_SERIES_COLUMNS_TAIL: Final = {
    "begin_year": pl.Int16,
    "begin_period": pl.String,
    "end_year": pl.Int16,
    "end_period": pl.String,
}
# Mapping files with the same layout in ``ce`` and ``sm`` (``ce.datatype`` and ``sm.data_type``
# share a schema).
FOOTNOTE_SCHEMA: Final = pl.Schema({"footnote_code": pl.String, "footnote_text": pl.String})
PERIOD_SCHEMA: Final = pl.Schema(
    {"period": pl.String, "mm": pl.String, "month": pl.String}
)  # LF-only, space-padded
SEASONAL_SCHEMA: Final = pl.Schema({"seasonal_code": pl.String, "seasonal_text": pl.String})
SUPERSECTOR_SCHEMA: Final = pl.Schema(
    {"supersector_code": pl.String, "supersector_name": pl.String}
)
DATA_TYPE_SCHEMA: Final = pl.Schema({"data_type_code": pl.String, "data_type_text": pl.String})

# ce: CES National

CE_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "ce.datatype": DATA_TYPE_SCHEMA,
    "ce.footnote": FOOTNOTE_SCHEMA,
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
    "ce.period": PERIOD_SCHEMA,
    "ce.seasonal": SEASONAL_SCHEMA,
    "ce.supersector": SUPERSECTOR_SCHEMA,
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
}
"""Every fixed tabular file in ``/pub/time.series/ce/`` (the 55 ``ce.data.*`` files use
``DATA_SCHEMA``); key order is fetch order (mappings, then the series file).
"""
CE: Final = BlsDatabase(
    prefix="ce",
    schemas=CE_SCHEMAS,
    data={r"ce\.data\.[A-Za-z0-9.]+": DATA_SCHEMA},
    # the union of the 50 per-supersector files plus 4 rate series found only here
    all_data=("ce.data.0.AllCESSeries",),
    docs=frozenset({"ce.txt", "ce.contacts"}),
)
"""CES National, ``/pub/time.series/ce/``: 13-char ids, monthly from 1939."""

# sm: CES State and Metro Area

SM_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "sm.area": pl.Schema({"area_code": pl.String, "area_name": pl.String}),
    "sm.data_type": DATA_TYPE_SCHEMA,
    "sm.footnote": FOOTNOTE_SCHEMA,
    "sm.industry": pl.Schema({"industry_code": pl.String, "industry_name": pl.String}),
    "sm.period": PERIOD_SCHEMA,
    "sm.seasonal": SEASONAL_SCHEMA,
    "sm.state": pl.Schema({"state_code": pl.String, "state_name": pl.String}),
    "sm.supersector": SUPERSECTOR_SCHEMA,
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
}
"""Every fixed tabular file in ``/pub/time.series/sm/`` (the 86 ``sm.data.*`` files use
``DATA_SCHEMA``); key order is fetch order (mappings, then the series file).
"""
SM: Final = BlsDatabase(
    prefix="sm",
    schemas=SM_SCHEMAS,
    data={r"sm\.data\.[A-Za-z0-9.]+": DATA_SCHEMA},
    # the union of the 61 per-state files; 0.Current is this from 2006 on
    all_data=("sm.data.1.AllData",),
    docs=frozenset({"sm.txt", "sm.contacts"}),
)
"""CES State and Metro Area, ``/pub/time.series/sm/``: 20-char ids, monthly, mostly from 1990.

The number in a state file name is an index, not the FIPS code (``40.PuertoRico`` is state ``72``).
"""

# qcew: Quarterly Census of Employment and Wages

type QcewKind = Literal["qtrly", "annual"]
"""The two QCEW data-file kinds: ``<year>_qtrly_singlefile`` and ``<year>_annual_singlefile``."""

QCEW_KEYS: Final[Mapping[str, type[pl.DataType]]] = {
    "area_fips": pl.String,
    "own_code": pl.String,
    "industry_code": pl.String,
    "agglvl_code": pl.String,
    "size_code": pl.String,
    "year": pl.Int16,
    "qtr": pl.String,
    "disclosure_code": pl.String,
}
"""The first 8 columns of both data kinds: the 7-column key (``qtr`` is ``1``..``4`` or ``A``) and
the disclosure flag. Codes stay String (``01000``, ``C1018``, ``31-33``)."""
QCEW_MEASURES: Final[Mapping[QcewKind, tuple[str, ...]]] = {
    "qtrly": (
        "qtrly_estabs",
        "month1_emplvl",
        "month2_emplvl",
        "month3_emplvl",
        "total_qtrly_wages",
        "taxable_qtrly_wages",
        "qtrly_contributions",
        "avg_wkly_wage",
    ),
    "annual": (
        "annual_avg_estabs",
        "annual_avg_emplvl",
        "total_annual_wages",
        "taxable_annual_wages",
        "annual_contributions",
        "annual_avg_wkly_wage",
        "avg_annual_pay",
    ),
}
"""The level measures of each data kind, in file column order; the ``lq_`` and ``oty_`` blocks
repeat them."""
_QCEW_SCHEMAS_BY_KIND: Final[Mapping[QcewKind, pl.Schema]] = {
    kind: pl.Schema(
        {**QCEW_KEYS, **dict.fromkeys(measures, pl.Int64)}
        | {"lq_disclosure_code": pl.String}
        | {f"lq_{m}": pl.Float64 for m in measures}
        | {"oty_disclosure_code": pl.String}
        | {
            col: dtype
            for m in measures
            for col, dtype in ((f"oty_{m}_chg", pl.Int64), (f"oty_{m}_pct_chg", pl.Float64))
        }
    )
    for kind, measures in QCEW_MEASURES.items()
}
QCEW_QTRLY_SCHEMA: Final = _QCEW_SCHEMAS_BY_KIND["qtrly"]
"""Every ``qcew.<year>_qtrly_singlefile`` (42 columns, header identical 1990-2026): the keys, the 8
quarterly measures (Int64: wages reach ~3e12), ``lq_disclosure_code`` and 8 location quotients
(Float64), ``oty_disclosure_code`` and each measure's over-the-year ``_chg`` (Int64) and
``_pct_chg`` (Float64), interleaved."""
QCEW_ANNUAL_SCHEMA: Final = _QCEW_SCHEMAS_BY_KIND["annual"]
"""Every ``qcew.<year>_annual_singlefile`` (38 columns, ``qtr = "A"``): the same layout over the 7
annual measures."""
QCEW_SCHEMAS: Final[Mapping[str, pl.Schema]] = {
    "qcew.area_titles": pl.Schema({"area_fips": pl.String, "area_title": pl.String}),
    "qcew.industry_titles": pl.Schema({"industry_code": pl.String, "industry_title": pl.String}),
    "qcew.ownership_titles": pl.Schema({"own_code": pl.String, "own_title": pl.String}),
    "qcew.size_titles": pl.Schema({"size_code": pl.String, "size_title": pl.String}),
    "qcew.agglevel_titles": pl.Schema({"agglvl_code": pl.String, "agglvl_title": pl.String}),
}
"""The 5 title CSVs the ``www.bls.gov/cew/classifications/`` pages link (current vintage, so
historic codes in the data may be orphans); key order is fetch order."""
_CLASSIFICATIONS: Final = "https://www.bls.gov/cew/classifications"
QCEW: Final = BlsDatabase(
    prefix="qcew",
    schemas=QCEW_SCHEMAS,
    data={
        r"qcew\.[0-9]{4}_qtrly_singlefile": QCEW_QTRLY_SCHEMA,
        r"qcew\.[0-9]{4}_annual_singlefile": QCEW_ANNUAL_SCHEMA,
    },
    # no superset across years: every listed yearly file is a default
    all_data=(),
    dialect="csv",
    listing="links",
    index_url="https://www.bls.gov/cew/downloadable-data-files.htm",
    urls={
        r"qcew\.(?P<y>[0-9]{4})_(?P<k>qtrly|annual)_singlefile": (
            r"https://data.bls.gov/cew/data/files/\g<y>/csv/\g<y>_\g<k>_singlefile.zip"
        ),
        r"qcew\.area_titles": f"{_CLASSIFICATIONS}/areas/area-titles-csv.csv",
        r"qcew\.industry_titles": f"{_CLASSIFICATIONS}/industry/industry-titles.csv",
        r"qcew\.ownership_titles": f"{_CLASSIFICATIONS}/ownerships/ownership-titles-csv.csv",
        r"qcew\.size_titles": f"{_CLASSIFICATIONS}/size/size-titles-csv.csv",
        r"qcew\.agglevel_titles": f"{_CLASSIFICATIONS}/aggregation/agg-level-titles-csv.csv",
    },
)
"""QCEW: the quarterly census of UI-covered establishments, employment and wages by area x
ownership x NAICS industry, 1990 on. There is no ``time.series`` ``en`` database any more (404):
the data are the program's zipped CSVs on ``data.bls.gov``, one ``<year>_qtrly_singlefile`` and one
``<year>_annual_singlefile`` per year, each the superset of that year's other products, each its
own table. The universe is the links of ``index_url``. Suppression is ``disclosure_code = "N"`` with
every measure written as ``0``, kept as published. Opt-in: not in the CLI's default ``--db``.
"""
