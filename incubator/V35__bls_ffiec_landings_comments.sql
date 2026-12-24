-- The unit of the QCEW files, the rule `duckdata.current` applies, what a row's dd_sourced_at
-- names (the run that scraped its file), and what landing a year of HMDA again does to loan_id.

comment on table lake.raw.bls.qcew.qtrly_singlefile is
'Count jobs, pay and employers by area and industry quarterly

Pick it over annual_singlefile for monthly jobs and quarterly wages, 1990 on
All levels and rollup owners share it: filter agglvl_code or totals multiply
Withheld N cells, 57% of recent rows, and - fillers are placeholder zeros
Year Y is revised until the Y+1 Q1 release, unflagged; not seasonally adjusted
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date';

comment on column lake.raw.bls.qcew.agglevel_titles.filename is
'Partition key, one value per table: the file whose uploads the table keeps';

comment on column lake.raw.bls.qcew.area_titles.filename is
'Partition key, one value per table: the file whose uploads the table keeps';

comment on column lake.raw.bls.qcew.industry_titles.filename is
'Partition key, one value per table: the file whose uploads the table keeps';

comment on column lake.raw.bls.qcew.ownership_titles.filename is
'Partition key, one value per table: the file whose uploads the table keeps';

comment on column lake.raw.bls.qcew.size_titles.filename is
'Partition key, one value per table: the file whose uploads the table keeps';

comment on column lake.raw.ffiec.hmda.lar.dd_sourced_at is
'Start of the run that scraped the file, to trace a row to its download';

comment on column lake.raw.ffiec.hmda.ts.dd_sourced_at is
'Start of the run that scraped the file, to trace a row to its download';

comment on column lake.data.bls.oews.state.dd_sourced_at is
'Start of the run that scraped the file; traces a row back to its download';

comment on column lake.data.bls.oews.metro.dd_sourced_at is
'Start of the run that scraped the file; traces a row back to its download';

comment on column lake.data.bls.oews.metro_division.dd_sourced_at is
'Start of the run that scraped the file; traces a row back to its download';

comment on column lake.data.bls.oews.nonmetro.dd_sourced_at is
'Start of the run that scraped the file; traces a row back to its download';

comment on column lake.data.bls.oews.national_occupation.dd_sourced_at is
'Start of the run that scraped the file; traces a row back to its download';

comment on column lake.data.bls.oews.national_industry.dd_sourced_at is
'Start of the run that scraped the file; traces a row back to its download';

comment on column lake.data.bls.oews.national_ownership.dd_sourced_at is
'Start of the run that scraped the file; traces a row back to its download';

comment on column lake.data.bls.oews.series.dd_sourced_at is
'Start of the run that scraped the file; traces a row back to its download';

comment on table lake.data.ffiec.hmda.loans is
'Every HMDA record once: filer, kind, outcome and amount

The hub: five tables join here on loan_id, filers on (activity_year, lei)
A row is an application, loan, purchase or preapproval: filter action_taken
Snapshot filings of 2018-2025; late and corrected filings stay in raw
loan_id is the raw row''s id, no loan number: a year landed again gets new ones
Never add originated and purchased rows: one loan can be filed as both';

comment on column lake.data.ffiec.hmda.origination_fees.dd_sourced_at is
'Run that scraped the raw row; landing it again renumbers loan_id: rebuild all';
