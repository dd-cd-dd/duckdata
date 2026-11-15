-- `lake.data.bls.sae`: CES State and Area (BLS `sm`) as one table per geography and grain, built
-- from `lake.raw.bls.sae.data_1_alldata` by `dd-clean bls build`. The design:
-- docs/knowledge-base/bls/sae/wip/target_schema.md. The schemas in dd_clean.bls.SAE_TABLES must
-- match these columns exactly (names, order, types). Nothing is replaced: the schema is new.
--
-- Conventions of every table:
-- * No two rows of one table describe overlapping geographies: states, metros (393 MSAs: 387 U.S.
--   + 6 PR), metropolitan divisions (37) and New York City (inside division 35614) each have their
--   own pair. Metros never add to states, divisions add exactly to their MSA.
-- * Within one area and period industries nest: filter industry_level (total | aggregate |
--   supersector | supersector_part | government_ownership | government_detail | sector |
--   naics3 | naics4 | naics5_6) before adding. The rows of
--   `supersector` sum to `total` (exactly where all ten are published), those of
--   `government_ownership` to 90000000 exactly where federal and either both state and local or
--   90940000 are published (with a part missing, BLS's state + local exceeds 90000000 in 7 metro
--   months, by up to 1,000 jobs); `supersector_part`, `sector`, `naics3`, `naics4` and
--   `naics5_6` each add within themselves to less than their parent; `aggregate` (05-08) and
--   `government_detail` nest and are never summed. Never sum two levels with each other.
-- * Only the measures are nullable, never employment_not_seasonally_adjusted: a null is "BLS
--   publishes no such series for this area and industry in this period", and on an annual row
--   also "the series has fewer than 12 monthly values that year" (BLS's partial-year M13 values
--   are nulled). Nothing is filled. The trailing comments name the BLS seasonal code and data
--   type. Jobs are whole jobs (BLS thousands x 1000); hours and USD as published.
-- * Seasonal adjustment is a column, not a key: only employment is adjusted
--   (employment_seasonally_adjusted, statewide for 34 industries, metro/division/NYC for total
--   nonfarm only); everything else is unadjusted. Annual tables have no adjusted column.
-- * Every table is replaced whole from one raw vintage (each release restates every series).
-- * No primary key, unique or check: DuckLake does not support them. Each table's key is stated
--   above it and asserted by the build (`unique_key`). No `comment on` (DuckDB cannot address a
--   nested schema there), so the comments are in this file.
-- * The last three columns are the lineage of the raw observations a row merges (their max):
--   dd_effective_date is the first of the month after `date` (January 1 of year + 1 on an annual
--   row), dd_as_at_date the file's Last-Modified, dd_sourced_at the start of the run that
--   downloaded it.
create schema lake.data.bls.sae;

-- Jobs, hours and earnings of an industry in a state (50 states, DC, PR, VI),
-- month by month (M01-M12). Key: (date, state_fips, industry_code).
create table lake.data.bls.sae.state_monthly (
    year smallint not null,
    date date not null,                                  -- first day of the reference month
    state_fips varchar not null,                         -- FIPS; DC 11, PR 72, VI 78
    state_name varchar not null,
    industry_code varchar not null,                      -- 8 digits, verbatim
    industry_name varchar not null,
    industry_level varchar not null,                     -- see the header
    supersector_code varchar not null,                   -- of the ten summing ones; 00, 05-08 their own
    supersector_name varchar not null,
    employment_not_seasonally_adjusted bigint not null,  -- 01 U, all employees, jobs
    employment_seasonally_adjusted bigint,               -- 01 S, jobs, seasonally adjusted
    production_employment bigint,                        -- 06, production and nonsupervisory, jobs
    avg_weekly_hours double,                             -- 02
    avg_hourly_earnings double,                          -- 03, USD
    avg_weekly_earnings double,                          -- 11, USD
    production_avg_weekly_hours double,                  -- 07
    production_avg_hourly_earnings double,               -- 08, USD
    production_avg_weekly_earnings double,               -- 30, USD
    preliminary boolean not null,                        -- BLS footnote P: the latest month
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The same, BLS's annual averages (M13). Key: (year, state_fips, industry_code).
create table lake.data.bls.sae.state_annual (
    year smallint not null,
    state_fips varchar not null,                         -- FIPS; DC 11, PR 72, VI 78
    state_name varchar not null,
    industry_code varchar not null,                      -- 8 digits, verbatim
    industry_name varchar not null,
    industry_level varchar not null,                     -- see the header
    supersector_code varchar not null,                   -- of the ten summing ones; 00, 05-08 their own
    supersector_name varchar not null,
    employment_not_seasonally_adjusted bigint not null,  -- 01 U, all employees, jobs
    production_employment bigint,                        -- 06, production and nonsupervisory, jobs
    avg_weekly_hours double,                             -- 02
    avg_hourly_earnings double,                          -- 03, USD
    avg_weekly_earnings double,                          -- 11, USD
    production_avg_weekly_hours double,                  -- 07
    production_avg_hourly_earnings double,               -- 08, USD
    production_avg_weekly_earnings double,               -- 30, USD
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- An industry in a metropolitan statistical area,
-- month by month (M01-M12). Key: (date, metro_code, industry_code).
create table lake.data.bls.sae.metro_monthly (
    year smallint not null,
    date date not null,                                  -- first day of the reference month
    metro_code varchar not null,                         -- 5-digit CBSA code, as oews.metro.metro_code
    metro_name varchar not null,
    industry_code varchar not null,                      -- 8 digits, verbatim
    industry_name varchar not null,
    industry_level varchar not null,                     -- see the header
    supersector_code varchar not null,                   -- of the ten summing ones; 00, 05-08 their own
    supersector_name varchar not null,
    employment_not_seasonally_adjusted bigint not null,  -- 01 U, all employees, jobs
    employment_seasonally_adjusted bigint,               -- 01 S, jobs, seasonally adjusted
    production_employment bigint,                        -- 06, production and nonsupervisory, jobs
    avg_weekly_hours double,                             -- 02
    avg_hourly_earnings double,                          -- 03, USD
    avg_weekly_earnings double,                          -- 11, USD
    production_avg_weekly_hours double,                  -- 07
    production_avg_hourly_earnings double,               -- 08, USD
    production_avg_weekly_earnings double,               -- 30, USD
    preliminary boolean not null,                        -- BLS footnote P: the latest month
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The same, BLS's annual averages (M13). Key: (year, metro_code, industry_code).
create table lake.data.bls.sae.metro_annual (
    year smallint not null,
    metro_code varchar not null,                         -- 5-digit CBSA code, as oews.metro.metro_code
    metro_name varchar not null,
    industry_code varchar not null,                      -- 8 digits, verbatim
    industry_name varchar not null,
    industry_level varchar not null,                     -- see the header
    supersector_code varchar not null,                   -- of the ten summing ones; 00, 05-08 their own
    supersector_name varchar not null,
    employment_not_seasonally_adjusted bigint not null,  -- 01 U, all employees, jobs
    production_employment bigint,                        -- 06, production and nonsupervisory, jobs
    avg_weekly_hours double,                             -- 02
    avg_hourly_earnings double,                          -- 03, USD
    avg_weekly_earnings double,                          -- 11, USD
    production_avg_weekly_hours double,                  -- 07
    production_avg_hourly_earnings double,               -- 08, USD
    production_avg_weekly_earnings double,               -- 30, USD
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- An industry in a metropolitan division of one of the 13 largest MSAs,
-- month by month (M01-M12). Key: (date, division_code, industry_code).
create table lake.data.bls.sae.metro_division_monthly (
    year smallint not null,
    date date not null,                                  -- first day of the reference month
    division_code varchar not null,                      -- 5 digits, ending 4
    division_name varchar not null,
    industry_code varchar not null,                      -- 8 digits, verbatim
    industry_name varchar not null,
    industry_level varchar not null,                     -- see the header
    supersector_code varchar not null,                   -- of the ten summing ones; 00, 05-08 their own
    supersector_name varchar not null,
    employment_not_seasonally_adjusted bigint not null,  -- 01 U, all employees, jobs
    employment_seasonally_adjusted bigint,               -- 01 S, jobs, seasonally adjusted
    production_employment bigint,                        -- 06, production and nonsupervisory, jobs
    avg_weekly_hours double,                             -- 02
    avg_hourly_earnings double,                          -- 03, USD
    avg_weekly_earnings double,                          -- 11, USD
    production_avg_weekly_hours double,                  -- 07
    production_avg_hourly_earnings double,               -- 08, USD
    production_avg_weekly_earnings double,               -- 30, USD
    preliminary boolean not null,                        -- BLS footnote P: the latest month
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The same, BLS's annual averages (M13). Key: (year, division_code, industry_code).
create table lake.data.bls.sae.metro_division_annual (
    year smallint not null,
    division_code varchar not null,                      -- 5 digits, ending 4
    division_name varchar not null,
    industry_code varchar not null,                      -- 8 digits, verbatim
    industry_name varchar not null,
    industry_level varchar not null,                     -- see the header
    supersector_code varchar not null,                   -- of the ten summing ones; 00, 05-08 their own
    supersector_name varchar not null,
    employment_not_seasonally_adjusted bigint not null,  -- 01 U, all employees, jobs
    production_employment bigint,                        -- 06, production and nonsupervisory, jobs
    avg_weekly_hours double,                             -- 02
    avg_hourly_earnings double,                          -- 03, USD
    avg_weekly_earnings double,                          -- 11, USD
    production_avg_weekly_hours double,                  -- 07
    production_avg_hourly_earnings double,               -- 08, USD
    production_avg_weekly_earnings double,               -- 30, USD
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- An industry in New York City, BLS's one nonstandard area (the five boroughs),
-- month by month (M01-M12). Key: (date, industry_code).
create table lake.data.bls.sae.new_york_city_monthly (
    year smallint not null,
    date date not null,                                  -- first day of the reference month
    industry_code varchar not null,                      -- 8 digits, verbatim
    industry_name varchar not null,
    industry_level varchar not null,                     -- see the header
    supersector_code varchar not null,                   -- of the ten summing ones; 00, 05-08 their own
    supersector_name varchar not null,
    employment_not_seasonally_adjusted bigint not null,  -- 01 U, all employees, jobs
    employment_seasonally_adjusted bigint,               -- 01 S, jobs, seasonally adjusted
    production_employment bigint,                        -- 06, production and nonsupervisory, jobs
    avg_weekly_hours double,                             -- 02
    avg_hourly_earnings double,                          -- 03, USD
    avg_weekly_earnings double,                          -- 11, USD
    production_avg_weekly_hours double,                  -- 07
    production_avg_hourly_earnings double,               -- 08, USD
    production_avg_weekly_earnings double,               -- 30, USD
    preliminary boolean not null,                        -- BLS footnote P: the latest month
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The same, BLS's annual averages (M13). Key: (year, industry_code).
create table lake.data.bls.sae.new_york_city_annual (
    year smallint not null,
    industry_code varchar not null,                      -- 8 digits, verbatim
    industry_name varchar not null,
    industry_level varchar not null,                     -- see the header
    supersector_code varchar not null,                   -- of the ten summing ones; 00, 05-08 their own
    supersector_name varchar not null,
    employment_not_seasonally_adjusted bigint not null,  -- 01 U, all employees, jobs
    production_employment bigint,                        -- 06, production and nonsupervisory, jobs
    avg_weekly_hours double,                             -- 02
    avg_hourly_earnings double,                          -- 03, USD
    avg_weekly_earnings double,                          -- 11, USD
    production_avg_weekly_hours double,                  -- 07
    production_avg_hourly_earnings double,               -- 08, USD
    production_avg_weekly_earnings double,               -- 30, USD
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- How widespread employment growth is: the share of units with rising seasonally adjusted total
-- nonfarm (half of those unchanged), over the 50 states + DC (`states`, series SMS00...) or the 387
-- U.S. MSAs (`msas`, SMS99...). Key: (date, universe, span_months). No additive measure: filter
-- universe and span_months before reading it.
create table lake.data.bls.sae.diffusion_index (
    year smallint not null,
    date date not null,
    universe varchar not null,         -- states | msas
    span_months bigint not null,       -- 1, 3, 6, 12 (data types 21-24)
    diffusion_index double not null,   -- 0-100
    preliminary boolean not null,      -- BLS footnote P: the latest month
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
