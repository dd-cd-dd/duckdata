# UK Electoral Commission

The Electoral Commission (<https://www.electoralcommission.org.uk/>) regulates party and election finance in the United Kingdom and publishes what parties, donees and campaigners report. `just scrape --from-scratch ukec pef` crawls its political finance database and lands it in `duckdata.raw.ukec.pef`.

Access, observed 2026-12-20 and 2026-12-21: no account or key. HTML pages on both its hosts returned a 403 Cloudflare challenge to curl, and did through the US proxy too on 2026-12-31, so they are browser only; the undocumented `/api/` paths on `search.electoralcommission.org.uk` returned 200. That host has no robots.txt (404); [www's](https://www.electoralcommission.org.uk/robots.txt) disallows its own `/search` paths.

## Datasets

| Dataset | Sourcing file | Lake tables |
|---|---|---|
| Political finance database | [PEF_political_finance.md](PEF_political_finance.md) | Sixteen in `duckdata.raw.ukec.pef`: [Raw tables](PEF_political_finance.md#raw-tables) |

## Discovering more

| Link | Use |
|---|---|
| [Search page](https://search.electoralcommission.org.uk/) | Donations, loans, spending, accounts and registrations; needs a browser |
