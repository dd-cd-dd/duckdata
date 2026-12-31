"""GLEIF: ``lake.raw.gleif`` to ``lake.data.gleif``.

``golden_copy``: ``_tables`` declares the nine tables and the SQL of each, ``_write`` builds, checks
and replaces them. ``code_lists``: ``_code_lists`` does both, a list at a time. What they mean, and
what to do when a check refuses: ``clean_tables.md`` in ``docs/knowledge-base/gleif/golden_copy``
and in ``docs/knowledge-base/gleif/code_lists``.
"""

from dd_clean.gleif._code_lists import CODE_LISTS, CodeListName, write_code_list
from dd_clean.gleif._tables import GoldenCopyTable
from dd_clean.gleif._write import write

__all__ = ["CODE_LISTS", "CodeListName", "GoldenCopyTable", "write", "write_code_list"]
