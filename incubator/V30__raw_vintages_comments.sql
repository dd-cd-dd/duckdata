-- The raw tables whose sinks now insert each upload beside the ones held instead of replacing a
-- file's rows: V21's and V25's comments said a sink replaces, or read as if a file had one upload.
-- Each restates its table's comment with the rule for the current upload, the one
-- `duckdata.current` applies and every clean build reads; the rest is V21's or V25's text, trimmed
-- to stay within five lines. A file that keeps one upload, as every table held when this ran, is
-- read the same either way.

comment on table lake.raw.bls.qcew.agglevel_titles is
'Tell which geography and industry depth a QCEW row is at

Decodes agglvl_code, the only reliable level: area and industry codes mislead
Levels overlap in the singlefiles; fix one agglvl_code or rows count twice
56 levels; the singlefiles hold 44 at most, never the size levels 21-28, 61-64
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date
The clean tables already carry the level as aggregation_level; this is for raw';

comment on table lake.raw.bls.qcew.annual_singlefile is
'Count jobs, pay and employers by area and industry yearly

Pick it over qtrly_singlefile for yearly figures, over clean *_annual for LQs
All levels and rollup owners share it: filter agglvl_code or totals multiply
Withheld N cells, 60% of recent rows, are placeholder zeros
Year Y lands about June of Y+1, revised until the Y+1 Q1 release, unflagged
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date';

comment on table lake.raw.bls.qcew.area_titles is
'Put a name to any QCEW area code, past or present

The only area lookup; the other title tables name industries, owners and levels
One row per area_fips, 4,649 codes; every code in the 1990-2026 data has one
One current list: a retired or redrawn metro code shows its latest title
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date
Join to the raw singlefiles; clean tables already carry its name as area_name';

comment on table lake.raw.bls.qcew.industry_titles is
'Name any QCEW industry code, from all jobs down to NAICS6

Labels industry_code in the raw singlefiles; clean tables carry industry_name
One row per industry_code, 2,678; every code in the 1990-2026 data has one
One current list, not per year; codes of older NAICS versions carry a prefix
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date
No NAICS concordance: codes that split or renumber across versions don''t link';

comment on table lake.raw.bls.qcew.ownership_titles is
'Name who employs: federal, state, local govt or private

Labels own_code in the raw singlefiles; the other title tables label other codes
Eight rows, one per code; 0, 8 and 9 are rollups, so never sum across own_code
Government is own_code 1, 2, 3 (rollup 8), not industry 92 public administration
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date
Clean data.bls.qcew tables already carry the label as ownership: no join needed';

comment on table lake.raw.bls.qcew.qtrly_singlefile is
'Count jobs, pay and employers by area and industry quarterly

Pick it over annual_singlefile for monthly jobs and quarterly wages, 1990 on
All levels and rollup owners share it: filter agglvl_code or totals multiply
Withheld N cells, 57% of recent rows, and - fillers are placeholder zeros
Year Y is revised until the Y+1 Q1 release, unflagged; not seasonally adjusted
Every upload kept: per filename, qtr: last dd_sourced_at of latest dd_as_at_date';

comment on table lake.raw.bls.qcew.size_titles is
'Decode the establishment size class of a raw QCEW row

Labels size_code in the raw singlefiles; sibling title tables label other codes
Ten rows: 0 is all sizes, 1-9 are bands by the establishment''s March employment
The singlefiles only ever hold size_code 0, so the join adds nothing new there
Bands 1-9 are a separate Q1, private-only BLS product the lake does not load
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date';

comment on table lake.raw.ffiec.hmda.lar is
'Who got or was denied a mortgage, where, and at what price

Pick it over ts for loan-level work; ts has only one row per filer per year
A row is an application, purchase or preapproval: filter action_taken first
Fix filename: a year''s snapshot and dynamic rows coexist and double count
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date
Covers 2018-2025 filers above Regulation C thresholds, not all mortgages';

comment on table lake.raw.ffiec.hmda.ts is
'Who filed HMDA each year and how many records each sent

Pick it for filer-level questions: lar carries only lei, not names or supervisor
One row per filer per year and product; fix filename or each filer counts twice
Every upload kept: per filename, last dd_sourced_at of the latest dd_as_at_date
Join lar on activity_year and lei within the same snapshot or dynamic product
Covers 2018-2025; filer counts also move with Regulation C thresholds';

comment on table lake.raw.fred.series.release is
'Which release published a series on a given past date

Pick it over the catalog when a series moved release: the catalog has today''s
One row per interval; a release rename or notes change also starts a new row
A series ALFRED lacks (SP500, DJIA) has one row with null realtime dates
Every pull kept: per series_id, last dd_sourced_at of the latest dd_as_at_date
Typed, with today''s release flagged: data.fred.series._releases';

comment on table lake.raw.fred.series.series is
'Know what a FRED series meant as of each vintage

Metadata history only: values are in observations, the publisher in release
For today''s labels prefer data.fred.series.series; the catalog has no history
One row per metadata version; the current one ends 9999-12-31
Units can change: join observations to the version holding its realtime_start
Every pull kept: per id, the last dd_sourced_at of the latest dd_as_at_date';

comment on table lake.raw.fred.series.tags is
'Classify a series by place, frequency, source or licence

FRED''s keyword labels; place (geo) and source (src) are in no sibling table
One row per tag of a series per pull; joins the siblings on series_id
Every pull kept: per series_id, last dd_sourced_at of the latest dd_as_at_date
FRED keeps no tag history: a pull is the tags of its day, so no as-of
The cc tag is the licence class the catalog lacks; a few series have none';

comment on table lake.raw.fanniemae.sflp.performance is
'Fannie Mae single-family loan performance, as published

One row per loan per monthly reporting period, 114 pipe fields,
one filename partition per acquisition-quarter file (2000Q1 on).
Every release restates every file, and every upload is kept: per filename,
read the last dd_sourced_at of the latest dd_as_at_date.';
