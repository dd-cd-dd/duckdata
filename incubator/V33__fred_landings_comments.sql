-- Which rows of the raw FRED tables are current, the rule `duckdata.current` applies, and
-- what the lineage and as-of columns of the tables built from them say.

comment on table lake.data.fred.series._catalog is
'Browse every FRED series and see which ones the lake holds

One row per series in FRED''s catalog; scraped marks those with values here
Filter scraped for the series of observations; the rest carry labels only
Labels are the crawl''s: for a scraped series, series has fresher ones
Categories and sources of every series are in _categories and _sources
Only the catalog as of the current crawl: no history';

comment on table lake.data.fred.series._releases is
'Which FRED release carried a series, today and before

One row per series and realtime interval; a rename or new notes adds a row
Filter current for today''s release: exactly one row per series, dated or not
As of day D take realtime_start <= D <= realtime_end; else the earliest row
Series ALFRED lacks have one row with null realtime dates, still current
Lineage is the metadata scrape''s, not a vintage: bound backtests by realtime';

comment on table lake.data.fred.series.series is
'Pick and label a FRED series held in the lake

One row per series in observations; values live there, labels and cadence here
Labels are current only: observations rows carry the units of their own vintage
Release history is in _releases; _categories, _sources, _fred_tags hold today''s
Covers scraped series only; _catalog lists all of FRED''s, scraped flags these
Popularity and last_updated are as of the last scrape, unsafe in backtests';

comment on table lake.raw.fred.catalog.category_children is
'Find a FRED topic''s category id by walking the tree

The only table of the category tree; the siblings list series, releases, sources
One row per category; the root 0 has no row, so recurse down from parent_id = 0
Names repeat across branches: locate a category by its path from the root
Join id to category_series.category_id, recursing as that holds direct filings
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.fred.catalog.category_series is
'Find the series FRED files under each topic in its tree

The only series-to-topic link; release_series lists each series once by release
A series is filed in up to 8 categories: count series with count(distinct id)
Direct filings only: walk category_children recursively to cover a topic
Take series attributes from release_series: these pages were fetched later
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.fred.catalog.release_series is
'Search every FRED series'' metadata to pick ids to scrape

Read series attributes here, not category_series: one row per id, no fan-out
All 853k series, each on exactly one release, so release_id groups never overlap
Metadata only, no values: id is the key to the fred series observation tables
Via source_releases rows multiply: a release can have up to 4 sources
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.fred.catalog.releases is
'Name the publication each FRED series comes from

One row per release; pick it over source_releases, which repeats one per source
Every series is on exactly one release, so release_series.release_id groups it
A release can have up to 4 sources: joining via source_releases fans rows out
Holds no release dates; a series'' last_updated is only its latest change
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.fred.catalog.source_releases is
'Find which agencies or people publish each FRED release

The only link from a release or series to its sources; neither carries one
One row per source and release pair; a release can have up to 4 co-sources
Joining series through it fans them out: count distinct series ids
Cannot say which co-source made a series; it lists all of a release''s sources
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.fred.catalog.sources is
'Label FRED publishers with their name, website and notes

One row per agency, firm or person whose releases FRED carries (127)
Series have no source field: reach them via source_releases, then release_id
A release can have up to 4 sources: count series with count(distinct id)
With co-sources the catalog cannot say which one made a given series
Every crawl kept: read only the rows of the last dd_sourced_at';

comment on table lake.raw.fred.series.observations is
'Replay what a FRED series said on any past day

The values themselves, every revision kept; siblings hold labels and tags
Most readers want data.fred.series.observations: typed, labelled, latest flag
Revisions stack per date: as of day D, take the greatest realtime_start <= D
Units vary by vintage: join series on the interval that holds realtime_start
Every scrape kept: per series_id, date, realtime_start the last dd_sourced_at';

comment on table lake.raw.fred.series.release is
'Which release published a series on a given past date

Pick it over the catalog when a series moved release: the catalog has today''s
One row per interval; a release rename or notes change also starts a new row
A series ALFRED lacks (SP500, DJIA) has one row with null realtime dates
Every scrape kept: read only the rows of a series'' last dd_sourced_at
Typed, with today''s release flagged: data.fred.series._releases';

comment on table lake.raw.fred.series.series is
'Know what a FRED series meant as of each vintage

Metadata history only: values are in observations, the publisher in release
For today''s labels prefer data.fred.series.series; the catalog has no history
One row per metadata version; the current one ends 9999-12-31
Units can change: join observations to the version holding its realtime_start
Every scrape kept: read only the rows of an id''s last dd_sourced_at';

comment on table lake.raw.fred.series.tags is
'Classify a series by place, frequency, source or licence

FRED''s keyword labels; place (geo) and source (src) are in no sibling table
One row per tag of a series per scrape; joins the siblings on series_id
Every scrape kept: read only the rows of a series'' last dd_sourced_at
FRED keeps no tag history: a scrape is the tags of its day, so no as-of
The cc tag is the licence class the catalog lacks; a few series have none';

comment on column lake.data.fred.series._catalog.dd_sourced_at is
'The catalog crawl that listed the series, not a series scrape or the build';

comment on column lake.data.fred.series._categories.dd_sourced_at is
'Names the catalog crawl that listed the filing, not a series scrape or build';

comment on column lake.data.fred.series._fred_tags.dd_sourced_at is
'The series scrape the tags are from, the last one built; shows staleness';

comment on column lake.data.fred.series._releases.dd_sourced_at is
'The series scrape the rows are from, the last one built; shows staleness';

comment on column lake.data.fred.series._sources.dd_sourced_at is
'The catalog crawl that listed both; never a series scrape or the build';

comment on column lake.data.fred.series.series.dd_sourced_at is
'Last scrape that landed a value of it; a later one may have found none new';

comment on column lake.raw.fred.catalog.category_children.dd_sourced_at is
'Names the crawl: its start, on all its rows, kept on resume, not fetch time';

comment on column lake.raw.fred.catalog.category_series.dd_sourced_at is
'Names the crawl: its start, on all its rows, kept on resume, not fetch time';

comment on column lake.raw.fred.catalog.release_series.dd_sourced_at is
'Names the crawl: its start, on all its rows, kept on resume, not fetch time';

comment on column lake.raw.fred.catalog.releases.dd_sourced_at is
'Names the crawl: its start, on all its rows, kept on resume, not fetch time';

comment on column lake.raw.fred.catalog.source_releases.dd_sourced_at is
'Names the crawl: its start, on all its rows, kept on resume, not fetch time';

comment on column lake.raw.fred.catalog.sources.dd_sourced_at is
'Names the crawl: its start, on all its rows, kept on resume, not fetch time';

comment on column lake.raw.fred.series.observations.dd_sourced_at is
'The scrape that landed the value; the last one wins where a vintage repeats';

comment on column lake.raw.fred.series.release.dd_sourced_at is
'The scrape that landed these rows; read only a series'' last, others are older';

comment on column lake.raw.fred.series.series.dd_sourced_at is
'The scrape that landed these rows; read only a series'' last, others are older';

comment on column lake.raw.fred.series.tags.dd_sourced_at is
'The scrape that landed these rows; read only a series'' last, others are older';

comment on column lake.data.fred.series.series.popularity is
'Ranks series by FRED usage, 0 to 100, to pick headline ones; as of the scrape';

comment on column lake.data.fred.series.series.last_updated is
'Spots stale series; FRED''s stamp as of the scrape, unsafe in backtests';

comment on column lake.data.fred.series.series.observation_end is
'FRED''s end as of the scrape; a gap from last_date flags drift';
