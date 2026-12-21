"""``dd-scrape``: the root cyclopts app, with each data source's sub-app registered on it."""

from typing import Final

from cyclopts import App, Parameter

from dd_scrape import bls, fanniemae, ffiec, fred, orcl, ukec

app: Final = App(
    name="dd-scrape",
    help="Pull external data into the lake's raw layer, typed close to how it is published: BLS "
    "flat files (bls) into lake.raw.bls.*, FFIEC's HMDA national loan-level files (ffiec hmda) "
    "into lake.raw.ffiec.hmda, Fannie Mae's Single-Family Loan Performance quarter files "
    "(fanniemae sflp) into lake.raw.fanniemae.sflp, FRED's catalog of releases, sources, "
    "categories and series (fred catalog) into lake.raw.fred.catalog and its series with every "
    "revision (fred series) into lake.raw.fred.series, the Electoral Commission's political "
    "finance database (ukec pef) into lake.raw.ukec.pef, and the UK Register of Consultant "
    "Lobbyists (orcl rcl: bulk files, search directory and profiles) into lake.raw.orcl.rcl.",
    default_parameter=Parameter(negative_iterable=(), negative_bool=()),
)
app.command(bls.app)
app.command(fanniemae.app)
app.command(ffiec.app)
app.command(fred.app)
app.command(orcl.app)
app.command(ukec.app)
