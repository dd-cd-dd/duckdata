"""Fannie Mae's Single-Family Loan Performance files into ``lake.raw.fanniemae.sflp``."""

from dd_scrape.fanniemae.sflp._lake import COLUMNS, FILENAME, SCHEMA, TABLE

__all__ = ["COLUMNS", "FILENAME", "SCHEMA", "TABLE"]
