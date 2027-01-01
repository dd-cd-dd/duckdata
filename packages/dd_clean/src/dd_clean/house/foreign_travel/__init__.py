"""The House's foreign travel reports: ``lake.raw.house.foreign_travel`` to ``lake.data``.

``_texts`` reads the tables out of a text, ``_lines`` what their rows say, ``_tables`` declares the
tables and ``_write`` builds, checks and replaces them. What they mean, and what to do when a check
refuses: ``docs/knowledge-base/house/foreign_travel/clean_tables.md``.
"""

from dd_clean.house.foreign_travel._write import build

__all__ = ["build"]
