create schema lake.data.bls.qcew;

create table lake.data.bls.qcew.quarterly (
    year smallint not null,
    quarter tinyint not null,
    area_type varchar not null,
    area_code varchar not null,
    area_name varchar not null,
    ownership_code varchar not null,
    ownership_name varchar not null,
    industry_code varchar not null,
    industry_name varchar not null,
    industry_level varchar not null,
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
