# Fannie Mae

The Federal National Mortgage Association (Fannie Mae) is the US government-sponsored enterprise that buys single-family mortgages from lenders and guarantees the mortgage-backed securities built from them. For credit-risk-transfer investors it publishes loan-level history of the fixed-rate loans it acquired since 2000: the Single-Family Loan Performance dataset ([landing page](https://capitalmarkets.fanniemae.com/credit-risk-transfer/single-family-credit-risk-transfer/fannie-mae-single-family-loan-performance-data)). People download it through Data Dynamics, a browser portal behind a registered login; programs reach it through the Developer Portal's public API, which is what we use.

Access rules shared by Fannie Mae's hosts:

- **Credentials.** A Developer Portal app's client id and secret (`FANNIE_MAE_CLIENT_ID`, `FANNIE_MAE_CLIENT_SECRET` in `.env`) buy a one-hour bearer token from PingOne (`https://auth.pingone.com/4c2b23f9-52b1-4f8f-aa1f-1d477590770c/as/token`, `client_credentials`, HTTP basic auth). Observed 2026-12-12: `200`, `expires_in` 3600, `scope` `clientcredential`, audience `DeveloperPortal`, no refresh token and no rate-limit headers.
- **The network edge.** `api.fanniemae.com` (CloudFront) refused our network and accepted a US one. On 2026-12-12 every request from our host (a UK residential address) answered `400` with an empty body and `x-cache: Error from cloudfront`, with or without a token and on any path; the same link request sent from Cloudflare's US East answered `200`. So the scraper sends its link requests through `us-proxy`, the Worker of [`infra`](../../../infra/README.md), when `FANNIE_MAE_PROXY` in `.env` holds its base URL (`tofu -chdir=infra output -raw us_proxy`); unset, they go direct, as they can from a US host. PingOne and the presigned S3 URLs answer our host directly and are never proxied, so no file bytes pass through the Worker. The portals (`developer.fanniemae.com`, `capitalmarkets.fanniemae.com`, `www.fanniemae.com`) answered automated requests with CloudFront or Cloudflare `403` bot walls.
- **Licence.** The dataset terms prohibit "distributing data to third parties without the express written consent of Fannie Mae", and the API licence forbids exceeding limits Fannie Mae may change without notice. The rows therefore stay in the local lake: `dd_flock` drops `raw.fanniemae` and `data.fanniemae` from the published copy (`UNPUBLISHED`). Lift that only with written consent.
- **Limits.** The only published number is "capped at 100 files per hour" (FAQ Q17, written about Data Dynamics). No API quota is published; the scraper starts at most one API request per 36 s.

## Datasets we source

| Dataset | Sourcing file | Knowledge base | Lake tables | Cadence |
|---|---|---|---|---|
| Single-Family Loan Performance, primary dataset (every acquisition quarter from 2000Q1) | [SFLP_single_family_loan_performance.md](SFLP_single_family_loan_performance.md) | [sflp](../../knowledge-base/fanniemae/sflp/README.md) | `duckdata.raw.fanniemae.sflp.performance` (local only: not in the published lake) | Quarterly, every release restating every file |

What the rows mean and how to query them: [Fannie Mae knowledge-base README](../../knowledge-base/fanniemae/README.md).

Scraper: `packages/dd_scrape/src/dd_scrape/fanniemae/sflp/` (`dd-scrape fanniemae sflp discover`, `dd-scrape fanniemae sflp fetch`, `just refresh fanniemae`). Migration: `incubator/V25__raw_fanniemae_sflp.sql`. No clean tables yet.

## Discovering more

| Link | Use |
|---|---|
| [Single-Family Loan Performance Data](https://capitalmarkets.fanniemae.com/credit-risk-transfer/single-family-credit-risk-transfer/fannie-mae-single-family-loan-performance-data) | Landing page: release notes, FAQs, file layout, statistical summaries |
| [Glossary and File Layout](https://capitalmarkets.fanniemae.com/media/6931/display) | Field positions, names, formats and SF/CAS availability (5/15/2025 edition, 110 positions) |
| [Loan Performance FAQs](https://capitalmarkets.fanniemae.com/sites/g/files/koqyhd216/files/2024-02/sf-loan-performance-dataset-faqs.pdf) | Population, release timing, download cap, HARP |
| [Developer Portal](https://singlefamily.fanniemae.com/applications-technology/application-programming-interfaces-apis-developer-portal) | Registering an app and the public API catalog (its reference blocked our host) |
| [Data Dynamics](https://loanperformancedata.fanniemae.com/lppub/downloadMonthly.html) | The browser download portal; needs a registered login |
| [Terms and conditions, Fannie Mae datasets](https://www.fanniemae.com/media/document/terms-and-conditions-fannie-mae-datasets-applications.pdf) | The licence (not read: the host blocked automated fetches) |
| [codeofduty3/loansight](https://github.com/codeofduty3/loansight) | Third-party code that used the API successfully in 2026: the only public description of its contract we found, since confirmed by our own requests |

Not collected:

- **HARP dataset and the HARP loan mapping file.** About 1M primary loans refinanced through HARP (2009-04 to 2016-09) and the two-column old-to-new loan id map (FAQ Q66-Q67). Their only documented route is Data Dynamics, an interactive login; no API route is known. If the API serves them, HARP is another `filename` partition of the same table and the mapping file needs a table of its own.
- **Historical credit score files** ([historicalcreditscores.fanniemae.com](https://historicalcreditscores.fanniemae.com/)): VantageScore 4.0, FICO 10T and Fannie Score per loan, acquisitions about 2013-04 to 2025-09. Registration and login only.
- **CAS and CIRT deal files**: the same glossary, per credit-risk-transfer deal reference pool; a different product behind the Data Dynamics login.
- **MBS loan-level disclosures (PoolTalk)**: every loan in Fannie Mae MBS, ARMs included, in another layout.
- The sample CSV and the statistical summary PDFs (aggregates by acquisition year; a possible completeness check later).
