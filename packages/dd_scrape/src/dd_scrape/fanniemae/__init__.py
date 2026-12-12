"""Fannie Mae's public files into ``lake.raw.fanniemae``: one sub-package per dataset."""

from dd_scrape.fanniemae import sflp

__all__ = ["sflp"]
