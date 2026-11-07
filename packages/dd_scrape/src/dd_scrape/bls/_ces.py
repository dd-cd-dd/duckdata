"""The two BLS CES ``time.series`` databases as ``_common.BlsDatabase`` descriptors: pure data.

``ce`` is CES National (``/pub/time.series/ce/``, 13-char ids, monthly back to 1939) and ``sm`` is
CES State and Metro Area (``/pub/time.series/sm/``, 20-char ids, monthly, mostly from 1990). Schemas
live in ``dd_scrape.bls._schemas``; the data files (55 ``ce.data.*``, 86 ``sm.data.*``) are not
listed anywhere in code: ``discover`` finds them and ``_common.is_data_file`` recognises them. See
``docs/ces-extraction-plan.md`` for the reasoning.
"""

from typing import Final

from dd_scrape.bls._common import BlsDatabase
from dd_scrape.bls._schemas import CE_SCHEMAS, SM_SCHEMAS

CE: Final = BlsDatabase(
    prefix="ce",
    schemas=CE_SCHEMAS,
    # the union of the 50 per-supersector files plus 4 rate series found only here
    all_data="ce.data.0.AllCESSeries",
    docs=frozenset({"ce.txt", "ce.contacts"}),
)
"""CES National: 13-char ids, monthly from 1939."""

SM: Final = BlsDatabase(
    prefix="sm",
    schemas=SM_SCHEMAS,
    # the union of the 61 per-state files; 0.Current is this from 2006 on
    all_data="sm.data.1.AllData",
    docs=frozenset({"sm.txt", "sm.contacts"}),
)
"""CES State and Metro Area: 20-char ids, monthly, mostly from 1990.

The number in a state file name is an index, not the FIPS code (``40.PuertoRico`` is state ``72``).
"""
