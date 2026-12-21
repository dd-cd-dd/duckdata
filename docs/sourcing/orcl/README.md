# ORCL: Office of the Registrar of Consultant Lobbyists

The Registrar (<https://www.gov.uk/government/organisations/office-of-the-registrar-of-consultant-lobbyists>) keeps the United Kingdom's statutory register of consultant lobbyists. `dd-scrape orcl rcl fetch` downloads the register into the cache and lands it in `duckdata.raw.orcl.rcl`.

Access, observed 2026-12-20 and rechecked 2026-12-21: no account or key. The register on `orcl.my.site.com` returned 200 to curl; the main site, `registrarofconsultantlobbyists.org.uk`, returned 403 on every path tried.

## Datasets we source

| Dataset | Sourcing file | Lake tables |
|---|---|---|
| Register of Consultant Lobbyists | [RCL_register_of_consultant_lobbyists.md](RCL_register_of_consultant_lobbyists.md) | `duckdata.raw.orcl.rcl`: 18 tables ([Raw tables](RCL_register_of_consultant_lobbyists.md#raw-tables)) |

## Discovering more

| Link | Use |
|---|---|
| [Register search](https://orcl.my.site.com/CLR_Search) | Lobbyists and clients |
| [Previous versions of the register](https://orcl.my.site.com/CLR_Annual_Returns_Downloads) | Index of every bulk file |
