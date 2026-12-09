# FFIEC: Federal Financial Institutions Examination Council

The Federal Financial Institutions Examination Council is a US interagency body, established in 1979 under the Financial Institutions Regulatory and Interest Rate Control Act of 1978, that sets uniform principles, standards and report forms for the federal examination of financial institutions. Its members are the Federal Reserve Board, the FDIC, the NCUA, the OCC, the CFPB and a State Liaison Committee of state supervisors. It collects no data of its own: it publishes the regulatory filings that institutions submit to its member agencies. Those include quarterly bank financial statements (Call Reports) and the peer-comparison ratios built from them (UBPR), Community Reinvestment Act small business and small farm lending, Home Mortgage Disclosure Act mortgage application records, the tract-level census file used for HMDA and CRA reporting, and institution structure and ownership through the National Information Center. The data is administrative, filed under legal mandate by the institutions each rule covers, so each dataset describes the covered filers, not a sample or a full market. This lake holds one FFIEC dataset: the HMDA public Loan/Application Register and Transmittal Sheet for 2018 onward, which the CFPB collects and publishes on the FFIEC's behalf.

To inspect a table, use `describe duckdata.raw.ffiec.<dataset>.<table>` (for HMDA's clean tables, whose schema is named for what it holds, `describe duckdata.data.hmda.mortgages.<table>`): `information_schema` and `duckdb_tables()` report only the last schema segment, so a dataset's raw and data tables will look like one table. `duckdb_schemas()` keeps the full path in its `parent_schema` column.

- [HMDA: Home Mortgage Disclosure Act](#hmda-home-mortgage-disclosure-act): loan-level mortgage application records and the filer list, annual

## HMDA: Home Mortgage Disclosure Act

Mortgage application records that covered lenders file each year under Regulation C, published by the CFPB on the FFIEC's behalf. Overview and quirks: [hmda/README.md](hmda/README.md); how the clean tables are derived and queried: [clean_tables.md](hmda/clean_tables.md); what the public file cannot tell: [limitations.md](hmda/limitations.md). The eight clean tables of `duckdata.data.hmda.mortgages` hold the snapshot filings of 2018-2025 with a label for every code and a typed number for every value: query those, and the raw layer for the dynamic product and the columns the clean tables leave out. In the raw layer every source column is `NOT NULL` and all but `activity_year` (smallint) and `lar_count` (bigint) are text. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

### Clean Data: `duckdata.data.hmda.mortgages.loans`
The hub: one row per record of the snapshot LAR (an application, an originated loan, a purchased loan or a preapproval request), keyed by `loan_id`. Who filed it (`lei`), what kind of record it is and how it ended (`action_taken`), who bought it, loan type, purpose and lien, the reverse, open-end and business-purpose flags, `loan_amount_midpoint` and the CFPB's record-level ethnicity, race and sex labels. 137,678,531 rows, 11.5 million (2023) to 26.1 million (2021) a year. [Knowledge Base](hmda/hmda_clean_data_dictionary.md#duckdatadatahmdamortgagesloans)

### Clean Data: `duckdata.data.hmda.mortgages.applicants`
The people on a record: one row for the applicant and a second for the first co-applicant if there is one (`applicant_role`). Ethnicity and race selections as lists with a status saying why a list is empty, sex, whether each was recorded by observation, the age band and the credit score model (never the score). 202,206,485 rows; 45.7% of the records of 2024 have a co-applicant row. [Knowledge Base](hmda/hmda_clean_data_dictionary.md#duckdatadatahmdamortgagesapplicants)

### Clean Data: `duckdata.data.hmda.mortgages.underwriting`
What the decision rested on, one row per record: `income_dollars`, the debt-to-income band (and the whole percent where the file gives one, 36 to 49), the combined loan-to-value ratio, the automated underwriting systems used and the stated denial reasons as lists. 137,678,531 rows. [Knowledge Base](hmda/hmda_clean_data_dictionary.md#duckdatadatahmdamortgagesunderwriting)

### Clean Data: `duckdata.data.hmda.mortgages.repayment_terms`
The contract, one row per record: interest rate, rate spread over the prime benchmark, term, the months until the rate may first change, the prepayment penalty term, each with a `_status`, and the four non-amortizing flags (negative amortization, interest-only, balloon, other). 137,678,531 rows. [Knowledge Base](hmda/hmda_clean_data_dictionary.md#duckdatadatahmdamortgagesrepayment_terms)

### Clean Data: `duckdata.data.hmda.mortgages.origination_fees`
What closing cost, one row per originated or purchased loan: total loan costs or, for loans without a Closing Disclosure, total points and fees (never both), origination charges, discount points and lender credits, in dollars, each with a status. 89,050,188 rows. [Knowledge Base](hmda/hmda_clean_data_dictionary.md#duckdatadatahmdamortgagesorigination_fees)

### Clean Data: `duckdata.data.hmda.mortgages.subject_properties`
Where and what the dwelling is, one row per record: state, county and census tract as reported, the tract vintage, the CFPB's MSA/MD code and that area's median family income, construction method, occupancy, units, `property_value_midpoint` and the manufactured-home and multifamily columns. 137,678,531 rows. [Knowledge Base](hmda/hmda_clean_data_dictionary.md#duckdatadatahmdamortgagessubject_properties)

### Clean Data: `duckdata.data.hmda.mortgages.census_tracts`
The census context the CFPB appends, once per tract and year instead of once per record: population, minority share, tract income relative to its area, owner-occupied units, 1-4 family homes and the median housing age with its censoring status. Only tracts named by a record of the year: 627,934 rows, 83,890 tracts in 2024. [Knowledge Base](hmda/hmda_clean_data_dictionary.md#duckdatadatahmdamortgagescensus_tracts)

### Clean Data: `duckdata.data.hmda.mortgages.filers`
Who the lender behind an `lei` is, one row per filer and year from the snapshot Transmittal Sheet: the name it typed, its federal supervisor (`agency`), tax id, the state, city and ZIP of its contact office, and `lar_count`, its own record total. 39,262 rows, 4,333 (2021) to 5,683 (2018) filers a year. [Knowledge Base](hmda/hmda_clean_data_dictionary.md#duckdatadatahmdamortgagesfilers)

### Raw Data: `duckdata.raw.ffiec.hmda.lar`
The public Loan/Application Register. One row per application, origination, purchased loan or preapproval request on which a filer took final action in the year; `action_taken` says which. 99 source columns: loan terms, pricing, property, applicant demographics, property geography down to census tract. 2018-2025, 11.5 to 26.1 million rows per year and product.

[Knowledge Base](hmda/hmda_lar_data_dictionary.md)

### Raw Data: `duckdata.raw.ffiec.hmda.ts`
The public Transmittal Sheet. One row per filing institution per year: `lei`, the name the filer entered, tax id, supervising `agency_code`, the address of the filer's contact office and `lar_count`, the number of LAR records it submitted. 2018-2025, 4,333 to 5,683 filers per year in the snapshot. Joins to the LAR on (`activity_year`, `upper(lei)`): the 2018 and 2020 snapshot TS hold some LEIs in lowercase.

[Knowledge Base](hmda/hmda_ts_data_dictionary.md)

### Key details
- Administrative filings, not a sample or a model, and not a census: small lenders and 13 transaction types are excluded, and rural lending is under-covered. See [coverage_and_universe.md](hmda/coverage_and_universe.md).
- Annual. `activity_year` is the calendar year of final action; filings are due March 1 of the next year and the snapshot has been released late June to mid July (2025 data: 2026-06-23).
- Two captures of every year. The clean tables hold the `snapshot` only: frozen and citable. The raw tables hold both, told apart only by `filename` (`hmda.<snapshot|dynamic>_<year>_<lar|ts>`): always filter on it there, or every filing counts twice. `dynamic` adds late filings and resubmissions (2025: 13,561,646 rows against 13,543,606) and is rebuilt weekly at source for the three latest years.
- Rows are records, not loans. Originations are `action_taken = 'originated'` (raw `'1'`); applications are every action but `purchased` and the two `preapproval_` ones (raw `'1'` to `'5'`). Purchased loans (`'6'`) can repeat another filer's origination, so originations plus purchases double counts.
- There is no loan id. Records cannot be followed across years or matched between the two captures. `loan_id` is the raw row's id in the lake: it joins the clean tables on `(activity_year, loan_id)` and nothing else, and changes when raw is loaded again.
- Missing values. In the clean tables a number is null with a `_status` beside it saying `not_applicable` or `exempt`, a coded column has a label for each (`not_provided`, `no_co_applicant`), and a null yes/no flag means an exempt filer, except in `applicants`, where a null `ethnicity_observed`, `race_observed`, `sex_observed` or `age_62_or_older` means not applicable (those fields are never exempt); `income_dollars` is null on 11.1% (2018) to 16.2% (2025) of records. In raw they are in-band text, never SQL null (`NA`, `Exempt`, `1111`, `8888`, `9999`, `99999`, the empty string): use `try_cast`. Full list: [public_file_modifications_and_sentinels.md](hmda/public_file_modifications_and_sentinels.md).
- Exempt is unknown, not "no": only small banks and credit unions may leave a data point out, so statistics on exemptable columns over-represent large lenders.
- `loan_amount_midpoint` and `property_value_midpoint` are midpoints of $10,000 intervals, with no upper limit; rates, terms, ratios, incomes and fees are published as filed, outliers and typed sentinels included. Bound them or use medians ([Using the tables](hmda/clean_tables.md#using-the-tables)).
- Year-on-year comparisons are affected by changing reporting thresholds (2020 to 2023) and geography vintages (2020 census tracts from 2022, new Connecticut county codes from 2024). See [geography_and_comparability.md](hmda/geography_and_comparability.md).

### Usage
How many applications and originations were there each year, and what share of decided applications was denied? 2025: 11,766,671 applications, 6,827,891 originations, 22.6% denied (the CFPB's denominator: originated, approved not accepted, denied).

```sql
attach 'ducklake:https://mallard.fish/catalog.duckdb' as duckdata (read_only);

select activity_year,
       count(*) as records,
       count(*) filter (where action_taken not in ('purchased', 'preapproval_denied', 'preapproval_approved_not_accepted')) as applications,
       count(*) filter (where action_taken = 'originated') as originations,
       round(100.0 * count(*) filter (where action_taken = 'denied')
             / count(*) filter (where action_taken in ('originated', 'approved_not_accepted', 'denied')), 1) as denial_pct,
       -- each amount is the midpoint of a $10,000 band; drops implausible amounts of $50M and over
       round(sum(loan_amount_midpoint) filter (where action_taken = 'originated' and loan_amount_midpoint < 5e7) / 1e9) as originated_usd_bn
from duckdata.data.hmda.mortgages.loans
group by all
order by activity_year;
```

Which lenders originated the most home purchase loans in 2025, and at what median interest rate? United Wholesale Mortgage, 237,650 at 6.5%; `hud` on nine of the top ten says they are nondepository lenders.

```sql
-- lei is the key: several lenders can file under one typed name
select f.lei, f.respondent_name, f.agency, count(*) as originations,
       -- the filter drops typed outliers; not_applicable and exempt rates are null and stay out of the median
       round(median(t.interest_rate) filter (where t.interest_rate <= 20), 3) as median_rate
from duckdata.data.hmda.mortgages.loans l
join duckdata.data.hmda.mortgages.filers f using (activity_year, lei)
join duckdata.data.hmda.mortgages.repayment_terms t using (activity_year, loan_id)
where l.activity_year = 2025
  and l.action_taken = 'originated' and l.loan_purpose = 'home_purchase'
group by all
order by originations desc
limit 10;
```

For first-lien, principal-residence, site-built 1-4 unit home purchases in 2025, how do denial rates, borrower income and loan size compare across the largest states? Texas leads with 293,301 originations, 10.3% denied, a median income of $117,000 and a median loan of $315,000; California's medians are $174,000 and $575,000.

```sql
select p.state_code,
       count(*) filter (where l.action_taken = 'originated') as originations,
       round(100.0 * count(*) filter (where l.action_taken = 'denied')
             / count(*) filter (where l.action_taken in ('originated', 'approved_not_accepted', 'denied')), 1) as denial_pct,
       median(u.income_dollars) filter (where l.action_taken = 'originated') as median_income_usd,
       median(l.loan_amount_midpoint) filter (where l.action_taken = 'originated') as median_loan_usd
from duckdata.data.hmda.mortgages.loans l
join duckdata.data.hmda.mortgages.subject_properties p using (activity_year, loan_id)
join duckdata.data.hmda.mortgages.underwriting u using (activity_year, loan_id)
where l.activity_year = 2025
  and l.action_taken in ('originated', 'approved_not_accepted', 'denied', 'withdrawn', 'closed_incomplete')
  and l.loan_purpose = 'home_purchase' and l.lien_status = 'first_lien'
  and p.occupancy_type = 'principal_residence' and p.construction_method = 'site_built'
  and p.total_units is not null  -- 1 to 4 units
  and p.state_code is not null
group by all
order by originations desc
limit 10;
```

The same questions over the raw tables, and the dynamic product: [hmda/README.md](hmda/README.md#querying).
