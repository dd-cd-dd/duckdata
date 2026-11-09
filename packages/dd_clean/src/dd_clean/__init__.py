"""dd_clean: analysis-ready ``<source>.data`` tables built from the lake's ``<source>.raw`` ones.

One subpackage per source (``dd_clean.bls``); ``dd_clean.cli`` is the cyclopts entrypoint.
"""

from dd_clean.cli import app

__all__ = ["app"]
