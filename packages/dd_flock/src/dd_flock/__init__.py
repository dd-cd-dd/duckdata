"""dd_flock: put the duckdata lake on the web, and check that the copy there matches.

``build`` writes a catalog whose data path is a URL; ``verify`` compares a local and a remote lake.
"""

import cyclopts

import duckdata

app = cyclopts.App(
    name="dd-flock",
    help="Publish the duckdata lake over HTTPS and verify the copy against the local one.",
)


@app.command
def build(url: str, out: str = "site/catalog.duckdb", local: str = duckdata.LAKE) -> None:
    """Build a copy of the lake's catalog whose data path is ``url``.

    Parameters
    ----------
    url
        Where the lake's data files will be served from, e.g. ``https://mallard.fish/duckdata/``.
    out
        Where to write the catalog.
    local
        The lake to copy the catalog from.
    """
    msg = "dd-flock build is not implemented yet"
    raise NotImplementedError(msg)


@app.command
def verify(remote: str, local: str = duckdata.LAKE) -> None:
    """Check that the remote lake holds the same data as the local one.

    Parameters
    ----------
    remote
        The published lake to attach, e.g. ``ducklake:https://mallard.fish/catalog.duckdb``.
    local
        The lake to compare it against.
    """
    msg = "dd-flock verify is not implemented yet"
    raise NotImplementedError(msg)
