"""The Senate's financial disclosure reports (eFD) into ``lake.data.senate.financial_disclosures``.

``reports`` has a row per report that any landing of the list names, ``extension_notices`` what a
notice says, ``report_files`` the page images and attachments a report shows, ``report_texts`` the
words of a report filed online, ``search_filters`` the key to the site's codes (``_reports``, with
the pages read by ``_pages``). ``documents`` and ``pages`` are the files themselves
(``dd_clean._documents``). The columns: V47 in ``incubator/``.
"""

from typing import Final

import duckdb

from dd_clean._documents import write_documents
from dd_clean._polars import replace_together, snapshot
from dd_clean.senate.financial_disclosures._reports import (
    DATASET,
    EXTENSION_NOTICES,
    REPORT_FILES,
    REPORT_TEXTS,
    REPORTS,
    SEARCH_FILTERS,
    build_tables,
)

WORKERS: Final = 2
"""Processes that read the files: nearly all are images, which have no text to read."""


def build(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Read the files not read yet, then build the other tables anew; the rows each then has.

    A crawl still running does no harm: a page it has yet to open is ``not_fetched`` in ``reports``
    and a file not landed is not ``is_held`` in ``report_files``, until a later build.
    """
    rows: dict[str, int] = write_documents(con, DATASET, workers=WORKERS)
    built = build_tables(con, snapshot(con))
    staged = [
        (REPORTS, built.reports),
        (EXTENSION_NOTICES, built.extension_notices),
        (REPORT_FILES, built.report_files),
        (REPORT_TEXTS, built.report_texts),
        (SEARCH_FILTERS, built.search_filters),
    ]
    replace_together(con, staged)
    return {**{of.name: frame.height for of, frame in staged}, **rows}
