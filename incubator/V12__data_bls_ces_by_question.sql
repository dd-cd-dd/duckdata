-- `lake.data.bls.ces` at the by-question standard, replacing V8's `monthly` and `annual` (dropped
-- here with their rows: `dd-clean bls build` rebuilds every table whole from `lake.raw.bls.ces`)
-- and adding `diffusion` and `collection_rates`. The design:
-- docs/knowledge-base/bls/ces/clean_tables.md. The schemas in dd_clean.bls.CES_TABLES must match
-- these columns exactly (names, order, types).
--
-- Conventions of every table:
-- * One vintage: BLS restates every series at each upload, so a build replaces each table whole.
-- * NOT NULL on everything but the measures and the columns marked nullable. A null measure means
--   BLS published no number for the cell, never 0.
-- * No primary key, unique or check: DuckLake does not support them. Each table's key is stated
--   above it and asserted by the build (`unique_key`).
-- * No `comment on`: DuckDB 2.0 cannot address a table in a nested schema there.
-- * industry_code is CES's 8-digit code (`30000000`), not QCEW's (`31-33`). display_level is BLS's
--   indentation 0-7 (0 total nonfarm, 1 four overlapping aggregates, 2 the 11 supersectors, which
--   add up to total nonfarm; 3-7 overlap), not a NAICS depth. supersector_industry_code is the
--   industry's level-2 parent, an industry_code, null on the 5 industries at levels 0-1: grouping
--   by it sums the whole subtree unless display_level = 2 is also filtered. It is not SAE's
--   2-digit supersector_code. naics_code is in the OEWS workbook form (`336400`, `23`, `31-33`)
--   where BLS's code is unambiguous, else null; naics_text is BLS's
--   free text (`3361,2,3`, `part 2382`), null where BLS prints `-`. Every industry with a naics_code
--   is private, while oews.national_industry's 611xxx / 622xxx rows are all-owner: join those to
--   oews.national_ownership where ownership = 'private', and QCEW on its private ownership
--   (QCEW codes are unpadded: naics_text, or naics_code for the hyphenated sectors).
-- * Counts BLS publishes in thousands (jobs, aggregate hours and payrolls) are stored whole, as
--   bigint. The trailing comments are CES data type codes.
-- * The last three columns are the lineage of the raw observations a row merges (their max):
--   dd_effective_date is the first of the month after the reference month (January 1 of year + 1
--   for an annual average), dd_as_at_date the source file's Last-Modified, dd_sourced_at the start
--   of the run that downloaded it.
drop table lake.data.bls.ces.monthly;
drop table lake.data.bls.ces.annual;

-- An industry's jobs, hours and earnings, month by month: one row per month x industry x seasonal
-- adjustment. Key: (date, industry_code, seasonally_adjusted). Never sum over seasonally_adjusted,
-- and only display_level = 2 adds up to total nonfarm. `where preliminary` is the latest release.
create table lake.data.bls.ces.monthly (
    year smallint not null,
    date date not null,                 -- first day of the reference month
    industry_code varchar not null,     -- 8-digit CES code
    industry_name varchar not null,
    display_level tinyint not null,     -- BLS indentation 0-7
    supersector_industry_code varchar,  -- level-2 parent industry_code; null on levels 0-1
    supersector_industry_name varchar,  -- its industry_name
    naics_code varchar,                 -- OEWS form where unambiguous
    naics_text varchar,                 -- BLS free text; null for `-`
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
    preliminary boolean not null,       -- BLS footnote P: the two months of the latest release
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- An industry's annual averages as BLS publishes them (period M13), which exist only not
-- seasonally adjusted and only for complete years. Key: (year, industry_code). The measures are
-- those of `monthly`, in the same order and units; hours and earnings are BLS's weighted
-- averages, not means of the months. seasonally_adjusted is always false, so that
-- `join ces.monthly using (industry_code, year, seasonally_adjusted)` takes the unadjusted months.
create table lake.data.bls.ces.annual (
    year smallint not null,
    industry_code varchar not null,
    industry_name varchar not null,
    display_level tinyint not null,
    supersector_industry_code varchar,
    supersector_industry_name varchar,
    naics_code varchar,
    naics_text varchar,
    seasonally_adjusted boolean not null,  -- always false
    employment bigint not null,
    women_employment bigint,
    production_employment bigint,
    avg_weekly_hours double,
    avg_weekly_overtime_hours double,
    avg_hourly_earnings double,
    avg_hourly_earnings_excl_overtime double,
    avg_weekly_earnings double,
    real_avg_hourly_earnings double,
    real_avg_weekly_earnings double,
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
    production_real_avg_hourly_earnings double,
    production_real_avg_weekly_earnings double,
    production_aggregate_weekly_hours bigint,
    production_aggregate_weekly_overtime_hours bigint,
    production_aggregate_weekly_payrolls bigint,
    production_aggregate_weekly_hours_index_2002 double,
    production_aggregate_weekly_payrolls_index_2002 double,
    -- footnote B: the four real-earnings columns average 11 months (2025, no October CPI)
    real_earnings_omit_october boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- How broad-based job growth is: the percent of industries with rising employment (unchanged
-- counted half), over BLS's own list of 4-digit industries. One row per month x index. Key:
-- (date, industry_code); industry_code is 05000000 (total private) or 30000000 (manufacturing),
-- whose industries are also in total private's: never average across rows.
create table lake.data.bls.ces.diffusion (
    year smallint not null,
    date date not null,
    industry_code varchar not null,
    industry_name varchar not null,
    diffusion_index_1_month double not null,   -- 21, seasonally adjusted
    diffusion_index_3_month double not null,   -- 22, seasonally adjusted
    diffusion_index_6_month double not null,   -- 23, seasonally adjusted
    diffusion_index_12_month double not null,  -- 24, not seasonally adjusted
    preliminary boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- How complete the sample behind a month's estimate was: one row per month, percent as
-- published. Key: (date). A null is a closing not yet reached, a rate not yet collected, or a
-- month BLS did not publish one for.
create table lake.data.bls.ces.collection_rates (
    year smallint not null,
    date date not null,
    collection_rate_first_closing_pct double,        -- CEU00000000C1
    collection_rate_second_closing_pct double,       -- CEU00000000C2
    collection_rate_third_closing_pct double,        -- CEU00000000C3
    private_response_rate_third_closing_pct double,  -- CEU05000000RR, total private, from 2009-04
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
