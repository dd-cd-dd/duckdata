-- `lake.data.bls.qcew` as one table per geography and grain, replacing V9's `quarterly` and
-- `annual` (dropped here with their rows: `dd-clean bls build` rebuilds every period from
-- `lake.raw.bls.qcew`). The design: docs/knowledge-base/bls/qcew/clean_tables.md. The schemas in
-- dd_clean.bls.QCEW_TABLES must match these columns exactly (names, order, types).
--
-- Six geographies (national, state, county, msa, microsa, csa) x two grains (quarterly, from the
-- quarterly single files; annual, BLS's own annual averages with their own, stricter disclosure).
-- A raw row lands in the table its agglvl_code names; the rollups 91-96 (USMSA, USCMS, USNMS,
-- ownerships 8 and 9) land in none: each is a sum of rows these tables hold.
--
-- Conventions of every table:
-- * Areas of one table are disjoint, but area types overlap each other (states = counties; MSAs
--   lie inside CSAs): never add rows of two tables.
-- * Within a national, state, county or msa table the only thing that nests is
--   aggregation_level: total (all ownerships, all industries; agglvl x0) > ownership_total (one
--   ownership, x1) > domain > supersector > sector > naics3 > naics4 > naics5 > naics6 (that
--   ownership's industries, x2-x8). Fix it before summing. The four ownerships 1, 2, 3, 5 are
--   disjoint. A total is a row: below it sums of detail fall short wherever a cell is suppressed.
-- * industry_code '10' is at two levels (total, ownership 0; ownership_total, ownerships 1, 2, 3,
--   5): filter ownership = 'all' or aggregation_level = 'total', never industry_code = '10' alone,
--   which counts every job twice.
-- * microsa and csa tables are area totals only (agglvl 80, 30): no ownership or industry.
-- * NOT NULL on everything but the measures, and on every column of csa_*, whose totals are never
--   suppressed (1990-2026); a MicroSA total is (Safford, AZ, C4094, 2001-2003). A null measure is
--   "BLS published no number", never 0: a suppressed cell (disclosure N) keeps its row and its
--   establishment count (from 2004), every other measure null; a wage per job is also null where
--   there is no employment to divide by.
-- * Not carried: disclosure `-` rows and the published all-zero quarterly rows (cells that did
--   not exist), and BLS's lq_* and oty_* columns (recomputable from these).
-- * in_us_total: false for the areas of Puerto Rico (72) and the Virgin Islands (78), which the
--   national rows exclude; `where in_us_total` makes an area type add up to the nation.
-- * preliminary: true for every row of the latest year the quarterly single file holds (its
--   quarters, and that year's annual averages until the next year's Q1 file lands); every build
--   resets it on all twelve tables.
-- * All measures are whole numbers: counts, or whole U.S. dollars.
-- * No primary key, unique or check: DuckLake does not support them. Each table's key is stated
--   above it and asserted by the build (`unique_key`). No `comment on` (docs/dev/lake-patterns.md).
-- * The last three columns are the lineage of the raw data row, carried unchanged.
drop table lake.data.bls.qcew.quarterly;
drop table lake.data.bls.qcew.annual;

-- The nation by ownership and industry, a quarter (agglvl 10-18). Key: (year, quarter,
-- ownership_code, industry_code). US000 excludes Puerto Rico and the Virgin Islands. The trailing
-- comments name the raw column of lake.raw.bls.qcew.qtrly_singlefile.
create table lake.data.bls.qcew.national_quarterly (
    year smallint not null,
    quarter tinyint not null,             -- qtr, 1-4
    date date not null,                   -- first day of the quarter: the latest quarter is max(date)
    preliminary boolean not null,         -- year >= the latest year of the quarterly single file
    ownership_code varchar not null,      -- own_code: 0 all, 1 federal, 2 state, 3 local, 5 private
    ownership varchar not null,           -- all | federal | state | local | private
    industry_code varchar not null,       -- verbatim: 10, 101, 1011, 31-33, 5417, 238111
    industry_name varchar not null,       -- industry_title without its code prefix
    aggregation_level varchar not null,   -- total | ownership_total | domain | supersector | sector | naics3 .. naics6
    agglvl_code varchar not null,         -- BLS's aggregation level, verbatim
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

-- A state, DC, PR or VI by ownership and industry, a quarter (agglvl 50-58). Key: (year, quarter,
-- area_code, ownership_code, industry_code). OVERLAP: the counties of county_quarterly.
create table lake.data.bls.qcew.state_quarterly (
    year smallint not null,
    quarter tinyint not null,
    date date not null,
    preliminary boolean not null,
    area_code varchar not null,           -- area_fips: 06000, 06075, 06999 (unknown county), C1018, CS122
    area_name varchar not null,           -- area_title without its type suffix
    state_fips varchar not null,          -- left(area_fips, 2): joins oews.state
    in_us_total boolean not null,         -- false for the areas of PR and VI, which US000 excludes
    ownership_code varchar not null,
    ownership varchar not null,
    industry_code varchar not null,
    industry_name varchar not null,
    aggregation_level varchar not null,
    agglvl_code varchar not null,
    establishments bigint,
    employment_month1 bigint,
    employment_month2 bigint,
    employment_month3 bigint,
    total_wages bigint,
    ui_taxable_wages bigint,
    ui_contributions bigint,
    avg_weekly_wage bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A county, or a state's unknown-county remainder SS999, by ownership and industry, a quarter
-- (agglvl 70-78). Key: (year, quarter, area_code, ownership_code, industry_code). A state's
-- counties with its SS999 row add up to the state; filter `area_code not like '__999'` to rank
-- counties. OVERLAP: state_quarterly, and the MSAs, MicroSAs and CSAs they lie in.
create table lake.data.bls.qcew.county_quarterly (
    year smallint not null,
    quarter tinyint not null,
    date date not null,
    preliminary boolean not null,
    area_code varchar not null,
    area_name varchar not null,
    state_fips varchar not null,
    in_us_total boolean not null,
    ownership_code varchar not null,
    ownership varchar not null,
    industry_code varchar not null,
    industry_name varchar not null,
    aggregation_level varchar not null,
    agglvl_code varchar not null,
    establishments bigint,
    employment_month1 bigint,
    employment_month2 bigint,
    employment_month3 bigint,
    total_wages bigint,
    ui_taxable_wages bigint,
    ui_contributions bigint,
    avg_weekly_wage bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A metropolitan statistical area, a quarter (agglvl 40-48). Key: (year, quarter, area_code,
-- ownership_code, industry_code). By ownership and industry through 2025 Q2 (private only below
-- ownership_total); from 2025 Q3 BLS publishes the totals only. OVERLAP: counties, CSAs.
create table lake.data.bls.qcew.msa_quarterly (
    year smallint not null,
    quarter tinyint not null,
    date date not null,
    preliminary boolean not null,
    area_code varchar not null,
    metro_code varchar not null,          -- 5-digit CBSA code, substr(area_fips, 2) || '0': joins oews.metro
    area_name varchar not null,
    in_us_total boolean not null,
    ownership_code varchar not null,
    ownership varchar not null,
    industry_code varchar not null,
    industry_name varchar not null,
    aggregation_level varchar not null,
    agglvl_code varchar not null,
    establishments bigint,
    employment_month1 bigint,
    employment_month2 bigint,
    employment_month3 bigint,
    total_wages bigint,
    ui_taxable_wages bigint,
    ui_contributions bigint,
    avg_weekly_wage bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A micropolitan statistical area's total, a quarter (agglvl 80). Key: (year, quarter, area_code).
-- OVERLAP: counties, CSAs.
create table lake.data.bls.qcew.microsa_quarterly (
    year smallint not null,
    quarter tinyint not null,
    date date not null,
    preliminary boolean not null,
    area_code varchar not null,
    area_name varchar not null,
    in_us_total boolean not null,
    establishments bigint,
    employment_month1 bigint,
    employment_month2 bigint,
    employment_month3 bigint,
    total_wages bigint,
    ui_taxable_wages bigint,
    ui_contributions bigint,
    avg_weekly_wage bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A combined statistical area's total, a quarter (agglvl 30). Key: (year, quarter, area_code).
-- OVERLAP: the MSAs and MicroSAs it combines, counties.
create table lake.data.bls.qcew.csa_quarterly (
    year smallint not null,
    quarter tinyint not null,
    date date not null,
    preliminary boolean not null,
    area_code varchar not null,
    area_name varchar not null,
    in_us_total boolean not null,
    establishments bigint not null,
    employment_month1 bigint not null,
    employment_month2 bigint not null,
    employment_month3 bigint not null,
    total_wages bigint not null,
    ui_taxable_wages bigint not null,
    ui_contributions bigint not null,
    avg_weekly_wage bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The nation's annual averages by ownership and industry (agglvl 10-18). Key: (year,
-- ownership_code, industry_code). The trailing comments name the raw column of
-- lake.raw.bls.qcew.annual_singlefile.
create table lake.data.bls.qcew.national_annual (
    year smallint not null,
    preliminary boolean not null,
    ownership_code varchar not null,
    ownership varchar not null,
    industry_code varchar not null,
    industry_name varchar not null,
    aggregation_level varchar not null,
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

-- A state's annual averages (agglvl 50-58). Key: (year, area_code, ownership_code, industry_code).
-- OVERLAP: county_annual.
create table lake.data.bls.qcew.state_annual (
    year smallint not null,
    preliminary boolean not null,
    area_code varchar not null,
    area_name varchar not null,
    state_fips varchar not null,
    in_us_total boolean not null,
    ownership_code varchar not null,
    ownership varchar not null,
    industry_code varchar not null,
    industry_name varchar not null,
    aggregation_level varchar not null,
    agglvl_code varchar not null,
    avg_establishments bigint,
    avg_employment bigint,
    total_wages bigint,
    ui_taxable_wages bigint,
    ui_contributions bigint,
    avg_weekly_wage bigint,
    avg_annual_pay bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A county's annual averages (agglvl 70-78). Key: (year, area_code, ownership_code,
-- industry_code). OVERLAP: state_annual, and the MSAs, MicroSAs and CSAs.
create table lake.data.bls.qcew.county_annual (
    year smallint not null,
    preliminary boolean not null,
    area_code varchar not null,
    area_name varchar not null,
    state_fips varchar not null,
    in_us_total boolean not null,
    ownership_code varchar not null,
    ownership varchar not null,
    industry_code varchar not null,
    industry_name varchar not null,
    aggregation_level varchar not null,
    agglvl_code varchar not null,
    avg_establishments bigint,
    avg_employment bigint,
    total_wages bigint,
    ui_taxable_wages bigint,
    ui_contributions bigint,
    avg_weekly_wage bigint,
    avg_annual_pay bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A metropolitan area's annual averages (agglvl 40-48). Key: (year, area_code, ownership_code,
-- industry_code). By ownership and industry for years before 2025, totals only from 2025.
-- OVERLAP: counties, CSAs.
create table lake.data.bls.qcew.msa_annual (
    year smallint not null,
    preliminary boolean not null,
    area_code varchar not null,
    metro_code varchar not null,
    area_name varchar not null,
    in_us_total boolean not null,
    ownership_code varchar not null,
    ownership varchar not null,
    industry_code varchar not null,
    industry_name varchar not null,
    aggregation_level varchar not null,
    agglvl_code varchar not null,
    avg_establishments bigint,
    avg_employment bigint,
    total_wages bigint,
    ui_taxable_wages bigint,
    ui_contributions bigint,
    avg_weekly_wage bigint,
    avg_annual_pay bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A micropolitan area's annual averages (agglvl 80). Key: (year, area_code). OVERLAP: counties,
-- CSAs.
create table lake.data.bls.qcew.microsa_annual (
    year smallint not null,
    preliminary boolean not null,
    area_code varchar not null,
    area_name varchar not null,
    in_us_total boolean not null,
    avg_establishments bigint,
    avg_employment bigint,
    total_wages bigint,
    ui_taxable_wages bigint,
    ui_contributions bigint,
    avg_weekly_wage bigint,
    avg_annual_pay bigint,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- A CSA's annual averages (agglvl 30). Key: (year, area_code). OVERLAP: MSAs, MicroSAs, counties.
create table lake.data.bls.qcew.csa_annual (
    year smallint not null,
    preliminary boolean not null,
    area_code varchar not null,
    area_name varchar not null,
    in_us_total boolean not null,
    avg_establishments bigint not null,
    avg_employment bigint not null,
    total_wages bigint not null,
    ui_taxable_wages bigint not null,
    ui_contributions bigint not null,
    avg_weekly_wage bigint not null,
    avg_annual_pay bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);
