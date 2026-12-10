"""duckify re-exports cyclopts' own objects, not look-alikes."""

import cyclopts

import duckify


def test_passthrough_is_identity() -> None:
    assert (duckify.App, duckify.Parameter, duckify.Token) == (
        cyclopts.App,
        cyclopts.Parameter,
        cyclopts.Token,
    )
