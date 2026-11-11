-- The friendly CES (national) tables, `lake.data.bls.ces`, built from `lake.raw.bls.ces`. Declared
-- here, not created by the build, so DuckLake enforces NOT NULL. Unlike OEWS they keep no
-- history: BLS replaces every value of every series at each upload, so a build replaces the whole
-- table from one raw vintage. Column meanings:
-- docs/knowledge-base/bls/ces/ces_clean_data_dictionary.md.
-- The schemas in dd_clean.bls.CES_TABLES must match these columns exactly (names, order, types).
-- naics_code and the measures other than employment are the only nullable columns: a null measure
-- means BLS published no number, a null naics_code that the industry has none. No primary key,
-- unique or check: DuckLake does not support them. Measures BLS publishes in thousands (jobs,
-- aggregate hours and payrolls) are stored whole, as bigint. The trailing comments are CES data
-- type codes. Both tables end with the three lineage columns, the max over the raw observations
-- a row merges. The parent `lake.data.bls` is V1's.
create schema lake.data.bls.ces;

-- One row per month x industry x seasonal adjustment. Key: (date, industry_code,
-- seasonally_adjusted). Never sum over seasonally_adjusted, and only industry_level = 2 adds up to
-- total nonfarm.
create table lake.data.bls.ces.monthly (
    year smallint not null,
    date date not null,                 -- first day of the reference month
    industry_code varchar not null,     -- 8-digit CES code, supersector_code + 6
    industry_name varchar not null,
    industry_level tinyint not null,    -- BLS display level 0-7
    supersector_code varchar not null,  -- first 2 digits of industry_code
    supersector_name varchar not null,
    naics_code varchar,                 -- BLS free text; null for aggregates without one
    seasonally_adjusted boolean not null,
    employment bigint not null,                              -- 01, all employees, jobs
    women_employment bigint,                                 -- 10
    production_employment bigint,                            -- 06, production and nonsupervisory
    avg_weekly_hours double,                                 -- 02
    avg_weekly_overtime_hours double,                        -- 04, manufacturing only
    avg_hourly_earnings double,                              -- 03, USD
    avg_hourly_earnings_excl_overtime double,                -- 15, manufacturing only
    avg_weekly_earnings double,                              -- 11, USD
    real_avg_hourly_earnings double,                         -- 13, 1982-84 USD, CPI-U
    real_avg_weekly_earnings double,                         -- 12
    aggregate_weekly_hours bigint,                           -- 56, hours
    aggregate_weekly_overtime_hours bigint,                  -- 58
    aggregate_weekly_payrolls bigint,                        -- 57, USD
    aggregate_weekly_hours_index_2007 double,                -- 16, 2007 = 100
    aggregate_weekly_payrolls_index_2007 double,             -- 17, 2007 = 100
    production_avg_weekly_hours double,                      -- 07
    production_avg_weekly_overtime_hours double,             -- 09, manufacturing only
    production_avg_hourly_earnings double,                   -- 08, USD
    production_avg_hourly_earnings_excl_overtime double,     -- 33, manufacturing only
    production_avg_weekly_earnings double,                   -- 30, USD
    production_real_avg_hourly_earnings double,              -- 32, 1982-84 USD, CPI-W
    production_real_avg_weekly_earnings double,              -- 31
    production_aggregate_weekly_hours bigint,                -- 81, hours
    production_aggregate_weekly_overtime_hours bigint,       -- 83
    production_aggregate_weekly_payrolls bigint,             -- 82, USD
    production_aggregate_weekly_hours_index_2002 double,     -- 34, 2002 = 100
    production_aggregate_weekly_payrolls_index_2002 double,  -- 35, 2002 = 100
    preliminary boolean not null,       -- BLS footnote P: the latest two months
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per year x industry: BLS's annual averages (period M13), which exist only not
-- seasonally adjusted and only for complete years. Key: (year, industry_code). The measures are
-- those of `monthly`, in the same order and units.
create table lake.data.bls.ces.annual (
    year smallint not null,
    industry_code varchar not null,
    industry_name varchar not null,
    industry_level tinyint not null,
    supersector_code varchar not null,
    supersector_name varchar not null,
    naics_code varchar,
    employment bigint not null,
    women_employment bigint,
    production_employment bigint,
    avg_weekly_hours double,
    avg_weekly_overtime_hours double,
    avg_hourly_earnings double,
    avg_hourly_earnings_excl_overtime double,
    avg_weekly_earnings double,
    real_avg_hourly_earnings double,    -- 2025: the average of 11 months, no October
    real_avg_weekly_earnings double,    -- 2025: as above
    aggregate_weekly_hours bigint,
    aggregate_weekly_overtime_hours bigint,
    aggregate_weekly_payrolls bigint,
    aggregate_weekly_hours_index_2007 double,
    aggregate_weekly_payrolls_index_2007 double,
    production_avg_weekly_hours double,
    production_avg_weekly_overtime_hours double,
    production_avg_hourly_earnings double,
    production_avg_hourly_earnings_excl_overtime double,
    production_avg_weekly_earnings double,
    production_real_avg_hourly_earnings double,  -- 2025: the average of 11 months, no October
    production_real_avg_weekly_earnings double,  -- 2025: as above
    production_aggregate_weekly_hours bigint,
    production_aggregate_weekly_overtime_hours bigint,
    production_aggregate_weekly_payrolls bigint,
    production_aggregate_weekly_hours_index_2002 double,
    production_aggregate_weekly_payrolls_index_2002 double,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
