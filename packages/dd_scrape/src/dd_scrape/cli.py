"""``dd-scrape``: the root cyclopts app, with each data source's sub-app registered on it."""

from typing import Final

from cyclopts import App, Parameter

from dd_scrape import bls, hmda

app: Final = App(
    name="dd-scrape",
    help="Pull external data into the lake's raw schemas, typed close to how it is published: BLS "
    "flat files (bls) into lake.bls.raw, HMDA national loan-level files (hmda) into lake.hmda.raw.",
    default_parameter=Parameter(negative_iterable=(), negative_bool=()),
)
app.command(bls.app)
app.command(hmda.app)
