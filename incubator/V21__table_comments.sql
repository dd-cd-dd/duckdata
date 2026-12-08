-- Why someone would use each table, laid out as a git commit message: a summary line, a blank line,
-- then what to know before querying it. Shown by `duckdb_tables()`, beside V20's column comments.

comment on table lake.raw.bls.qcew.agglevel_titles is
'Tell which geography and industry depth a QCEW row is at

Decodes agglvl_code, the only reliable level: area and industry codes mislead
Levels overlap in the singlefiles; fix one agglvl_code or rows count twice
56 levels; the singlefiles hold 44 at most, never the size levels 21-28, 61-64
Joins on agglvl_code to qtrly_singlefile and annual_singlefile
The clean tables already carry the level as aggregation_level; this is for raw';

comment on table lake.raw.bls.qcew.annual_singlefile is
'Count jobs, pay and employers by area and industry yearly

Pick it over qtrly_singlefile for yearly figures: own disclosure, unrounded pay
Pick it over lake.data.bls.qcew *_annual for BLS''s own LQs and oty_ changes
All levels and rollup owners share it: filter agglvl_code or totals multiply
Withheld N cells, 60% of recent rows, are placeholder zeros
Year Y lands about June of Y+1, revised until the Y+1 Q1 release, unflagged';

comment on table lake.raw.bls.qcew.area_titles is
'Put a name to any QCEW area code, past or present

The only area lookup; the other title tables name industries, owners and levels
One row per area_fips, 4,649 codes; every code in the 1990-2026 data has one
One current list: a retired or redrawn metro code shows its latest title
So a title can misname an old year, when a metro code covered other counties
Join to the raw singlefiles; clean tables already carry its name as area_name';

comment on table lake.raw.bls.qcew.industry_titles is
'Name any QCEW industry code, from all jobs down to NAICS6

Labels industry_code in the raw singlefiles; clean tables carry industry_name
One row per industry_code, 2,678; every code in the 1990-2026 data has one
One current list, not per year; codes of older NAICS versions carry a prefix
Titles do not give the level; read agglvl_code from the data row instead
No NAICS concordance: codes that split or renumber across versions don''t link';

comment on table lake.raw.bls.qcew.ownership_titles is
'Name who employs: federal, state, local govt or private

Labels own_code in the raw singlefiles; the other title tables label other codes
Eight rows, one per code; 0, 8 and 9 are rollups, so never sum across own_code
Government is own_code 1, 2, 3 (rollup 8), not industry 92 public administration
BLS''s current list, not the data year''s; code 4 is titled but never occurs
Clean data.bls.qcew tables already carry the label as ownership: no join needed';

comment on table lake.raw.bls.qcew.qtrly_singlefile is
'Count jobs, pay and employers by area and industry quarterly

Pick it over annual_singlefile for monthly jobs and quarterly wages, 1990 on
All levels and rollup owners share it: filter agglvl_code or totals multiply
Withheld N cells, 57% of recent rows, and - fillers are placeholder zeros
Year Y is revised until the Y+1 Q1 release, unflagged; not seasonally adjusted
Codes join the *_titles tables; data.bls.qcew clean tables resolve these traps';

comment on table lake.raw.bls.qcew.size_titles is
'Decode the establishment size class of a raw QCEW row

Labels size_code in the raw singlefiles; sibling title tables label other codes
Ten rows: 0 is all sizes, 1-9 are bands by the establishment''s March employment
The singlefiles only ever hold size_code 0, so the join adds nothing new there
Bands 1-9 are a separate Q1, private-only BLS product the lake does not load
Clean data.bls.qcew tables drop size_code as a constant: no join needed there';

comment on table lake.raw.ffiec.hmda.lar is
'Who got or was denied a mortgage, where, and at what price

Pick it over ts for loan-level work; ts has only one row per filer per year
A row is an application, purchase or preapproval: filter action_taken first
Fix filename: a year''s snapshot and dynamic rows coexist and double count
Covers 2018-2025 filers above Regulation C thresholds, not all mortgages
Joins ts on lei, activity_year in one product; no loan id links years';

comment on table lake.raw.ffiec.hmda.ts is
'Who filed HMDA each year and how many records each sent

Pick it for filer-level questions: lar carries only lei, not names or supervisor
One row per filer per year and product; fix filename or each filer counts twice
Join lar on activity_year and lei within the same snapshot or dynamic product
Covers 2018-2025; filer counts also move with Regulation C thresholds
No RSSD id, parent or assets here; the address is the filer''s, not its market';

comment on table lake.data.bls.oews.metro is
'Compare an occupation''s jobs and pay across US metro areas

One row per year, metro and occupation; all industries and owners only
Never add metro_division: its rows sit inside these metros, May 2011-2017 only
Multi-state metros sit under no state; metro plus nonmetro falls short of the US
Areas are redrawn per area_vintage (380 in 2011, 393 from 2024): compare in one
Joins QCEW msa on (year, metro_code) from May 2024; series on 00 || metro_code';

comment on table lake.data.bls.oews.metro_division is
'Occupation jobs and pay within the parts of big metros

Pick over metro to see sub-areas the largest metros are split into
May 2011 to May 2017 only: 34 divisions through 2014, then 38; none later
One row per year, division and occupation; all industries and owners only
Each division lies inside a metro row: never add this table to metro
Parent metro is not a column; joins SAE area_code (23 of 38 in 2017), not QCEW';

comment on table lake.data.bls.oews.national_industry is
'Which occupations an industry employs and what it pays them

For an industry''s staffing mix; all-industry totals are in national_occupation
Nation only, all owners combined: public vs private pay is in national_ownership
One row per year x industry x occupation, May 2011-2025; not a crosswalked panel
Industries nest sector to naics6: sum one level; below naics3 sums fall short
Joins QCEW by NAICS: strip trailing zeros below sector, skip 99 and 999000';

comment on table lake.data.bls.oews.national_occupation is
'What an occupation pays and employs across the whole US

Pick for whole-US figures: all industries and owners, one row per year x code
Levels nest and 00-0000 is the total: fix occupation_group before summing jobs
Major groups sum exactly to the total; detailed rows fall short by withheld jobs
No territories and no location quotients: those are in state and metro tables
May 2011 to May 2025; joins other OEWS tables on year and occupation_code';

comment on table lake.data.bls.oews.national_ownership is
'Compare an occupation''s pay at private and public employers

Pick over national_industry when owner matters: the only yearly table with it
One row per year, industry, owner and occupation, for the nation as a whole
Industries are all (000000) or 12 education and hospital ones, 611xxx / 622xxx
Never add government to federal, state, local; fix one naics_code before sums
May 2011 to May 2025; joins to series on naics, ownership and occupation codes';

comment on table lake.data.bls.oews.nonmetro is
'Occupation jobs and pay in the rural rest of a state

Use for rural labour markets: BLS groups each state''s non-metro counties
One row per year, nonmetro area and occupation; all industries and owners only
Areas are redrawn per area_vintage (172 in 2011, 137 from 2024): compare in one
Metro plus nonmetro rows fall short of the nation: take totals from state
Joins state on (year, state_fips), series on nonmetro_code; nothing outside OEWS';

comment on table lake.data.bls.oews.series is
'Check a value against BLS''s series ID and see why it is null

Use it to cite BLS series IDs or tell suppressed from not applicable cells
Current release only, replaced whole: for trends use the yearly tables
One row per area x industry x occupation x measure for that one year
All geographies, ownerships and measures share it: filter each or sums double
Lacks single-child occupation groups and Guam/USVI nonmetro the workbooks keep';

comment on table lake.data.bls.oews.state is
'Compare an occupation''s jobs and pay across US states

One row per year, state and occupation; all industries and owners only
State codes have no area vintage, unlike metro areas: the steadiest area panel
Includes DC, Guam, PR and Virgin Islands; only state_fips < 60 sums to the US
Levels nest and 00-0000 is the total: fix occupation_group before summing jobs
Joins QCEW state tables on (year, state_fips); series on state_fips || 00000';

comment on table lake.data.bls.ces.annual is
'Quote BLS''s official yearly jobs, hours and pay by industry

Use for annual figures, never a mean of monthly: BLS weights hours and pay
One row per year and CES industry, unadjusted only; 1939 to the last full year
Industry levels nest: only display_level 2 sums to total nonfarm, within 3,000
Joins monthly on industry_code, year and seasonally_adjusted; OEWS on naics_code
One vintage, rebuilt each upload: BLS restates history, so not first-print data';

comment on table lake.data.bls.ces.collection_rates is
'Judge how much sample backed each month''s jobs estimate

Describes the survey, not the economy: read beside monthly to weigh a print
One row per month, total nonfarm (response rate: total private); no industries
Latest months have not reached later closings, so nulls there are pending
Collection rates run from 1981, the response rate only from 2009
BLS''s annual averages of these rates are not here: they stay in raw.bls.ces';

comment on table lake.data.bls.ces.diffusion is
'Is job growth broad-based or carried by a few industries?

Breadth of hiring, not its size: use monthly for job counts and levels
BLS''s component industry list is not in the lake, so monthly cannot rebuild it
Only total private and manufacturing, which nests inside it: never average rows
Monthly from 1991; the two latest months are preliminary and get revised
Joins monthly on (date, industry_code) for 05000000 and 30000000';

comment on table lake.data.bls.ces.monthly is
'Track US payroll jobs, hours and pay by industry each month

National only, states are SAE; annual has BLS''s own weighted yearly averages
Use diffusion for how broad growth is, collection_rates for sample completeness
One row per month, industry and adjustment: filter SA or NSA, never add both
Industry levels nest: only display_level 2 sums to total nonfarm, never sum all
From 1939 for some industries, 1990 for most; one vintage, BLS restates history';

comment on table lake.data.bls.sae.diffusion_index is
'Gauge how widespread job growth is across states or metros

Pick it over the area tables for breadth of growth, not job counts or levels
One row per month, universe and span; filter universe and span before reading
Unweighted: Wyoming counts as much as California; never sum or average rows
Monthly from 1991, seasonally adjusted total nonfarm only; no industry detail
No area key, so it joins to nothing; latest month is preliminary and revised';

comment on table lake.data.bls.sae.metro_annual is
'Compare metros'' yearly average jobs and pay by industry

Use over metro_monthly for BLS''s own unadjusted annual averages, 1949-2025
One row per metro, industry and year; filter industry_level before summing
Metros do not sum to states: 47 span states and non-metro areas have no row
For the parts of 13 large MSAs, use metro_division_annual; never add the two
Joins oews.metro and qcew.msa_annual on metro_code, like for like from 2024';

comment on table lake.data.bls.sae.metro_division_annual is
'Compare yearly jobs across the parts of a big split metro

Pick it over metro_annual to see inside the 13 large MSAs that BLS divides
BLS''s own annual averages, unadjusted; for months or adjusted totals use monthly
Filter industry_level before summing: industry rows nest, so raw sums overcount
Never add to metro_annual: divisions lie inside their MSA, which is no column
37 divisions, 1949 to 2025, on July 2023 delineations; HMDA matches from 2024';

comment on table lake.data.bls.sae.metro_division_monthly is
'Track monthly jobs by industry in parts of 13 big metros

Pick it over metro_monthly to split a giant MSA such as New York or Chicago
37 divisions, each inside a metro_monthly MSA: never add the two tables together
Divisions add to their MSA on unadjusted jobs only; adjusted totals do not
No MSA column: map divisions to MSAs with the SAE identifiers doc
1949 to date on 2023 delineations; joins HMDA derived_msa_md exactly from 2024';

comment on table lake.data.bls.sae.metro_monthly is
'Follow a metro''s jobs, hours and pay by industry each month

Pick it for one MSA''s monthly moves; metro_annual for BLS''s yearly averages
One row per MSA, industry and month: 387 U.S. MSAs plus 6 in Puerto Rico
Industries nest and small MSAs publish little detail: filter a level to sum
Divisions and NYC lie inside MSAs; never add their tables'' rows to these
Industry detail from 1990, seasonally adjusted for total nonfarm only';

comment on table lake.data.bls.sae.new_york_city_annual is
'Follow the five boroughs'' jobs and pay by industry, by year

Pick it over new_york_city_monthly for BLS''s own calendar-year averages
NYC sits inside division 35614 and MSA 35620: never add it to those rows
One row per year and industry; filter industry_level or jobs count 5-7 times
1950 to the last full year; industry detail 1990, hours and pay 2001 or 2007
Unadjusted only; no area key, and no QCEW or OEWS area to join to';

comment on table lake.data.bls.sae.new_york_city_monthly is
'Track New York City''s jobs by industry month by month

The five boroughs, BLS''s one nonstandard area: no metro or division table has it
Lies inside division 35614 and MSA 35620: never add it to metro or state sums
Industries nest: filter one industry_level before summing, or jobs count 5-7x
Total nonfarm from 1950, detail from 1990; adjusted jobs for total nonfarm only
For yearly figures use new_york_city_annual; no QCEW or OEWS area to join to';

comment on table lake.data.bls.sae.state_annual is
'Compare states'' industry jobs, hours and pay year by year

Pick over state_monthly for BLS''s own annual averages: pay is weighted, no mean
One row per year, state and industry; unadjusted only, complete years only
Total nonfarm from 1939, other industries 1990, hours and pay 2001 or 2007
Filter industry_level before summing; 50 states + DC still do not sum to the US
Joins qcew.state_annual on state_fips and year, ces.annual on year and industry';

comment on table lake.data.bls.sae.state_monthly is
'Track a state''s jobs, hours and pay by industry each month

50 states, DC, PR, VI by month; state_annual has BLS''s weighted yearly averages
Metro, division and NYC tables overlap these areas: never add them to states
Industries nest: filter industry_level first, an unfiltered sum is 6.6x total
Only total nonfarm before 1990; adjusted jobs 1990, hours and pay 2001 or 2007
Sample estimates: states do not sum to national CES, which is estimated apart';

comment on table lake.data.bls.qcew.county_annual is
'Compare US counties'' yearly jobs, pay and industry mix

Pick over county_quarterly for yearly figures: summed quarters mix in gaps
A row is a county or a state''s SS999 remainder, by ownership and industry
Fix aggregation_level and read totals from their row: detail sums fall short
Overlaps state_annual and metro tables, never add across; joins on state_fips
1990 on, 80 million rows: filter on year; preliminary until next year''s Q1';

comment on table lake.data.bls.qcew.county_quarterly is
'Compare US counties'' quarterly jobs, pay and industry mix

Finest QCEW geography, 1990 Q1 on; use county_annual for yearly averages
One row per quarter, county, ownership and industry, total down to 6-digit NAICS
Fix aggregation_level and read totals from their row: detail sums fall short
Most rows are suppressed; drop SS999 unknown-county rows to rank counties
315 million rows: filter on period; Connecticut has planning regions from 2024';

comment on table lake.data.bls.qcew.csa_annual is
'Compare multi-metro regions'' yearly jobs and pay

Pick over msa_annual for a region spanning metros; one total row, no industries
Pick over csa_quarterly for yearly figures: BLS''s own means, not quarters summed
CSAs contain MSAs, MicroSAs and counties: never add rows across those tables
Codes change counties in 2013 and 2024: compare years within one delineation
Years 1990 to 2025, no cell suppressed; 184 CSAs from 2024, 169 and 123 before';

comment on table lake.data.bls.qcew.csa_quarterly is
'Compare multi-metro regions'' quarterly jobs and pay

Widest metro view: one CSA joins adjacent MSAs and MicroSAs into one region
One row per CSA and quarter from 1990 Q1: all-ownership, all-industry totals
Pick over csa_annual for monthly jobs and the latest quarter''s figures
CSAs contain MSAs, MicroSAs and counties: never add rows across those tables
Codes change counties in 2013 and 2024: compare years within one delineation';

comment on table lake.data.bls.qcew.microsa_annual is
'Compare small labor markets'' yearly jobs, pay and UI cost

Pick over microsa_quarterly for yearly figures: BLS''s averages, not 4 quarters
One row per year and MicroSA: area totals only, BLS has no industry or ownership
Codes change counties in 2013 and 2024: compare years within one delineation
Overlaps counties and CSAs, never add across; no metro_code, so no OEWS/SAE join
1990-2025, 542 areas now; only Safford, AZ in 2001-2003 is ever suppressed';

comment on table lake.data.bls.qcew.microsa_quarterly is
'Compare small labor markets'' quarterly jobs, pay and UI cost

Area totals only, no ownership or industry: use county_quarterly for that
Pick over microsa_annual for monthly jobs and quarters; annual is not 4 quarters
Overlaps counties and CSAs, never add across; no metro_code, so no OEWS/SAE join
Codes change counties in 2013 and 2024: compare years within one delineation
1990 Q1 on, 542 areas now; only Safford, AZ in 2001-2003 is ever suppressed';

comment on table lake.data.bls.qcew.msa_annual is
'Compare metro areas'' yearly jobs, pay and industry mix

BLS''s own annual averages with stricter suppression, not msa_quarterly summed
Industry detail ends 2024, totals only after: then use SAE metro or counties
Industry rows below ownership totals are private only; fix one aggregation_level
Codes change counties in 2013 and 2024: compare years within one delineation
Overlaps county and csa tables, never add across; joins OEWS, SAE on metro_code';

comment on table lake.data.bls.qcew.msa_quarterly is
'Compare metro areas'' quarterly jobs, pay and industry mix

Metro labor markets from 1990 Q1; for yearly figures use msa_annual, not sums
Industry detail ends 2025 Q2, totals only after: then use SAE metro or counties
Industry rows below ownership totals are private only; fix one aggregation_level
Codes change counties in 2013 and 2024: compare years within one delineation
Overlaps county and csa tables, never add across; joins OEWS, SAE on metro_code';

comment on table lake.data.bls.qcew.national_annual is
'Track US yearly jobs and pay by industry and ownership

Pick over national_quarterly for yearly figures: BLS''s own averages, 1990 on
One row per year, ownership and industry, from all jobs down to 6-digit NAICS
Nine nested levels: an unfiltered sum counts jobs 9 times, fix aggregation_level
Excludes PR and VI: state or county totals match it only with in_us_total
Preliminary until next year''s Q1 lands; national base for location quotients';

comment on table lake.data.bls.qcew.national_quarterly is
'Track US quarterly jobs and pay by industry and ownership

The national census of covered jobs, 1990 Q1 on; use national_annual for years
Excludes PR and VI: state or county totals match it only with in_us_total
Nine nested levels: an unfiltered sum counts jobs 9 times, fix aggregation_level
Benchmark for CES: join each employment month to CES monthly, which counts more
Preliminary until next year''s Q1 lands; sectors join OEWS national_industry';

comment on table lake.data.bls.qcew.state_annual is
'Compare states'' yearly jobs and pay by industry

Use over summed state_quarterly rows: annual cells have their own suppression
One row per year, state (or DC, PR, VI), ownership and industry, from 1990 on
Fix aggregation_level and read totals from their row: detail sums fall short
Never add to county_annual (same jobs); filter in_us_total to sum to the nation
Joins OEWS state and SAE state tables on state_fips at the total level';

comment on table lake.data.bls.qcew.state_quarterly is
'Compare states'' quarterly jobs and pay by industry

UI records, not a survey sample; use state_annual for BLS''s yearly averages
One row per quarter, state, ownership and industry, total down to 6-digit NAICS
Fix aggregation_level and read totals from their row: detail sums fall short
Never add to county_quarterly (same jobs); filter in_us_total to sum to nation
1990 Q1 on, not seasonally adjusted; the latest year is preliminary, revised';

comment on table lake.raw.fred.catalog.category_children is
'Find a FRED topic''s category id by walking the tree

The only table of the category tree; the siblings list series, releases, sources
One row per category; the root 0 has no row, so recurse down from parent_id = 0
Names repeat across branches: locate a category by its path from the root
Join id to category_series.category_id, recursing as that holds direct filings
5,201 categories at most 9 deep, as of one crawl and replaced whole by the next';

comment on table lake.raw.fred.catalog.category_series is
'Find the series FRED files under each topic in its tree

The only series-to-topic link; release_series lists each series once by release
A series is filed in up to 8 categories: count series with count(distinct id)
Direct filings only: walk category_children recursively to cover a topic
Take series attributes from release_series: these pages were fetched later
Metadata as of one crawl, replaced whole by the next; no values or history';

comment on table lake.raw.fred.catalog.release_series is
'Search every FRED series'' metadata to pick the ids to pull

Read series attributes here, not category_series: one row per id, no fan-out
All 853k series, each on exactly one release, so release_id groups never overlap
Metadata only, no values: id is the key to the fred series observation tables
Via source_releases rows multiply: a release can have up to 4 sources
One crawl''s snapshot, replaced whole by the next; no reliable discontinued flag';

comment on table lake.raw.fred.catalog.releases is
'Name the publication each FRED series comes from

One row per release; pick it over source_releases, which repeats one per source
Every series is on exactly one release, so release_series.release_id groups it
A release can have up to 4 sources: joining via source_releases fans rows out
Holds no release dates; a series'' last_updated is only its latest change';

comment on table lake.raw.fred.catalog.source_releases is
'Find which agencies or people publish each FRED release

The only link from a release or series to its sources; neither carries one
One row per source and release pair; a release can have up to 4 co-sources
Joining series through it fans them out: count distinct series ids
Cannot say which co-source made a series; it lists all of a release''s sources
Release fields repeat releases; use releases for one row per release';

comment on table lake.raw.fred.catalog.sources is
'Label FRED publishers with their name, website and notes

One row per agency, firm or person whose releases FRED carries (127)
Series have no source field: reach them via source_releases, then release_id
A release can have up to 4 sources: count series with count(distinct id)
With co-sources the catalog cannot say which one made a given series
One crawl''s metadata, replaced whole by the next: no history of publishers';

comment on table lake.raw.fred.series.observations is
'Replay what a FRED series said on any past day

The values themselves, every revision kept; siblings hold labels and tags
Most readers want data.fred.series.observations: typed, labelled, latest flag
Revisions stack per date: as of day D, take the greatest realtime_start <= D
Units vary by vintage: join series on the interval that holds realtime_start
Insert-only, so keeps values FRED stopped serving; holds only the series pulled';

comment on table lake.raw.fred.series.release is
'Which release published a series on a given past date

Pick it over the catalog when a series moved release: the catalog has today''s
One row per interval; a release rename or notes change also starts a new row
A series ALFRED lacks (SP500, DJIA) has one row with null realtime dates
Joins observations and series on series_id, catalog releases on id
For one row per series, data.fred.series.meta carries this as release_history';

comment on table lake.raw.fred.series.series is
'Know what a FRED series meant as of each vintage

Metadata history only: values are in observations, the publisher in release
For today''s labels prefer data.fred.series.meta; the catalog keeps no history
One row per metadata version; the current one ends 9999-12-31
Units can change: join observations to the version holding its realtime_start
A series ALFRED lacks (SP500, DJIA) has one row with null realtime dates';

comment on table lake.raw.fred.series.tags is
'Classify a series by place, frequency, source or licence

FRED''s keyword labels; place (geo) and source (src) are in no sibling table
One row per tag of a series, 7 to 16 each; joins the siblings on series_id
Today''s tags only: a pull replaces them and FRED keeps no history, so no as-of
The cc tag is the licence class the catalog lacks; a few series have none
For one row per series with the licence resolved, read data.fred.series.meta';

comment on table lake.data.fred.series.observations is
'A FRED series'' values today, or as known on any past day

One row per published version of each value, so revisions are kept, not lost
For today''s numbers filter on latest; for current labels and cadence use meta
As of day D: per date take the last version published on or before D
Rows not dated by a true vintage are upper bounds, so as-of queries miss some
Holds only the series downloaded, not FRED''s catalog; meta lists which ones';

comment on table lake.data.fred.series.meta is
'Find, label and cite the FRED series the lake holds

One row per series in observations; values live there, labels and cadence here
Join on series_id for today''s labels: observations rows keep their vintage''s
Labels are current only; unnest versions, notes or release_history for the past
Covers only series scraped, not FRED''s catalog; browse raw.fred.catalog for more
Popularity and last_updated are as of the latest pull, unsafe in backtests';
