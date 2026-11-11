-- Where `dd-clean bls build` writes the friendly QCEW tables: `lake.data.bls.qcew`. Declared here,
-- not created by the build, so DuckLake enforces NOT NULL and keeps earlier years: each build
-- replaces only the years it read. Column meanings:
-- docs/knowledge-base/bls/qcew/qcew_clean_data_dictionary.md; the design:
-- docs/knowledge-base/bls/qcew/clean_tables.md. The schemas in dd_clean.bls.QCEW_TABLES must match these columns
-- exactly (names, order, types). Measures are the only nullable columns; a null means BLS
-- published no number (a suppressed cell, or a wage per job where there are no jobs), never 0.
-- All measures are whole numbers: counts, or whole U.S. dollars. No primary key, unique or check:
-- DuckLake does not support them. Not partitioned: a year is written as its own files, so
-- replacing one already drops whole files.
-- Every area type, ownership and industry level is in both tables, and they overlap: fix
-- area_type, industry_level and the ownership before summing.
-- Both end with the three lineage columns, carried unchanged from the raw data row. The parent
-- `lake.data.bls` is V1's.
create schema lake.data.bls.qcew;

-- One row per year x quarter x area x ownership x industry that existed in the quarter.
-- Key: (year, quarter, area_code, ownership_code, industry_code). A year is written in runs sorted
-- by (year, area_code, ownership_code, industry_code, quarter), not as one sorted table: order by
-- when order matters. The trailing comments name the raw column of
-- lake.raw.bls.qcew.qtrly_singlefile.
create table lake.data.bls.qcew.quarterly (
    year smallint not null,
    quarter tinyint not null,             -- qtr, 1-4
    area_type varchar not null,           -- national | national_subtotal | state | county | msa | microsa | csa
    area_code varchar not null,           -- area_fips: US000, 56000, 56045, 56999, C1018, CS122
    area_name varchar not null,
    ownership_code varchar not null,      -- own_code: 0 all, 1 federal, 2 state, 3 local, 5 private; rollups 8, 9
    ownership_name varchar not null,
    industry_code varchar not null,       -- BLS rollups (10, 101, 1011) and NAICS (31-33, 5417)
    industry_name varchar not null,
    industry_level varchar not null,      -- total | domain | supersector | sector | naics3 .. naics6
    agglvl_code varchar not null,         -- BLS aggregation level: states both levels above
    establishments bigint,                -- qtrly_estabs; kept on suppressed rows from 2004
    employment_month1 bigint,             -- month1_emplvl, jobs in the pay period including the 12th
    employment_month2 bigint,             -- month2_emplvl
    employment_month3 bigint,             -- month3_emplvl
    total_wages bigint,                   -- total_qtrly_wages, USD paid in the quarter
    ui_taxable_wages bigint,              -- taxable_qtrly_wages, USD
    ui_contributions bigint,              -- qtrly_contributions, USD
    avg_weekly_wage bigint,               -- avg_wkly_wage, USD; null when the three months sum to 0
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per year x area x ownership x industry: BLS's annual averages, with their own
-- (stricter) disclosure. Key: (year, area_code, ownership_code, industry_code); a year is written
-- in runs sorted by it. The trailing comments name the raw column of lake.raw.bls.qcew.annual_singlefile.
create table lake.data.bls.qcew.annual (
    year smallint not null,
    area_type varchar not null,
    area_code varchar not null,
    area_name varchar not null,
    ownership_code varchar not null,
    ownership_name varchar not null,
    industry_code varchar not null,
    industry_name varchar not null,
    industry_level varchar not null,
    agglvl_code varchar not null,
    avg_establishments bigint,            -- annual_avg_estabs, mean of the 4 quarters; can round to 0
    avg_employment bigint,                -- annual_avg_emplvl, mean of the 12 months; can round to 0
    total_wages bigint,                   -- total_annual_wages, USD paid in the year
    ui_taxable_wages bigint,              -- taxable_annual_wages, USD
    ui_contributions bigint,              -- annual_contributions, USD
    avg_weekly_wage bigint,               -- annual_avg_wkly_wage, USD; null when no employment
    avg_annual_pay bigint,                -- avg_annual_pay, USD per job; null when no employment
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
