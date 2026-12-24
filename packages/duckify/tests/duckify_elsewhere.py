"""A second module with a ``scrape`` command, whose step is not ``test_duckify.scrape``."""

from typing import Final

from duckify import App

app: Final = App(name="elsewhere")


@app.command
def scrape(*names: str) -> int:
    return len(names)
