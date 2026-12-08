# FFIEC: Federal Financial Institutions Examination Council

The Federal Financial Institutions Examination Council is a US interagency body, established in 1979 under the Financial Institutions Regulatory and Interest Rate Control Act of 1978, that sets uniform principles, standards and report forms for the federal examination of financial institutions. Its members are the Federal Reserve Board, the FDIC, the NCUA, the OCC, the CFPB and a State Liaison Committee of state supervisors. It collects no data of its own: it publishes the regulatory filings that institutions submit to its member agencies. Those include quarterly bank financial statements (Call Reports) and the peer-comparison ratios built from them (UBPR), Community Reinvestment Act small business and small farm lending, Home Mortgage Disclosure Act mortgage application records, the tract-level census file used for HMDA and CRA reporting, and institution structure and ownership through the National Information Center. The data is administrative, filed under legal mandate by the institutions each rule covers, so each dataset describes the covered filers, not a sample or a full market. This lake holds one FFIEC dataset: the HMDA public Loan/Application Register and Transmittal Sheet for 2018 onward, which the CFPB collects and publishes on the FFIEC's behalf.

To inspect a table, use `describe duckdata.<layer>.ffiec.<dataset>.<table>`: `information_schema` and `duckdb_tables()` report only the last schema segment, so a dataset's raw and data tables will look like one table. `duckdb_schemas()` keeps the full path in its `parent_schema` column.

- [HMDA: Home Mortgage Disclosure Act](#hmda-home-mortgage-disclosure-act): loan-level mortgage application records and the filer list, annual

## HMDA: Home Mortgage Disclosure Act

Mortgage application records that covered lenders file each year under Regulation C, published by the CFPB on the FFIEC's behalf. Overview and quirks: [hmda/README.md](hmda/README.md). The clean tables are `duckdata.data.hmda.mortgages` (`loans` and the seven tables around it, [clean_tables.md](hmda/clean_tables.md)); in the raw layer every source column is `NOT NULL` and all but `activity_year` (smallint) and `lar_count` (bigint) are text.

### Raw Data: `duckdata.raw.ffiec.hmda.lar`
The public Loan/Application Register. One row per application, origination, purchased loan or preapproval request on which a filer took final action in the year; `action_taken` says which. 99 source columns: loan terms, pricing, property, applicant demographics, property geography down to census tract. 2018-2025, 11.5 to 26.1 million rows per year.

[Knowledge Base](hmda/hmda_lar_data_dictionary.md)

### Raw Data: `duckdata.raw.ffiec.hmda.ts`
The public Transmittal Sheet. One row per filing institution per year: `lei`, the name the filer entered, tax id, supervising `agency_code`, the address of the filer's contact office and `lar_count`, the number of LAR records it submitted. 2018-2025, 4,333 to 5,683 filers per year in the snapshot. Joins to the LAR on (`activity_year`, `upper(lei)`): the 2018 and 2020 snapshot TS hold some LEIs in lowercase.

[Knowledge Base](hmda/hmda_ts_data_dictionary.md)

### Key details
- Administrative filings, not a sample or a model, and not a census: small lenders and 13 transaction types are excluded, and rural lending is under-covered. See [coverage_and_universe.md](hmda/coverage_and_universe.md).
- Annual. `activity_year` is the calendar year of final action; filings are due March 1 of the next year and the snapshot has been released late June to mid July (2025 data: 2026-06-23).
- Two captures of every year share each table and are told apart only by `filename` (`hmda.<snapshot|dynamic>_<year>_<lar|ts>`). Always filter on it, or every filing counts twice. `snapshot` is frozen and citable; `dynamic` adds late filings and resubmissions (2025: 13,558,724 rows against 13,543,606) and is rebuilt weekly at source for the three latest years.
- Rows are records, not loans. Originations are `action_taken = '1'`, applications `'1'` to `'5'`. Purchased loans (`'6'`) can repeat another filer's origination, so originations plus purchases double counts.
- There is no loan id. Records cannot be followed across years or matched between the two captures.
- Missing values are in-band text, never SQL null: `NA`, `Exempt`, `1111`, `8888`, `9999`, `99999` and the empty string. `income` is `NA` on about 14% of rows. Use `try_cast` on numeric columns. Full list: [public_file_modifications_and_sentinels.md](hmda/public_file_modifications_and_sentinels.md).
- `loan_amount` and `property_value` are midpoints of $10,000 intervals, with no upper limit and implausible outliers. Trim before summing or averaging.
- Year-on-year comparisons are affected by changing reporting thresholds (2020 to 2023) and geography vintages (2020 census tracts from 2022, new Connecticut county codes from 2024). See [geography_and_comparability.md](hmda/geography_and_comparability.md).

### Usage
How many applications and originations were there each year, and what share of applications was denied?

```sql
attach 'ducklake:https://mallard.fish/catalog.duckdb' as duckdata (read_only);

select activity_year,
       count(*) as records,
       count(*) filter (where action_taken in ('1','2','3','4','5')) as applications,
       count(*) filter (where action_taken = '1') as originations,
       round(100.0 * count(*) filter (where action_taken = '3')
             / count(*) filter (where action_taken in ('1','2','3','4','5')), 1) as denial_pct,
       -- drops implausible amounts of $50M and over
       round(sum(loan_amount::double) filter (where action_taken = '1' and loan_amount::double < 5e7) / 1e9) as originated_usd_bn
from duckdata.raw.ffiec.hmda.lar
where filename like 'hmda.snapshot_%'
group by all
order by activity_year;
```

Which lenders originated the most home purchase loans in 2025, and at what median interest rate?

```sql
select t.respondent_name, t.agency_code, count(*) as originations,
       round(median(l.interest_rate::double), 3) as median_rate
from duckdata.raw.ffiec.hmda.lar l
join duckdata.raw.ffiec.hmda.ts t
  on t.filename = 'hmda.snapshot_2025_ts' and t.lei = l.lei
where l.filename = 'hmda.snapshot_2025_lar'
  and l.action_taken = '1' and l.loan_purpose = '1'
  and try_cast(l.interest_rate as double) is not null  -- drops 'NA' and 'Exempt'
group by all
order by originations desc
limit 10;
```

For first-lien, owner-occupied, site-built single-family home purchases in 2025, how do denial rates, borrower income and loan size compare across the largest states?

```sql
select state_code,
       count(*) filter (where action_taken = '1') as originations,
       round(100.0 * count(*) filter (where action_taken = '3') / count(*), 1) as denial_pct,
       median(try_cast(income as double)) filter (where action_taken = '1') as median_income_k,
       median(loan_amount::double) filter (where action_taken = '1') as median_loan_usd
from duckdata.raw.ffiec.hmda.lar
where filename = 'hmda.snapshot_2025_lar'
  and action_taken in ('1','2','3','4','5')
  and loan_purpose = '1' and occupancy_type = '1' and lien_status = '1'
  and derived_dwelling_category = 'Single Family (1-4 Units):Site-Built'
  and state_code <> 'NA'
group by all
order by originations desc
limit 10;
```
