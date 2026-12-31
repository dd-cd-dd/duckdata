# ORCL: Office of the Registrar of Consultant Lobbyists

The Registrar (<https://www.gov.uk/government/organisations/office-of-the-registrar-of-consultant-lobbyists>) keeps the United Kingdom's statutory register of consultant lobbyists. `just scrape --from-scratch orcl rcl` crawls the register and lands it in `duckdata.raw.orcl.rcl`.

Access, observed 2026-12-20 and rechecked 2026-12-21: no account or key. The register on `orcl.my.site.com` returned 200 to curl; the main site, `registrarofconsultantlobbyists.org.uk`, returned 403 on every path tried, and did through the US proxy too on 2026-12-31.

## Datasets we source

| Dataset | Sourcing file | Knowledge base | Lake tables |
|---|---|---|---|
| Register of Consultant Lobbyists | [RCL_register_of_consultant_lobbyists.md](RCL_register_of_consultant_lobbyists.md) | [rcl](../../knowledge-base/orcl/rcl/README.md) | `duckdata.raw.orcl.rcl`: 18 tables ([Raw tables](RCL_register_of_consultant_lobbyists.md#raw-tables)); built from them into `duckdata.data.orcl.rcl`: 13 tables ([clean data dictionary](../../knowledge-base/orcl/rcl/rcl_clean_data_dictionary.md)) |

What the register contains and how to query its clean tables: [ORCL knowledge-base README](../../knowledge-base/orcl/README.md).

Scraper: `packages/dd_scrape/src/dd_scrape/orcl/rcl/` (`just scrape --from-scratch orcl rcl`). Clean tables: `packages/dd_clean/src/dd_clean/orcl/rcl/` (`just build orcl rcl`). Migrations: `incubator/V28__raw_orcl_rcl.sql`, `incubator/V32__data_orcl_rcl.sql`.

## Discovering more

| Link | Use |
|---|---|
| [Register search](https://orcl.my.site.com/CLR_Search) | Lobbyists and clients |
| [Previous versions of the register](https://orcl.my.site.com/CLR_Annual_Returns_Downloads) | Index of every bulk file |
