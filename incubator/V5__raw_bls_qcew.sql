create schema lake.raw.bls.qcew;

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

-- Partition by filename so a refetch replaces one file as a whole-partition drop.
-- Last because sqlfluff's duckdb dialect cannot parse set partitioned by and stops there.
alter table lake.raw.bls.qcew.qtrly_singlefile set partitioned by (filename);
alter table lake.raw.bls.qcew.annual_singlefile set partitioned by (filename);
alter table lake.raw.bls.qcew.area_titles set partitioned by (filename);
alter table lake.raw.bls.qcew.industry_titles set partitioned by (filename);
alter table lake.raw.bls.qcew.ownership_titles set partitioned by (filename);
alter table lake.raw.bls.qcew.size_titles set partitioned by (filename);
alter table lake.raw.bls.qcew.agglevel_titles set partitioned by (filename);
