"""dd_clean: analysis-ready tables built from the lake's raw ones.

``lake.data.<source>.<dataset>.<table>`` from ``lake.raw.<source>.<dataset>.<table>``. One
subpackage per source (``dd_clean.bls``, ``dd_clean.ffiec``, ``dd_clean.fred``, ``dd_clean.orcl``);
``dd_clean.cli`` is the cyclopts entrypoint.
"""

from dd_clean.cli import app

__all__ = ["app"]
