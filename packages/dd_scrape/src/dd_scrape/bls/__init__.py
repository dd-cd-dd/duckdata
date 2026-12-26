"""BLS flat files (``time.series`` OEWS and CES; QCEW) into ``lake.raw.bls``.

Each database code has its own schema there, and is a dataset of its own: ``OE`` -> ``oews``,
``CE`` -> ``ces``, ``SM`` -> ``sae``, ``QCEW`` -> ``qcew``. OEWS history (the yearly
``oe.oesm<YY>all`` workbooks) is part of ``OE``.
"""

from typing import Final

from dd_scrape._dataset import Source
from dd_scrape.bls import _qcew as qcew
from dd_scrape.bls._ces import CE, SM
from dd_scrape.bls._common import Bls, bls_table, effective_date
from dd_scrape.bls._oews import OE
from dd_scrape.bls._qcew import QCEW

__all__ = ["CE", "OE", "QCEW", "SM", "SOURCE", "bls_table", "effective_date", "qcew"]

SOURCE: Final[Source[Bls]] = Source(
    "bls", "The US Bureau of Labor Statistics: jobs, wages and hours.", (OE, CE, SM, QCEW)
)
