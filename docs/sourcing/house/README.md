# US House of Representatives

The Clerk of the House (<https://disclosures-clerk.house.gov/PublicDisclosure>) publishes ethics filings, and the Chief Administrative Officer (<https://www.house.gov/the-house-explained/open-government/statement-of-disbursements>) publishes House spending. We collect nothing from either yet.

Access, observed 2026-12-20 on `disclosures-clerk.house.gov` and `www.house.gov`: no account or key; curl's default User-Agent got 200, with no limit met at about one request a second. `If-Modified-Since` returned 304, a matching `If-None-Match` 200. `www.house.gov` ignores range requests for CSVs and sends the whole file; for PDFs they work. The Clerk's lobbying ZIPs are covered under the [Senate](../senate/LDA_lobbying_disclosure.md).

Two routes need more, both rechecked 2026-12-31: the Senate's financial disclosures, covered here with the House's, need the [US proxy](../../../infra/README.md) and a one-checkbox [use agreement](FD_financial_disclosure_reports.md#keys-and-accounts); searching govinfo for old printed volumes needs a free [api.data.gov key](SOD_statement_of_disbursements.md#keys-and-accounts).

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
| [House handbooks and rules](https://cha.house.gov/handbooks-and-rules) | Committee on House Administration: what offices may spend on |
| [Member list, XML](https://clerk.house.gov/xml/lists/MemberData.xml) | Current Members with Bioguide ID, state and district, for joining these datasets |
| [Foreign Travel Reports](https://disclosures-clerk.house.gov/ForeignTravel) | Official foreign travel paid with public funds, by quarter from 1994, as text and PDF |
| [govinfo Serial Set sitemaps](https://www.govinfo.gov/sitemap/SERIALSET_sitemap_index.xml) | IDs of scanned House documents, older spending and disclosure reports among them |
