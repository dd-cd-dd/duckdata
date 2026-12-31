# US Senate

The Senate Office of Public Records publishes lobbying filings at <https://lda.gov/api/>, together with the Clerk of the House. We collect nothing from it yet.

Access, observed 2026-12-20 with curl's default User-Agent: the API, search and document pages of `lda.gov` returned 200 without a key; its home page returned 403. Most pages of `www.senate.gov` need the [US proxy](../../../infra/README.md). Senate financial disclosures (`efdsearch.senate.gov`, through the proxy) are covered under the [House](../house/FD_financial_disclosure_reports.md).

## Datasets researched, not collected

| Dataset | Sourcing file | Lake tables |
|---|---|---|
| Lobbying Disclosure Act filings | [LDA_lobbying_disclosure.md](LDA_lobbying_disclosure.md) | None |

## Discovering more

| Link | Use |
|---|---|
| [LDA.gov API documentation](https://lda.gov/api/redoc/v1/) | Every endpoint, field and limit |
| [House Clerk lobbying site](https://lobbyingdisclosure.house.gov/) | Guidance, deadlines and notices for the same filings |
