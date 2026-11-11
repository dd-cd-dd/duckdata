-- Where `dd-scrape hmda fetch` lands the HMDA national loan-level files (2018+ public LAR and its
-- transmittal sheet, snapshot and dynamic products): `hmda.raw.lar` and `hmda.raw.ts`. `raw` is a
-- DuckLake schema nested in `hmda`, so the parent comes first. Every file lands in the one table of
-- its kind, partitioned by `filename` (`hmda.snapshot_2025_lar`, `hmda.dynamic_2024_ts`, ...), and the
-- sink (dd_scrape.hmda._lake.replace_file_partition) only ever deletes and inserts one file's
-- partition, so snapshot and dynamic rows of one year coexist, told apart by `filename`. The sink
-- never creates a table: columns are dd_scrape.hmda.SCHEMAS[kind] exactly (names, order, types:
-- String varchar, Int16 smallint, Int64 bigint, Date date, Datetime(us, UTC) timestamptz). Close to
-- source: every source column is varchar but `activity_year` (smallint) and the TS `lar_count`
-- (bigint), empty fields stay '' (a state distinct from `NA`), and every column is NOT NULL. No
-- primary key, unique or check: DuckLake does not support them. A schema change ships as a V6+.
create schema if not exists lake.hmda;
create schema if not exists lake.hmda.raw;

-- One row per loan or application a filer acted on in the year: the 99 public LAR columns in file
-- order (the 2018 snapshot's `loan_to_value_ratio` lands as `combined_loan_to_value_ratio`), then
-- `filename` and the three lineage columns. `dd_effective_date` is March 1 of the year after
-- `activity_year` (the filing deadline), `dd_as_at_date` the zip's Last-Modified, `dd_sourced_at`
-- the start of the run that downloaded the file.
create table lake.hmda.raw.lar (
    activity_year smallint not null,
    lei varchar not null,
    derived_msa_md varchar not null,
    state_code varchar not null,
    county_code varchar not null,
    census_tract varchar not null,
    conforming_loan_limit varchar not null,
    derived_loan_product_type varchar not null,
    derived_dwelling_category varchar not null,
    derived_ethnicity varchar not null,
    derived_race varchar not null,
    derived_sex varchar not null,
    action_taken varchar not null,
    purchaser_type varchar not null,
    preapproval varchar not null,
    loan_type varchar not null,
    loan_purpose varchar not null,
    lien_status varchar not null,
    reverse_mortgage varchar not null,
    open_end_line_of_credit varchar not null,
    business_or_commercial_purpose varchar not null,
    loan_amount varchar not null,
    combined_loan_to_value_ratio varchar not null,
    interest_rate varchar not null,
    rate_spread varchar not null,
    hoepa_status varchar not null,
    total_loan_costs varchar not null,
    total_points_and_fees varchar not null,
    origination_charges varchar not null,
    discount_points varchar not null,
    lender_credits varchar not null,
    loan_term varchar not null,
    prepayment_penalty_term varchar not null,
    intro_rate_period varchar not null,
    negative_amortization varchar not null,
    interest_only_payment varchar not null,
    balloon_payment varchar not null,
    other_nonamortizing_features varchar not null,
    property_value varchar not null,
    construction_method varchar not null,
    occupancy_type varchar not null,
    manufactured_home_secured_property_type varchar not null,
    manufactured_home_land_property_interest varchar not null,
    total_units varchar not null,
    multifamily_affordable_units varchar not null,
    income varchar not null,
    debt_to_income_ratio varchar not null,
    applicant_credit_score_type varchar not null,
    co_applicant_credit_score_type varchar not null,
    applicant_ethnicity_1 varchar not null,
    applicant_ethnicity_2 varchar not null,
    applicant_ethnicity_3 varchar not null,
    applicant_ethnicity_4 varchar not null,
    applicant_ethnicity_5 varchar not null,
    co_applicant_ethnicity_1 varchar not null,
    co_applicant_ethnicity_2 varchar not null,
    co_applicant_ethnicity_3 varchar not null,
    co_applicant_ethnicity_4 varchar not null,
    co_applicant_ethnicity_5 varchar not null,
    applicant_ethnicity_observed varchar not null,
    co_applicant_ethnicity_observed varchar not null,
    applicant_race_1 varchar not null,
    applicant_race_2 varchar not null,
    applicant_race_3 varchar not null,
    applicant_race_4 varchar not null,
    applicant_race_5 varchar not null,
    co_applicant_race_1 varchar not null,
    co_applicant_race_2 varchar not null,
    co_applicant_race_3 varchar not null,
    co_applicant_race_4 varchar not null,
    co_applicant_race_5 varchar not null,
    applicant_race_observed varchar not null,
    co_applicant_race_observed varchar not null,
    applicant_sex varchar not null,
    co_applicant_sex varchar not null,
    applicant_sex_observed varchar not null,
    co_applicant_sex_observed varchar not null,
    applicant_age varchar not null,
    co_applicant_age varchar not null,
    applicant_age_above_62 varchar not null,
    co_applicant_age_above_62 varchar not null,
    submission_of_application varchar not null,
    initially_payable_to_institution varchar not null,
    aus_1 varchar not null,
    aus_2 varchar not null,
    aus_3 varchar not null,
    aus_4 varchar not null,
    aus_5 varchar not null,
    denial_reason_1 varchar not null,
    denial_reason_2 varchar not null,
    denial_reason_3 varchar not null,
    denial_reason_4 varchar not null,
    tract_population varchar not null,
    tract_minority_population_percent varchar not null,
    ffiec_msa_md_median_family_income varchar not null,
    tract_to_msa_income_percentage varchar not null,
    tract_owner_occupied_units varchar not null,
    tract_one_to_four_family_homes varchar not null,
    tract_median_age_of_housing_units varchar not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per filer: the 10 transmittal sheet columns in file order, then `filename` and the
-- three lineage columns, as in `lar`. `lar_count` is the filer's LAR rows in that year's file.
create table lake.hmda.raw.ts (
    activity_year smallint not null,
    calendar_quarter varchar not null,
    lei varchar not null,
    tax_id varchar not null,
    agency_code varchar not null,
    respondent_name varchar not null,
    respondent_state varchar not null,
    respondent_city varchar not null,
    respondent_zip_code varchar not null,
    lar_count bigint not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- Partition both tables by `filename`. Last because sqlfluff's duckdb dialect cannot parse
-- `set partitioned by` and stops linting the file at the first one.
alter table lake.hmda.raw.lar set partitioned by (filename);
alter table lake.hmda.raw.ts set partitioned by (filename);
