# FFIEC / CFPB

The Federal Financial Institutions Examination Council (FFIEC) is the interagency body of US bank, credit union and consumer-finance regulators. For HMDA, the only data we source from it, the CFPB runs the filing platform and publishes the data on the FFIEC's behalf ([CFPB HMDA page](https://www.consumerfinance.gov/data-research/hmda/)), so the relevant hosts are CFPB-operated: the site and APIs at `https://ffiec.cfpb.gov` (a JavaScript app; its source is [cfpb/hmda-frontend](https://github.com/cfpb/hmda-frontend), the backend [cfpb/hmda-platform](https://github.com/cfpb/hmda-platform)) and the bulk files at `https://files.ffiec.cfpb.gov` (no directory listing; URLs are built from patterns). Access is anonymous HTTPS: no account, key or documented rate limit, and `https://ffiec.cfpb.gov/robots.txt` allows everything. The FFIEC's own products (CRA, census, NIC, Call Reports) live on separate hosts, `www.ffiec.gov` and `cdr.ffiec.gov`, with their own access rules; we source none of them.

Access notes shared by the CFPB hosts, observed from our host on 2026-11-09 (details in the [HMDA sourcing file](HMDA_home_mortgage_disclosure_act.md#access)):

- No User-Agent requirement is documented. `dd-scrape/<version> (<contact>)`, `python-requests` and curl's default all got 200 on `ffiec.cfpb.gov`, `files.ffiec.cfpb.gov` and `www.consumerfinance.gov`; a browser-imitating `Mozilla/5.0 ... Firefox` User-Agent got 403 on all three. The cause is unverified (bot filtering is the likely one); do not spoof a browser.
- `www.ffiec.gov` answers every automated request with a CAPTCHA page (403), `robots.txt` included, directly and through the US proxy (2026-12-31): browser only. Links to it below are therefore marked unverified: the URLs come from a web search index, not from a request.
- Files are replaced in place at a stable URL; change detection is `HEAD` plus `Last-Modified`. Corrections are announced only in the site's change log.

## Datasets we source

| Dataset | Sourcing file | Knowledge base | Lake tables | Cadence |
|---|---|---|---|---|
| HMDA public LAR and Transmittal Sheet, 2018+ (Snapshot and Dynamic national files) | [HMDA_home_mortgage_disclosure_act.md](HMDA_home_mortgage_disclosure_act.md) | [hmda](../../knowledge-base/ffiec/hmda/README.md) | `duckdata.raw.ffiec.hmda.lar`, `duckdata.raw.ffiec.hmda.ts`; built from the snapshot files into `duckdata.data.ffiec.hmda`: `loans`, `applicants`, `underwriting`, `repayment_terms`, `origination_fees`, `subject_properties`, `census_tracts`, `filers` ([clean data dictionary](../../knowledge-base/ffiec/hmda/hmda_clean_data_dictionary.md)) | Snapshot: annual, a new year around late June. Dynamic: rebuilt weekly for the three most recent years |

What the dataset contains and how to query its clean tables: [FFIEC knowledge-base README](../../knowledge-base/ffiec/README.md).

Scraper: `packages/dd_scrape/src/dd_scrape/ffiec/hmda/` (`uv run dd-scrape discover ffiec hmda`, `just scrape <--from-scratch|--if-changed> ffiec hmda`). Migration: `incubator/V6__raw_ffiec_hmda.sql`. Clean tables: `packages/dd_clean/src/dd_clean/ffiec/hmda/` (`just build ffiec hmda`), migration `incubator/V22__data_ffiec_hmda.sql`.

## Discovering more

HMDA platform (CFPB, `ffiec.cfpb.gov`):

| Link | Use |
|---|---|
| [Data Publication](https://ffiec.cfpb.gov/data-publication/) | Index of every published HMDA product: snapshot, one-year, three-year and dynamic national files, modified LAR, disclosure and aggregate reports. File URLs are only in the JavaScript |
| [`src/data-publication/constants/`](https://github.com/cfpb/hmda-frontend/tree/master/src/data-publication/constants) | The file URL lists behind that page, readable as source |
| [`prod-config.json`](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/common/constants/prod-config.json) | Machine-readable years per product (`dataPublicationYears`) and the filing/resubmission windows |
| [Documentation](https://ffiec.cfpb.gov/documentation/) | Schemas, field definitions, FAQs and API docs for all HMDA products |
| [Updates and notes](https://ffiec.cfpb.gov/updates-notes) ([source](https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/updates-notes/change-log.md)) | Change log: releases, corrections and republications. The closest thing to a release calendar; no forward-looking publication schedule was found |
| [Data collection timelines](https://ffiec.cfpb.gov/documentation/faq/data-collection-timelines) | Filing deadlines and the three-year collection/resubmission window that drives dynamic-file revisions |
| [Data Browser](https://ffiec.cfpb.gov/data-browser/) and its [API](https://ffiec.cfpb.gov/documentation/api/data-browser/) | Filtered subsets and aggregations of the 2018+ LAR; useful for spot checks, unsuitable for bulk |
| [Tools](https://ffiec.cfpb.gov/tools/) | Rate spread calculator (APOR tables), check digit, file format verification |
| [cfpb/hmda-platform docs](https://cfpb.github.io/hmda-platform/) | Backend API documentation |

CFPB and FFIEC more broadly:

| Link | Use |
|---|---|
| [CFPB HMDA](https://www.consumerfinance.gov/data-research/hmda/) | Annual data-point articles and context; [historic data](https://www.consumerfinance.gov/data-research/hmda/historic-data/) indexes the 2007-2017 LAR files |
| [CFPB Data and Research](https://www.consumerfinance.gov/data-research/) | Landing page for all CFPB public data |
| [CFPB Public Data Inventory](https://www.consumerfinance.gov/data-research/public-data-inventory/) | Catalog of the Bureau's public datasets with data type and update frequency |
| [FFIEC Census and Demographic Data](https://www.ffiec.gov/data/census), [flat files](https://www.ffiec.gov/data/census/flat-files) | Annual tract-level census file used for HMDA and CRA reporting (unverified, 403) |
| [FFIEC CRA](https://www.ffiec.gov/data/cra), [data products](https://www.ffiec.gov/data/cra/data-products) | CRA aggregate and disclosure flat files (unverified, 403) |
| [FFIEC CDR bulk download](https://cdr.ffiec.gov/public/PWS/DownloadBulkData.aspx) | Call Report and UBPR bulk data, tab-delimited or XBRL |

Notable datasets we do not collect:

- Other HMDA products: one-year and three-year national datasets, 2017 and 2007-2017 historic LAR, modified LAR, reporter panel, MSA/MD file, disclosure and aggregate reports, APOR tables. URLs and notes are in the [HMDA sourcing file](HMDA_home_mortgage_disclosure_act.md#not-collected).
- [Philadelphia Fed HMDA Lender File](https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/home-mortgage-disclosure-act-lender-file): filer attributes (RSSD, parent, assets); the successor to the discontinued HMDA reporter panel. Not an FFIEC product.
- FFIEC census flat file: tract income level and demographics by year; the source of the `tract_*` columns appended to the public LAR.
- FFIEC CRA aggregate and disclosure flat files: small business, small farm and community development lending by institution and geography.
- FFIEC Call Reports (forms 031/041/051) and UBPR via the CDR: quarterly bank financials. Delinquency schedules, bulk files and API notes: [CALL_call_report_delinquencies.md](CALL_call_report_delinquencies.md).
- FFIEC National Information Center (`https://www.ffiec.gov/npw/`, unverified, 403): institution attributes, ownership relationships and history, keyed by RSSD.
- [CFPB Consumer Complaint Database](https://www.consumerfinance.gov/data-research/consumer-complaints/) ([API](https://cfpb.github.io/api/ccdb/)): complaint-level records. Not an FFIEC product; bulk files and API notes: [CCDB_consumer_complaint_database.md](../cfpb/CCDB_consumer_complaint_database.md).
- [CFPB credit card agreements and Terms of Credit Card Plans survey](https://www.consumerfinance.gov/data-research/credit-card-data/), [Consumer Credit Trends](https://www.consumerfinance.gov/data-research/consumer-credit-trends/), [Mortgage Performance Trends](https://www.consumerfinance.gov/data-research/mortgage-performance-trends/).
