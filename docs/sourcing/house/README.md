# US House of Representatives

The Clerk of the House (<https://disclosures-clerk.house.gov/PublicDisclosure>) publishes ethics filings, and the Chief Administrative Officer (<https://www.house.gov/the-house-explained/open-government/statement-of-disbursements>) publishes House spending. We collect nothing from either yet.

Access, observed 2026-12-20 on `disclosures-clerk.house.gov` and `www.house.gov`: no account or key; curl's default User-Agent got 200, with no limit met at about one request a second. `If-Modified-Since` returned 304, a matching `If-None-Match` 200. `www.house.gov` ignores range requests for CSVs and sends the whole file. The Clerk's lobbying ZIPs are covered under the [Senate](../senate/LDA_lobbying_disclosure.md). Policies differ by dataset and are in each file; the law limits use of [financial disclosures](FD_financial_disclosure_reports.md#policy).

## Datasets researched, not collected

| Dataset | Sourcing file | Lake tables |
|---|---|---|
| Statement of Disbursements | [SOD_statement_of_disbursements.md](SOD_statement_of_disbursements.md) | None |
| Gift Travel Filings | [GTF_gift_travel_filings.md](GTF_gift_travel_filings.md) | None |
| Financial Disclosure Reports, with the Senate's eFD | [FD_financial_disclosure_reports.md](FD_financial_disclosure_reports.md) | None |

## Discovering more

| Link | Use |
|---|---|
| [Public disclosure index](https://disclosures-clerk.house.gov/PublicDisclosure) | Every Clerk disclosure type, including foreign travel and post-employment notices |
| [House Committee on Ethics](https://ethics.house.gov/forms/) | Forms and guides that define the fields |
