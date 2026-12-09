"""FFIEC in the lake, ``lake.raw.ffiec`` to ``lake.data.ffiec``: one sub-package per dataset."""

from dd_clean.ffiec import hmda

__all__ = ["hmda"]
