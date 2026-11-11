-- Where `dd-clean bls build` writes the friendly OEWS tables: `lake.data.bls.oews`. Declared here,
-- not created by the build, so DuckLake enforces NOT NULL and keeps earlier years: each build
-- replaces only the years it read. Column meanings:
-- docs/knowledge-base/bls/oews/oews_clean_data_dictionary.md.
-- The schemas in dd_clean.bls.OEWS_TABLES must match these columns exactly (names, order,
-- types). Measures are the only nullable columns; a null means BLS published no number. No
-- primary key, unique or check: DuckLake does not support them.
-- Both end with the three lineage columns, the max over the workbook rows a row merges (one
-- workbook stamps all its rows alike): dd_effective_date is April 1 of the year after `year`
-- (May estimates are scheduled for release the next April), dd_as_at_date the workbook zip's
-- Last-Modified, dd_sourced_at the start of the run that downloaded it.
-- The parent `lake.data.bls` is V1's; the raw twin of this schema is `lake.raw.bls.oews` (V2).
create schema lake.data.bls.oews;

-- One row per year x industry x occupation, national (areatype N), all 444 industries.
-- Key: (year, industry_code, occupation_code). The trailing comments are OEWS datatype codes.
create table lake.data.bls.oews.national (
    year smallint not null,
    industry_code varchar not null,
    industry_name varchar not null,
    industry_level tinyint not null,
    sector_code varchar not null,
    sector_name varchar not null,
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_level tinyint not null,
    employment bigint,             -- 01, excludes self-employed
    employment_rse_pct double,     -- 02
    hourly_mean_wage double,       -- 03
    hourly_p10_wage double,        -- 06
    hourly_p25_wage double,        -- 07
    hourly_median_wage double,     -- 08
    hourly_p75_wage double,        -- 09
    hourly_p90_wage double,        -- 10
    annual_mean_wage double,       -- 04, unrounded hourly x 2080 rounded to $10, else as reported
    annual_p10_wage double,        -- 11
    annual_p25_wage double,        -- 12
    annual_median_wage double,     -- 13
    annual_p75_wage double,        -- 14
    annual_p90_wage double,        -- 15
    mean_wage_rse_pct double,      -- 05
    hourly_wages_top_coded boolean not null,
    annual_wages_top_coded boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per year x area x occupation, cross-industry (000000) only: national, state, metro
-- and nonmetro areas. Key: (year, geo_area, occupation_code).
create table lake.data.bls.oews.geo (
    year smallint not null,
    geo_type varchar not null,     -- national | state | metro | nonmetro
    geo_area varchar not null,     -- BLS 7-char area_code
    geo_name varchar not null,
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_level tinyint not null,
    employment bigint,
    employment_rse_pct double,
    employment_per_1000_jobs double,  -- 16, null on national rows
    location_quotient double,         -- 17, null on national rows
    hourly_mean_wage double,
    hourly_p10_wage double,
    hourly_p25_wage double,
    hourly_median_wage double,
    hourly_p75_wage double,
    hourly_p90_wage double,
    annual_mean_wage double,
    annual_p10_wage double,
    annual_p25_wage double,
    annual_median_wage double,
    annual_p75_wage double,
    annual_p90_wage double,
    mean_wage_rse_pct double,
    hourly_wages_top_coded boolean not null,
    annual_wages_top_coded boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
