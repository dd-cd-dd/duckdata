"""The BLS OEWS ``time.series`` database as a ``_common.BlsDatabase`` descriptor: pure data.

The directory is ``/pub/time.series/oe/``.

Schemas live in ``dd_scrape.bls._schemas``. See ``docs/oews-extraction-plan.md`` for the reasoning.
"""

from typing import Final

from dd_scrape.bls._common import BlsDatabase
from dd_scrape.bls._schemas import OE_SCHEMAS

OE: Final = BlsDatabase(
    prefix="oe",
    schemas=OE_SCHEMAS,
    # oe.data.0.Current is a byte-identical subset: fetch it only by name
    all_data="oe.data.1.AllData",
    quoted=frozenset({"oe.occupation"}),  # 6 occupation descriptions are RFC-4180 quoted
    docs=frozenset({"oe.txt", "oe.contacts"}),
)
"""The OEWS database: occupational employment and wages, annual (``A01``), 25-char ``series_id``."""
