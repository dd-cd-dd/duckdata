"""The BLS OEWS ``time.series`` database (``/pub/time.series/oe/``) as a ``_common.Database`` descriptor: pure data.

Schemas live in ``dd_scrape.bls._schemas``. See ``docs/oews-extraction-plan.md`` for the reasoning.
"""

from typing import Final

from dd_scrape.bls._common import Database
from dd_scrape.bls._schemas import OE_SCHEMAS

OE: Final = Database(
    prefix="oe",
    schemas=OE_SCHEMAS,
    all_data="oe.data.1.AllData",  # oe.data.0.Current is a byte-identical subset: fetch it only by name
    quoted=frozenset({"oe.occupation"}),  # 6 occupation descriptions are RFC-4180 quoted
    docs=frozenset({"oe.txt", "oe.contacts"}),
)
"""The OEWS database: occupational employment and wages, annual (``A01``), 25-char ``series_id``."""
