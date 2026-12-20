# EU: European Union institutions

The European Parliament, Council and Commission publish open data through <https://data.europa.eu/>. We collect nothing under this producer yet.

Access, observed 2026-12-20: no account or key; curl's default User-Agent got 200. [`ec.europa.eu/robots.txt`](https://ec.europa.eu/robots.txt) disallows `/transparencyregister/`, where the register's daily files are served, and [`data.europa.eu/robots.txt`](https://data.europa.eu/robots.txt) disallows the metadata API under `/api/hub/search/`.

## Datasets researched, not collected

| Dataset | Sourcing file | Lake tables |
|---|---|---|
| Transparency Register | [ETR_transparency_register.md](ETR_transparency_register.md) | None |

## Discovering more

| Link | Use |
|---|---|
| [data.europa.eu](https://data.europa.eu/data/datasets?locale=en) | Catalog of EU open data; a JavaScript app |
| [Commission meetings](https://data.europa.eu/data/datasets/european-commission-meetings-with-interest-representatives?locale=en) | Meetings with interest representatives: companion to the register |
