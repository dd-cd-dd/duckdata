# Call Report delinquencies (not collected)

Found through the [CDR bulk download](https://cdr.ffiec.gov/public/PWS/DownloadBulkData.aspx). Not in the lake yet.

Every insured bank files a quarterly Call Report (FFIEC 031 with foreign offices, 041 domestic only, 051 small banks). Delinquencies are on Schedule RC-N: for about 25 loan categories (construction, CRE, 1-4 family liens, C&I, credit cards, auto, other consumer, leases, held for sale, totals) it reports three columns: past due 30-89 days and still accruing, past due 90+ days and still accruing, and nonaccrual. Charge-offs and recoveries, year to date, are on Schedule RI-B Part I. The UBPR derives ratios from these (30-89 days past due and noncurrent loans as a share of gross loans, net losses), with published formulas, from December 2002.

The bulk download is an ASP.NET form postback with no stable URLs: get the session cookie and `__VIEWSTATE`, then post the product, period ID (opaque, e.g. `154` = 2026-09-30) and format. Plain curl works; no JavaScript. Each quarter (2001 onward) is one zip holding one tab-delimited file per schedule (`FFIEC CDR Call Schedule RCN 09302026.txt`), wide, keyed on `IDRSSD`, with two header rows: MDRM codes, then descriptions. Reports are due 30 days after quarter end (35 for banks with more than one foreign office). Bulk files appear about 45 days after quarter end and are regenerated monthly with amendments overwriting in place, so there is no vintage history. The REST API needs a free account and token, and allows about 2,500 calls per hour, one bank per facsimile.

Researched 2026-12-11.

| Link | Use |
|---|---|
| [CDR additional info](https://cdr.ffiec.gov/Public/HelpFiles/WelcomeAdditionalInfo.htm) | Bulk timing and monthly regeneration |
| [Bulk download](https://cdr.ffiec.gov/public/PWS/DownloadBulkData.aspx) | Call Report and UBPR bulk zips (postback form) |
| [PWS overview](https://cdr.ffiec.gov/public/HelpFiles/PWSInfo.htm) | REST API overview and rate limit |
| [SIS611 API spec](https://cdr.ffiec.gov/public/Files/SIS611_-_Retrieve_Public_Data_via_Web_Service.pdf) | `https://ffieccdr.azure-api.us/public/<Method>` methods, headers, token rules |
| [PWS sign-up](https://cdr.ffiec.gov/public/PWS/PWSPage.aspx) | Account and token for the API |
| [UBPR User's Guide](https://cdr.ffiec.gov/public/DownloadUBPRUserGuide.aspx) | Ratio definitions; pages 8 and 8A cover past due and nonaccrual |
| [XBRL taxonomies](https://cdr.ffiec.gov/public/DownloadTaxonomy.aspx) | Call Report and UBPR taxonomies |
| [MDRM search](https://www.federalreserve.gov/apps/mdrm/data-dictionary), [MDRM.zip](https://www.federalreserve.gov/apps/mdrm/pdf/MDRM.zip) | Data dictionary for the RC-N and RI-B column codes |
| [FFIEC 051 general instructions](https://www.fdic.gov/bank-financial-reports/ffiec-051-general-instructions-december-2025.pdf) | Deadlines and amended reports (031/041 versions unverified) |
| [FFIEC 031 forms page](https://www.ffiec.gov/resources/reporting-forms/ffiec031-background) | Forms and instructions (unverified, 403) |
| [NIC financial data download](https://www.ffiec.gov/npw/FinancialReport/FinancialDataDownload) | FR Y-9C holding company equivalent, Fed-run (unverified, 403) |
