-- The unit of the QCEW yearly files, the rule `duckdata.current` applies, and what a row's
-- dd_sourced_at names: the run that scraped its file.

comment on table lake.raw.bls.qcew.qtrly_singlefile is
'Count jobs, pay and employers by area and industry quarterly

Pick it over annual_singlefile for monthly jobs and quarterly wages, 1990 on
All levels and rollup owners share it: filter agglvl_code or totals multiply
Withheld N cells, 57% of recent rows, and - fillers are placeholder zeros
Year Y is revised until the Y+1 Q1 release, unflagged; not seasonally adjusted
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date';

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

comment on column lake.data.ffiec.hmda.origination_fees.dd_sourced_at is
'Run that scraped the raw row; landing it again renumbers loan_id: rebuild all';
