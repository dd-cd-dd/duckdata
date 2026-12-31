"""GLEIF's Golden Copy: ``lake.raw.gleif.golden_copy`` to ``lake.data.gleif.golden_copy``.

``_tables`` declares the nine tables and the SQL of each, ``_write`` builds, checks and replaces
them. What they mean, and what to do when a check refuses:
``docs/knowledge-base/gleif/golden_copy/clean_tables.md``.
"""

from dd_clean.gleif._tables import GoldenCopyTable
from dd_clean.gleif._write import write

__all__ = ["GoldenCopyTable", "write"]
