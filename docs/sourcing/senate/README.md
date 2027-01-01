# US Senate

The Senate Office of Public Records publishes the financial disclosure reports of Senators and candidates at <https://efdsearch.senate.gov/search/home/> and the gift rule travel filings of Senators and staff at <https://www.senate.gov/legislative/Public_Disclosure/gift-rule-travel.htm>. We collect both, its [post-employment reports](PEN_post_employment_reports.md), the [Report of the Secretary of the Senate](RSS_report_of_the_secretary_of_the_senate.md), the [lobbying filings](LDA_lobbying_disclosure.md), and the Senate's own [lists of Senators and committees](MEM_member_lists.md): `just scrape --from-scratch senate <dataset>` lands one of them in `duckdata.raw.senate`, and `just build senate [<dataset>]` makes its clean tables in `duckdata.data.senate`.

The lobbying filings are at <https://lda.gov/api/>, where it publishes them together with the Clerk of the House. We collect both copies: this one from 1999, and [the House's](../house/LD_lobbying_disclosures.md).

Access, observed 2026-12-20 with curl's default User-Agent: the API, search and document pages of `lda.gov` returned 200 without a key. Its home page and most pages of `www.senate.gov` need the [US proxy](../../../infra/README.md). `efdsearch.senate.gov` needs it too, and a one-checkbox [use agreement](EFD_financial_disclosure_reports.md#agreement). `giftrule-disclosure.senate.gov` answers without the proxy, except its search page, which refuses scripts (403).

## Datasets we source

| Dataset | Sourcing file | Knowledge base | Lake tables |
|---|---|---|---|
| Financial disclosure reports (eFD) | [EFD_financial_disclosure_reports.md](EFD_financial_disclosure_reports.md) | [financial_disclosures](../../knowledge-base/senate/financial_disclosures/README.md) | `duckdata.raw.senate.financial_disclosures`, `duckdata.data.senate.financial_disclosures` |
| Gift Rule / Outside Paid Travel filings | [GRT_gift_rule_travel_filings.md](GRT_gift_rule_travel_filings.md) | [gift_travel](../../knowledge-base/senate/gift_travel/README.md) | `duckdata.raw.senate.gift_travel`, `duckdata.data.senate.gift_travel` |
| Lobbying Disclosure Act filings | [LDA_lobbying_disclosure.md](LDA_lobbying_disclosure.md) | [lobbying_disclosures](../../knowledge-base/senate/lobbying_disclosures/README.md) | `duckdata.raw.senate.lobbying_disclosures`, `duckdata.data.senate.lobbying_disclosures` |
| Post-employment reports | [PEN_post_employment_reports.md](PEN_post_employment_reports.md) | [post_employment](../../knowledge-base/senate/post_employment/README.md) | `duckdata.raw.senate.post_employment`, `duckdata.data.senate.post_employment` |
| Report of the Secretary of the Senate | [RSS_report_of_the_secretary_of_the_senate.md](RSS_report_of_the_secretary_of_the_senate.md) | [disbursements](../../knowledge-base/senate/disbursements/README.md) | `duckdata.raw.senate.disbursements`, `duckdata.data.senate.disbursements` |
| Senators and their committees | [MEM_member_lists.md](MEM_member_lists.md) | [members](../../knowledge-base/senate/members/README.md) | `duckdata.raw.senate.members`, `duckdata.data.senate.members` |

**Senators are in `house.members` too.** Who sat when in either chamber, and the names to find them by, come from the Clerk's and GPO's lists, so they are [under the House](../house/README.md#datasets-we-source). `senate.members` has what only the Senate publishes: its lists of today and its historical pages. Build `house members` and `senate members` before the other Senate datasets, which [find the Bioguide ID of a name there](../../knowledge-base/house/members/clean_tables.md#which-datasets-have-the-id).

What the tables mean and how to query them: [US Senate knowledge-base README](../../knowledge-base/senate/README.md).

Scrapers are in `packages/dd_scrape/src/dd_scrape/senate/` and builds in `packages/dd_clean/src/dd_clean/senate/`, a module or package per dataset. Migrations: `incubator/V*_senate_*.sql`.

## Discovering more

| Link | Use |
|---|---|
| [LDA.gov API documentation](https://lda.gov/api/redoc/v1/) | Every endpoint, field and limit |
| [House Clerk lobbying site](https://lobbyingdisclosure.house.gov/) | Guidance, deadlines and notices for the same filings |
