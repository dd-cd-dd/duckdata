"""BLS flat files (``time.series`` OEWS and CES; QCEW) into ``lake.raw.bls``.

Each database code has its own schema there (``BLS_DATASETS``: ``oe`` -> ``oews``, ``ce`` ->
``ces``, ``sm`` -> ``sae``, ``qcew`` -> ``qcew``); each module holds its ``Dataset``. OEWS history
(the yearly ``oe.oesm<YY>all`` workbooks) is part of ``oe``.
"""

from dd_scrape._lineage import LINEAGE_SCHEMA, stamp
from dd_scrape.bls import _ces as ces
from dd_scrape.bls import _oews as oews
from dd_scrape.bls import _qcew as qcew
from dd_scrape.bls._ces import CE, SM
from dd_scrape.bls._common import bls_table, effective_date, file_schema, sink_raw_table
from dd_scrape.bls._oews import OE

__all__ = [
    "CE",
    "LINEAGE_SCHEMA",
    "OE",
    "SM",
    "bls_table",
    "ces",
    "effective_date",
    "file_schema",
    "oews",
    "qcew",
    "sink_raw_table",
    "stamp",
]
