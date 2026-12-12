# CFPB: Consumer Financial Protection Bureau

The Consumer Financial Protection Bureau (<https://www.consumerfinance.gov/>) supervises consumer financial products and publishes complaint, mortgage and credit-market data. We collect nothing under this producer yet. HMDA, which the CFPB publishes on behalf of the FFIEC, is sourced under [FFIEC](../ffiec/README.md).

Access, observed 2026-12-12 on `www.consumerfinance.gov`, `files.consumerfinance.gov` and `ffiec.cfpb.gov`: no account or key. A missing, browser-imitating or unrecognised bare User-Agent (`foo/1.0`) got 403; curl's default and `dd-scrape/<version> (<contact>)` got 200. The cause is unverified; do not spoof a browser.

## Datasets researched, not collected

| Dataset | Sourcing file | Lake tables |
|---|---|---|
| Consumer Complaint Database | [CCDB_consumer_complaint_database.md](CCDB_consumer_complaint_database.md) | None |

## Discovering more

| Link | Use |
|---|---|
| [Data and Research](https://www.consumerfinance.gov/data-research/) | Landing page for all CFPB public data |
| [Public Data Inventory](https://www.consumerfinance.gov/data-research/public-data-inventory/) | Catalog of the Bureau's public datasets with data type and update frequency |
| [cfpb on GitHub](https://github.com/cfpb) | Source of the CFPB's data platforms and APIs |
