"""Fannie Mae's SF Loan Performance files into ``lake.raw.fanniemae.sflp``.

Every primary acquisition-quarter file, 2000Q1 to the latest, from the Developer Portal's public
API (``_source``), sunk one ``filename`` partition per quarter into ``performance`` (``_lake``).
Self-contained: its own sessions, retry and sink. See
``docs/sourcing/fanniemae/SFLP_single_family_loan_performance.md``.
"""

from dd_scrape.fanniemae.sflp._lake import COLUMNS, DATASET

__all__ = ["COLUMNS", "DATASET"]
