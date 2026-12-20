# FEC: Federal Election Commission

The Federal Election Commission (<https://www.fec.gov/>) regulates and publishes the financing of US federal elections. We collect nothing from it yet.

Access, observed 2026-12-20 on `www.fec.gov` and its S3 bucket: bulk files need no account or key; curl's default User-Agent got 200. [`www.fec.gov/robots.txt`](https://www.fec.gov/robots.txt) asks for 10 seconds between requests. The API needs a free [api.data.gov key](https://api.data.gov/signup/). The law limits use of contributor data: see [Policy](FEC_campaign_finance.md#policy).

## Datasets researched, not collected

| Dataset | Sourcing file | Lake tables |
|---|---|---|
| Campaign finance data | [FEC_campaign_finance.md](FEC_campaign_finance.md) | None |

## Discovering more

| Link | Use |
|---|---|
| [Browse data](https://www.fec.gov/data/browse-data/?tab=bulk-data) | Every bulk file with its description |
| [OpenFEC API](https://api.open.fec.gov/developers/) | Endpoints and limits |
