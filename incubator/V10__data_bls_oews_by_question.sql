-- `lake.data.bls.oews` as one table per question an analyst asks, replacing V7's `national` and
-- `geo` (dropped here with their rows: `dd-clean bls build` rebuilds every year from
-- `lake.raw.bls.oews`). The design: docs/knowledge-base/bls/oews/clean_tables.md.
-- The schemas in dd_clean.bls.OEWS_TABLES (and dd_clean.bls._oews_series for `series`) must
-- match these columns exactly (names, order, types).
--
-- Seven tables are built from the yearly all-data workbooks (`lake.raw.bls.oews.oesm<YY>all`, May
-- 2011 on), one year per transaction; `series` is the current `time.series` release, replaced
-- whole. Apart from `national_ownership` and `series`, whose comments name their overlaps, no
-- query over one table double counts across geographies or ownerships; within a table the levels
-- of a hierarchy (occupation_group, industry_level) still nest, and a total is a row, never a
-- sum: filter the level before adding.
--
-- Conventions of every table:
-- * NOT NULL on everything but the measures (and series.value). A null measure means BLS
--   published no number for the cell (suppressed, not applicable or top-coded), never 0.
--   Two BLS placeholders: employment 99999 on 31 rows of 2011-2013 is kept as published (exclude
--   it from sums); mean_prse -100 on 1,332 rows of 2011, 2012 and 2014 is null, as the `*` later
--   workbooks print in those cells is (a relative standard error is never negative).
-- * No primary key, unique or check: DuckLake does not support them. Each table's key is stated
--   above it and asserted by the build (`unique_key`).
-- * No `comment on`: DuckDB 2.0 cannot address a table in a nested schema there ("Too many
--   qualifications found"; docs/dev/lake-patterns.md), so the comments are in this file.
-- * year is the May reference year. methodology_code names how that year was estimated and
--   classified, the last start year <= year: D11 (2011), D12 (2012-2015), D16 (2016), D17
--   (2017-2018), D19 (2019-2020), M21 (2021), M22 (2022-2024), M25 (2025-), per
--   docs/knowledge-base/bls/oews/methodology_and_comparability.md#methodology_code. Rows of one
--   code are one consistent panel; rows of two are not directly comparable.
-- * area_vintage (metro, metro_division, nonmetro only) is the first May of the year's area
--   definitions: 2011 (2011-2014), 2015 (2015-2017), 2018 (2018-2023), 2024 (2024-). An area code
--   is comparable only within one vintage. States have none.
-- * occupation_code is the SOC code as the workbook writes it (15-1252; 00-0000 is All
--   Occupations); occupation_group is its level: total | major | minor | broad | detailed. A code
--   the workbook lists as both broad and detailed is detailed.
-- * Money is USD: hourly wages to the cent, annual wages to $10. The *_rse_pct columns are
--   relative standard errors in percent. hourly_wages_top_coded / annual_wages_top_coded are true
--   when at least one of that unit's six wages is at or above the year's ceiling (workbook `#`),
--   and that wage is null.
-- * Names (*_name) are the year's own titles, never crosswalked across years.
-- * The last three columns are the lineage of the raw rows a row was built from (their max):
--   dd_effective_date is April 1 of the year after `year` (May estimates are scheduled for
--   release the next April), dd_as_at_date the source file's Last-Modified, dd_sourced_at the
--   start of the run that downloaded it.
drop table lake.data.bls.oews.national;
drop table lake.data.bls.oews.geo;

-- US wage and employment of an occupation: one row per year x occupation, all industries, all
-- owners (workbook area_type 1, naics 000000). Key: (year, occupation_code). No area-relative
-- measures: jobs_1000 and loc_quotient are never published for the nation. The trailing comments
-- name the workbook column.
create table lake.data.bls.oews.national_occupation (
    year smallint not null,
    methodology_code varchar not null,
    occupation_code varchar not null,     -- occ_code
    occupation_name varchar not null,     -- occ_title
    occupation_group varchar not null,    -- o_group: total | major | minor | broad | detailed
    employment bigint,                    -- tot_emp, jobs; excludes the self-employed
    employment_rse_pct double,            -- emp_prse
    hourly_mean_wage double,              -- h_mean
    hourly_p10_wage double,               -- h_pct10
    hourly_p25_wage double,               -- h_pct25
    hourly_median_wage double,            -- h_median
    hourly_p75_wage double,               -- h_pct75
    hourly_p90_wage double,               -- h_pct90
    annual_mean_wage double,              -- a_mean
    annual_p10_wage double,               -- a_pct10
    annual_p25_wage double,               -- a_pct25
    annual_median_wage double,            -- a_median
    annual_p75_wage double,               -- a_pct75
    annual_p90_wage double,               -- a_pct90
    mean_wage_rse_pct double,             -- mean_prse, of the hourly and the annual mean
    hourly_wages_top_coded boolean not null,
    annual_wages_top_coded boolean not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- Staffing pattern of an industry: one row per year x industry x occupation, the nation, each
-- industry as BLS scopes it. Key: (year, naics_code, occupation_code). OVERLAP: industries
-- nest (a sector holds its naics3, which hold their naics4, ...): fix industry_level before
-- summing. No cross-industry row (that is national_occupation) and no ownership slice (that is
-- national_ownership).
create table lake.data.bls.oews.national_industry (
    year smallint not null,
    methodology_code varchar not null,
    naics_code varchar not null,          -- naics, as the workbook writes it: 31-33, 541500, 3250A1, 999200
    industry_name varchar not null,       -- naics_title
    industry_level varchar not null,      -- by the shape of naics_code: sector | naics3 | naics4 | naics5 | naics6
    sector_code varchar not null,         -- the same year's sector row that holds naics_code: 31-33, 48-49, 99
    sector_name varchar not null,
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_group varchar not null,
    employment bigint,
    employment_rse_pct double,
    pct_of_industry_employment double,    -- pct_total: the occupation's share of the industry's jobs, percent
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

-- Public against private pay: one row per year x industry x owner x occupation, the nation.
-- Key: (year, naics_code, ownership, occupation_code). naics_code is 000000 (all industries:
-- workbook naics 000001, 999001, 999101, 999201, 999301) or an industry of education (611xxx) or
-- hospitals (622xxx), the only ones published by owner (workbook own_code 2, 3, 5).
-- OVERLAP: under 000000, `government` is the sum of `federal`, `state` and `local`; never add it
-- to them. `private` + `government` is every job. Under 611xxx / 622xxx the owners are `state`,
-- `local` and `private` and do not overlap (there is no `government` or `federal` row), but those
-- industries lie inside the 000000 rows and inside each other (611000 holds 611100): fix
-- naics_code before summing by ownership.
create table lake.data.bls.oews.national_ownership (
    year smallint not null,
    methodology_code varchar not null,
    naics_code varchar not null,          -- 000000, or the naics of a 611xxx / 622xxx industry
    industry_name varchar not null,       -- the all-owner title of naics_code in the same year, never naming an owner
    ownership varchar not null,           -- private | government | federal | state | local
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_group varchar not null,
    employment bigint,
    employment_rse_pct double,
    pct_of_industry_employment double,    -- pct_total: of the owner's jobs in the industry, percent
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

-- An occupation in a state: one row per year x state x occupation, all industries (workbook
-- area_type 2 and 3). Key: (year, state_fips, occupation_code). The 50 states, DC (11) and the
-- territories Guam (66), Puerto Rico (72) and the Virgin Islands (78) (area_type 3), which the
-- national tables do not include: the 51 others add up to the nation, within rounding (2024:
-- 6,130 more).
create table lake.data.bls.oews.state (
    year smallint not null,
    methodology_code varchar not null,
    state_fips varchar not null,          -- area: 2-digit FIPS, 06
    state_name varchar not null,          -- area_title
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_group varchar not null,
    employment bigint,
    employment_rse_pct double,
    employment_per_1000_jobs double,      -- jobs_1000: the occupation's jobs per 1,000 jobs in the state
    location_quotient double,             -- loc_quotient: its share of the state's jobs over its share of the nation's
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

-- Metro comparisons: one row per year x metropolitan area x occupation, all industries (workbook
-- area_type 4). Key: (year, metro_code, occupation_code). A metro that spans states is one row,
-- under no state. `metro` and `nonmetro` do not overlap.
create table lake.data.bls.oews.metro (
    year smallint not null,
    methodology_code varchar not null,
    area_vintage smallint not null,       -- 2011 | 2015 | 2018 | 2024
    metro_code varchar not null,          -- area: 5-digit CBSA code; a NECTA code in New England before 2024
    metro_name varchar not null,          -- area_title
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_group varchar not null,
    employment bigint,
    employment_rse_pct double,
    employment_per_1000_jobs double,      -- jobs_1000, per 1,000 jobs in the metro
    location_quotient double,             -- loc_quotient, against the nation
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

-- Parts of the largest metros, May 2011 to May 2017 only: one row per year x metropolitan
-- division x occupation, all industries (workbook area_type 5). Key: (year, division_code,
-- occupation_code). OVERLAP: every division lies inside a row of `metro`; never add the two
-- tables.
create table lake.data.bls.oews.metro_division (
    year smallint not null,
    methodology_code varchar not null,
    area_vintage smallint not null,       -- 2011 | 2015
    division_code varchar not null,       -- area: 5-digit metropolitan (or NECTA) division code
    division_name varchar not null,       -- area_title
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_group varchar not null,
    employment bigint,
    employment_rse_pct double,
    employment_per_1000_jobs double,      -- jobs_1000, per 1,000 jobs in the division
    location_quotient double,             -- loc_quotient, against the nation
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

-- The rural balance of a state: one row per year x nonmetropolitan area x occupation, all
-- industries (workbook area_type 6). Key: (year, nonmetro_code, occupation_code). A nonmetro
-- area is a group of counties of one state, an OEWS definition: its code is not stable across
-- area_vintage and joins to nothing outside OEWS.
create table lake.data.bls.oews.nonmetro (
    year smallint not null,
    methodology_code varchar not null,
    area_vintage smallint not null,       -- 2011 | 2015 | 2018 | 2024
    nonmetro_code varchar not null,       -- area: 7 digits, state FIPS + a 5-digit serial: 3900002
    nonmetro_name varchar not null,       -- area_title
    state_fips varchar not null,          -- the first 2 digits of nonmetro_code; joins state.state_fips
    occupation_code varchar not null,
    occupation_name varchar not null,
    occupation_group varchar not null,
    employment bigint,
    employment_rse_pct double,
    employment_per_1000_jobs double,      -- jobs_1000, per 1,000 jobs in the area
    location_quotient double,             -- loc_quotient, against the nation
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

-- The current release as BLS's own series, long: one row per series (area x industry x
-- occupation x measure) x year. Key: (series_id, year); the table holds one release, one year
-- (period A01, not carried), replaced whole by each build. OVERLAP: every area type, industry
-- level, ownership and measure share this table: filter area_type, ownership and measure before
-- aggregating. The trailing comments name the column of lake.raw.bls.oews.series (s),
-- data_1_alldata (d) or the label table it is read from.
create table lake.data.bls.oews.series (
    series_id varchar not null,           -- s.series_id: OEU + areatype + area + industry + occupation + datatype
    year smallint not null,               -- d.year
    methodology_code varchar not null,
    area_type varchar not null,           -- national (N) | state (S) | metro (M, area_code 00...) | nonmetro (other M)
    area_code varchar not null,           -- s.area_code, BLS's 7 characters: 0000000, 0600000, 0010180, 3900002
    area_name varchar not null,           -- area.area_name
    industry_code varchar not null,       -- s.industry_code, BLS's series code: 31--34, 611002, 000001
    industry_name varchar not null,       -- industry.industry_name; names the owner of a slice
    naics_code varchar not null,          -- industry_code as the workbook tables write it: 31-33, 611000, 000000
    ownership varchar not null,           -- all | private | government | federal | state | local
    occupation_code varchar not null,     -- s.occupation_code with its hyphen: 15-1252
    occupation_name varchar not null,     -- occupation.occupation_name
    measure varchar not null,             -- s.datatype_code as the workbook tables' measure column: hourly_median_wage
    value double,                         -- d.value, in its measure's unit; null exactly when not published
    value_status varchar not null,        -- d.footnote_codes: published | not_released 8 | top_coded 5 | not_applicable 4
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
