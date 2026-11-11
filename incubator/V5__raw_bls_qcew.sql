-- Where `dd-scrape bls fetch --db qcew` lands QCEW: `lake.raw.bls.qcew`. Unlike the time.series
-- datasets (V2-V4: one table per file, created or replaced whole by its sink), QCEW's tables are
-- declared here, one per file *kind*, and the sink (dd_scrape.bls._qcew.replace_file_partition)
-- only ever deletes and inserts one file's rows: every `qcew.<year>_qtrly_singlefile` in
-- `qtrly_singlefile`, every `qcew.<year>_annual_singlefile` in `annual_singlefile`, each of the
-- five titles in its own. Each table is partitioned by `filename` (the BLS file name,
-- appended to every row by the download), so replacing one file is a whole-partition drop.
-- Columns are each file as `download` writes it (BLS's columns, then `filename`), then the three
-- lineage columns, and must match dd_scrape.bls.qcew.file_schema(name) plus
-- dd_scrape.bls.LINEAGE_SCHEMA exactly (names, order, types: String varchar, Int16 smallint, Int64
-- bigint, Float64 double, Date date, Datetime(us, UTC) timestamptz). `dd_effective_date` is the
-- first day of the month BLS schedules the row's first release in (Q1 August, Q2 December, Q3
-- March and Q4 or annual June of the next year; a title: the UTC date of its `dd_as_at_date`),
-- `dd_as_at_date` the `Last-Modified` of the zip or CSV that delivered the row and `dd_sourced_at`
-- the start of the run that downloaded it. Only the three `*disclosure_code` columns are
-- nullable (empty = disclosed, no flag); codes stay varchar (`01000`, `C1018`, `31-33`). No
-- primary key, unique or check: DuckLake does not support them. The parent `lake.raw.bls` is V1's.
create schema lake.raw.bls.qcew;

-- One row per area x ownership x industry x aggregation level x size x year x quarter, 1990 on:
-- the 42 columns of every `<year>_qtrly_singlefile` (header identical 1990-2026), then `filename`.
-- Measures are published as 0 where `disclosure_code` is N.
create table lake.raw.bls.qcew.qtrly_singlefile (
    area_fips varchar not null,
    own_code varchar not null,
    industry_code varchar not null,
    agglvl_code varchar not null,
    size_code varchar not null,
    year smallint not null,
    qtr varchar not null,
    disclosure_code varchar,
    qtrly_estabs bigint not null,
    month1_emplvl bigint not null,
    month2_emplvl bigint not null,
    month3_emplvl bigint not null,
    total_qtrly_wages bigint not null,
    taxable_qtrly_wages bigint not null,
    qtrly_contributions bigint not null,
    avg_wkly_wage bigint not null,
    lq_disclosure_code varchar,
    lq_qtrly_estabs double not null,
    lq_month1_emplvl double not null,
    lq_month2_emplvl double not null,
    lq_month3_emplvl double not null,
    lq_total_qtrly_wages double not null,
    lq_taxable_qtrly_wages double not null,
    lq_qtrly_contributions double not null,
    lq_avg_wkly_wage double not null,
    oty_disclosure_code varchar,
    oty_qtrly_estabs_chg bigint not null,
    oty_qtrly_estabs_pct_chg double not null,
    oty_month1_emplvl_chg bigint not null,
    oty_month1_emplvl_pct_chg double not null,
    oty_month2_emplvl_chg bigint not null,
    oty_month2_emplvl_pct_chg double not null,
    oty_month3_emplvl_chg bigint not null,
    oty_month3_emplvl_pct_chg double not null,
    oty_total_qtrly_wages_chg bigint not null,
    oty_total_qtrly_wages_pct_chg double not null,
    oty_taxable_qtrly_wages_chg bigint not null,
    oty_taxable_qtrly_wages_pct_chg double not null,
    oty_qtrly_contributions_chg bigint not null,
    oty_qtrly_contributions_pct_chg double not null,
    oty_avg_wkly_wage_chg bigint not null,
    oty_avg_wkly_wage_pct_chg double not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The annual counterpart (`qtr` is always A): the same layout over the 7 annual measures.
create table lake.raw.bls.qcew.annual_singlefile (
    area_fips varchar not null,
    own_code varchar not null,
    industry_code varchar not null,
    agglvl_code varchar not null,
    size_code varchar not null,
    year smallint not null,
    qtr varchar not null,
    disclosure_code varchar,
    annual_avg_estabs bigint not null,
    annual_avg_emplvl bigint not null,
    total_annual_wages bigint not null,
    taxable_annual_wages bigint not null,
    annual_contributions bigint not null,
    annual_avg_wkly_wage bigint not null,
    avg_annual_pay bigint not null,
    lq_disclosure_code varchar,
    lq_annual_avg_estabs double not null,
    lq_annual_avg_emplvl double not null,
    lq_total_annual_wages double not null,
    lq_taxable_annual_wages double not null,
    lq_annual_contributions double not null,
    lq_annual_avg_wkly_wage double not null,
    lq_avg_annual_pay double not null,
    oty_disclosure_code varchar,
    oty_annual_avg_estabs_chg bigint not null,
    oty_annual_avg_estabs_pct_chg double not null,
    oty_annual_avg_emplvl_chg bigint not null,
    oty_annual_avg_emplvl_pct_chg double not null,
    oty_total_annual_wages_chg bigint not null,
    oty_total_annual_wages_pct_chg double not null,
    oty_taxable_annual_wages_chg bigint not null,
    oty_taxable_annual_wages_pct_chg double not null,
    oty_annual_contributions_chg bigint not null,
    oty_annual_contributions_pct_chg double not null,
    oty_annual_avg_wkly_wage_chg bigint not null,
    oty_annual_avg_wkly_wage_pct_chg double not null,
    oty_avg_annual_pay_chg bigint not null,
    oty_avg_annual_pay_pct_chg double not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The five title CSVs of www.bls.gov/cew/classifications/ (current vintage), one table each.
create table lake.raw.bls.qcew.area_titles (
    area_fips varchar not null,
    area_title varchar not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.bls.qcew.industry_titles (
    industry_code varchar not null,
    industry_title varchar not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.bls.qcew.ownership_titles (
    own_code varchar not null,
    own_title varchar not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.bls.qcew.size_titles (
    size_code varchar not null,
    size_title varchar not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.bls.qcew.agglevel_titles (
    agglvl_code varchar not null,
    agglvl_title varchar not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- Partition every table by `filename`. Last because sqlfluff's duckdb dialect cannot parse
-- `set partitioned by` and stops linting the file at the first one.
alter table lake.raw.bls.qcew.qtrly_singlefile set partitioned by (filename);
alter table lake.raw.bls.qcew.annual_singlefile set partitioned by (filename);
alter table lake.raw.bls.qcew.area_titles set partitioned by (filename);
alter table lake.raw.bls.qcew.industry_titles set partitioned by (filename);
alter table lake.raw.bls.qcew.ownership_titles set partitioned by (filename);
alter table lake.raw.bls.qcew.size_titles set partitioned by (filename);
alter table lake.raw.bls.qcew.agglevel_titles set partitioned by (filename);
