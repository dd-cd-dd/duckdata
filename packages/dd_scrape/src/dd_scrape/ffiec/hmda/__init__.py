"""HMDA's national loan-level files into ``lake.raw.ffiec.hmda``: the 2018+ LAR and TS.

Self-contained: its own session, retry and sink; nothing from ``dd_scrape.bls``.
See ``docs/sourcing/ffiec/HMDA_home_mortgage_disclosure_act.md``.
"""

from dd_scrape.ffiec.hmda._lake import DATASET
from dd_scrape.ffiec.hmda._schemas import SCHEMAS

__all__ = ["DATASET", "SCHEMAS"]
