"""HMDA in the lake: ``lake.raw.ffiec.hmda`` (from ``dd_scrape``) to ``lake.data.hmda.mortgages``.

Eight tables from the snapshot files of each activity year, the dynamic product left in raw:
``loans``, one row per record of the public LAR keyed by ``loan_id`` (the raw row's DuckLake
``rowid``), and the tables that join it on that key (``applicants``, at most two rows a record;
``underwriting``, ``repayment_terms`` and ``subject_properties``, one; ``origination_fees``, one
per originated or purchased loan), with ``census_tracts`` (one row per tract and year) and
``filers`` (the Transmittal Sheet) at their own grain. ``_codes`` holds the code lists, ``_tables``
the schemas and per-row rules, ``_checks`` the checks and ``_write`` the banded build and its
write, one table and year per transaction. The design: ``docs/knowledge-base/ffiec/hmda/
clean_tables.md``; the columns: ``incubator/V22__data_hmda_mortgages.sql``.
"""

from dd_clean.hmda._checks import band_checks, raw_checks, written_checks
from dd_clean.hmda._codes import STATUSES, Status
from dd_clean.hmda._tables import TABLES, HmdaTable, MortgagesTable, rows, tract_rows
from dd_clean.hmda._write import BAND, write, years

__all__ = [
    "BAND",
    "STATUSES",
    "TABLES",
    "HmdaTable",
    "MortgagesTable",
    "Status",
    "band_checks",
    "raw_checks",
    "rows",
    "tract_rows",
    "write",
    "written_checks",
    "years",
]
