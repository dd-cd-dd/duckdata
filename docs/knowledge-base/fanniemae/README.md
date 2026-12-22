# Fannie Mae: Federal National Mortgage Association

Fannie Mae is a US government-sponsored enterprise, in federal conservatorship since 2008, that buys single-family and multifamily mortgages from lenders, pools them into mortgage-backed securities it guarantees, and since 2013 transfers part of their credit risk to private investors. To price that risk it publishes the loan-level history of the loans it acquired: what each loan looked like at origination and how it performed month by month until it paid off, was repurchased or ended in a credit event. The data is administrative, Fannie Mae's own servicing records for the loans in a defined population, not a sample or a market-wide count. This lake holds one Fannie Mae dataset, the primary Single-Family Loan Performance files, in the raw layer only.

- [SFLP: Single-Family Loan Performance](#sflp-single-family-loan-performance): monthly history of fixed-rate loans acquired from 2000, quarterly

## SFLP: Single-Family Loan Performance

Overview and quirks: [sflp/README.md](sflp/README.md); every field: [sflp_data_dictionary.md](sflp/sflp_data_dictionary.md). No clean table yet. On a local `duckdata.open_lake()` connection the table is `lake.raw.fanniemae.sflp.performance`.

### Raw Data: `duckdata.raw.fanniemae.sflp.performance`
One row per loan per monthly reporting period, the 114 pipe fields as text, partitioned by `filename`, the acquisition quarter (`2000Q1` on). 3,407,451,404 rows in 106 quarters as uploaded 2026-08-06 (28.3 GB of parquet).

[Knowledge Base](sflp/sflp_data_dictionary.md)

### Key details
- Counted, not modeled: Fannie Mae's servicing records for its fixed-rate acquisitions (ARMs, interest-only, government-insured, HARP and others excluded).
- Quarterly releases with a four-month lag; every release restates every file.
- Missing values are empty strings, never SQL null; several sentinels are in band ([quirks](sflp/README.md#quirks)).
- Always filter on `filename`: a quarter's partition holds every loan acquired that quarter, and one partition is tens of millions of rows.
- A partition keeps every upload fetched (one each as of the 2026-08-06 upload). The queries below keep only each quarter's current upload, the last `dd_sourced_at` holding the latest `dd_as_at_date`.

### Usage
Loans acquired in 2020Q1 and how many have ever been 90 or more days delinquent:

```sql
select count(distinct loan_identifier) as loans,
       count(distinct loan_identifier) filter (
           where try_cast(current_loan_delinquency_status as integer) >= 3
       ) as ever_90_days
from lake.raw.fanniemae.sflp.performance
where filename = '2020Q1' and dd_sourced_at = (
    select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
    from (select dd_sourced_at, max(dd_as_at_date) as dd_as_at_date
          from lake.raw.fanniemae.sflp.performance where filename = '2020Q1' group by all));
```

How 2020Q1's loans left the book, by zero balance code:

```sql
select zero_balance_code, count(*) as loans
from lake.raw.fanniemae.sflp.performance
where filename = '2020Q1' and zero_balance_code <> '' and dd_sourced_at = (
    select arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
    from (select dd_sourced_at, max(dd_as_at_date) as dd_as_at_date
          from lake.raw.fanniemae.sflp.performance where filename = '2020Q1' group by all))
group by all
order by loans desc;
```

Average original rate and credit score of the loans acquired in each quarter of 2020 (origination fields repeat on every row, so take one per loan):

```sql
select filename, avg(rate) as rate, avg(fico) as fico
from (
    select filename, loan_identifier,
           any_value(try_cast(original_interest_rate as double)) as rate,
           any_value(try_cast(borrower_credit_score_at_origination as integer)) as fico
    from lake.raw.fanniemae.sflp.performance
    where filename like '2020Q%' and (filename, dd_sourced_at) in (
        select filename, arg_max(dd_sourced_at, (dd_as_at_date, dd_sourced_at))
        from (select filename, dd_sourced_at, max(dd_as_at_date) as dd_as_at_date
              from lake.raw.fanniemae.sflp.performance where filename like '2020Q%' group by all)
        group by all)
    group by all
)
group by all
order by filename;
```
