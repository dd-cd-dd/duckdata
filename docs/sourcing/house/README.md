# US House of Representatives

The Clerk of the House (<https://disclosures-clerk.house.gov/PublicDisclosure>) publishes ethics filings and, on a [host of its own](https://disclosurespreview.house.gov/), lobbying filings; the Chief Administrative Officer (<https://www.house.gov/the-house-explained/open-government/statement-of-disbursements>) publishes House spending. We collect the spending; the Clerk's financial disclosure, gift travel, lobbying and post-employment filings; the foreign travel reports, which the Clerk posts and the Congressional Record prints; the old spending reports and disclosure volumes that GPO has scanned (<https://www.govinfo.gov/>); and who sat in Congress, from the Clerk's lists of Members (<https://clerk.house.gov/>) and GPO's records. `just scrape --from-scratch house <dataset>` lands one of them in `duckdata.raw.house`, and `just build house [<dataset>]` makes its clean tables in `duckdata.data.house`.

Access, observed 2026-12-20 on `disclosures-clerk.house.gov` and `www.house.gov`: no account or key; curl's default User-Agent got 200, with no limit met at about one request a second. `If-Modified-Since` returned 304, a matching `If-None-Match` 200. PDFs answer `If-Modified-Since` the same way. `www.house.gov` ignores range requests for CSVs and sends the whole file; for PDFs they work. The Clerk's lobbying ZIPs, on `disclosurespreview.house.gov`, have [answers of their own](LD_lobbying_disclosures.md#access).

Old printed volumes on govinfo are [listed without a key](SDS_disbursement_scans.md#access); only its search API needs one. The Senate's counterparts are under [US Senate](../senate/README.md).

## Datasets we source

| Dataset | Sourcing file | Knowledge base | Lake tables |
|---|---|---|---|
| Financial Disclosure Reports | [FD_financial_disclosure_reports.md](FD_financial_disclosure_reports.md) | [financial_disclosures](../../knowledge-base/house/financial_disclosures/README.md) | `duckdata.raw.house.financial_disclosures`, `duckdata.data.house.financial_disclosures` |
| Gift Travel Filings | [GTF_gift_travel_filings.md](GTF_gift_travel_filings.md) | [gift_travel](../../knowledge-base/house/gift_travel/README.md) | `duckdata.raw.house.gift_travel`, `duckdata.data.house.gift_travel` |
| Foreign Travel Reports | [FTR_foreign_travel_reports.md](FTR_foreign_travel_reports.md) | [foreign_travel](../../knowledge-base/house/foreign_travel/README.md) | `duckdata.raw.house.foreign_travel`, `duckdata.data.house.foreign_travel` |
| Lobbying disclosures (LD-1, LD-2, LD-203) | [LD_lobbying_disclosures.md](LD_lobbying_disclosures.md) | [lobbying_disclosures](../../knowledge-base/house/lobbying_disclosures/README.md) | `duckdata.raw.house.lobbying_disclosures`, `duckdata.data.house.lobbying_disclosures` |
| Statement of Disbursements | [SOD_statement_of_disbursements.md](SOD_statement_of_disbursements.md) | [disbursements](../../knowledge-base/house/disbursements/README.md) | `duckdata.raw.house.disbursements`, `duckdata.data.house.disbursements` |
| Scanned disbursement reports, 1824 to 1994 | [SDS_disbursement_scans.md](SDS_disbursement_scans.md) | [disbursement_scans](../../knowledge-base/house/disbursement_scans/README.md) | `duckdata.raw.house.disbursement_scans`, `duckdata.data.house.disbursement_scans` |
| Printed financial disclosure volumes, 1982 to 1991 | [FDP_printed_financial_disclosures.md](FDP_printed_financial_disclosures.md) | [printed_financial_disclosures](../../knowledge-base/house/printed_financial_disclosures/README.md) | `duckdata.raw.house.printed_financial_disclosures`, `duckdata.data.house.printed_financial_disclosures` |
| Members of Congress by Bioguide ID | [MEM_member_lists.md](MEM_member_lists.md) | [members](../../knowledge-base/house/members/README.md) | `duckdata.raw.house.members`, `duckdata.data.house.members` |
| Post-employment notifications | [PEN_post_employment_notifications.md](PEN_post_employment_notifications.md) | [post_employment](../../knowledge-base/house/post_employment/README.md) | `duckdata.raw.house.post_employment`, `duckdata.data.house.post_employment` |

**Both chambers are in `house.members`.** The Clerk's lists and GPO's records of hearings, the Congressional Record and the History of Bills name Senators and Representatives alike, and one scrape reads them, so `persons`, `terms`, `name_keys` and `biographies` are of both. What only the Senate publishes is in [`senate.members`](../senate/README.md). Build `house members` and `senate members` before the other House and Senate datasets, which [find the Bioguide ID of a name there](../../knowledge-base/house/members/clean_tables.md#which-datasets-have-the-id).

What the tables mean and how to query them: [US House knowledge-base README](../../knowledge-base/house/README.md).

Scrapers are in `packages/dd_scrape/src/dd_scrape/house/` and builds in `packages/dd_clean/src/dd_clean/house/`, a module or package per dataset. Migrations: `incubator/V*_house_*.sql`.

## Discovering more

| Link | Use |
|---|---|
| [Public disclosure index](https://disclosures-clerk.house.gov/PublicDisclosure) | Every Clerk disclosure type, including foreign travel |
| [House Committee on Ethics](https://ethics.house.gov/forms/) | Forms and guides that define the fields |
| [House handbooks and rules](https://cha.house.gov/handbooks-and-rules) | Committee on House Administration: what offices may spend on |
| [govinfo Serial Set sitemaps](https://www.govinfo.gov/sitemap/SERIALSET_sitemap_index.xml) | IDs of scanned House documents, older spending and disclosure reports among them |
