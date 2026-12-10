"""A second module with a ``fetch`` command, whose step must not share ``test_duckify.fetch``'s."""

from typing import Final

from duckify import App

app: Final = App(name="elsewhere")


@app.command
def fetch(*names: str) -> int:
    return len(names)
