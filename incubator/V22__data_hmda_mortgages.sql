-- The clean HMDA tables (docs/knowledge-base/ffiec/hmda/clean_tables.md): a central loans table, one
-- row per snapshot LAR record keyed by loan_id (the raw row's DuckLake rowid), five tables that join it
-- on loan_id, and census_tracts and filers at their own grain. Only the leaf schemas: lake.data is V1's.
create schema lake.data.hmda;
create schema lake.data.hmda.mortgages;
-- Inlining off before the creates: applicants and underwriting hold varchar[] columns, and dd_flock
-- cannot publish an inlined LIST column (lake-patterns.md, as V19)
call lake.set_option('data_inlining_row_limit', 0, schema => 'data.hmda.mortgages');

create table lake.data.hmda.mortgages.filers (
    activity_year smallint not null,
    lei varchar not null,
    respondent_name varchar not null,
    agency varchar not null,
    tax_id varchar,
    respondent_state varchar not null,
    respondent_city varchar not null,
    respondent_zip_code varchar,
    lar_count bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.hmda.mortgages.loans (
    loan_id bigint not null,
    activity_year smallint not null,
    lei varchar not null,
    action_taken varchar not null,
    purchaser_type varchar not null,
    preapproval_requested boolean not null,
    loan_type varchar not null,
    loan_purpose varchar not null,
    lien_status varchar not null,
    reverse_mortgage boolean,
    open_end_line_of_credit boolean,
    business_or_commercial_purpose boolean,
    loan_amount_midpoint bigint,
    conforming_loan_limit varchar not null,
    hoepa_status varchar not null,
    submission_of_application varchar not null,
    initially_payable_to_institution varchar not null,
    derived_ethnicity varchar not null,
    derived_race varchar not null,
    derived_sex varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.hmda.mortgages.applicants (
    loan_id bigint not null,
    activity_year smallint not null,
    applicant_role varchar not null,
    ethnicities varchar[] not null,
    ethnicity_status varchar not null,
    ethnicity_observed boolean,
    races varchar[] not null,
    race_status varchar not null,
    race_observed boolean,
    sex varchar not null,
    sex_observed boolean,
    age_band varchar not null,
    age_62_or_older boolean,
    credit_score_model varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.hmda.mortgages.underwriting (
    loan_id bigint not null,
    activity_year smallint not null,
    income_dollars bigint,
    debt_to_income_band varchar not null,
    debt_to_income_percent bigint,
    combined_loan_to_value_ratio double,
    combined_loan_to_value_status varchar not null,
    aus_systems varchar[] not null,
    aus_status varchar not null,
    denial_reasons varchar[] not null,
    denial_reasons_status varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.hmda.mortgages.repayment_terms (
    loan_id bigint not null,
    activity_year smallint not null,
    interest_rate double,
    interest_rate_status varchar not null,
    rate_spread double,
    rate_spread_status varchar not null,
    loan_term_months bigint,
    loan_term_status varchar not null,
    intro_rate_period_months bigint,
    intro_rate_period_status varchar not null,
    prepayment_penalty_term_months bigint,
    prepayment_penalty_term_status varchar not null,
    negative_amortization boolean,
    interest_only_payment boolean,
    balloon_payment boolean,
    other_nonamortizing_features boolean,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.hmda.mortgages.origination_fees (
    loan_id bigint not null,
    activity_year smallint not null,
    total_loan_costs double,
    total_points_and_fees double,
    fee_total_status varchar not null,
    origination_charges double,
    origination_charges_status varchar not null,
    discount_points double,
    discount_points_status varchar not null,
    lender_credits double,
    lender_credits_status varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.hmda.mortgages.subject_properties (
    loan_id bigint not null,
    activity_year smallint not null,
    state_code varchar,
    county_code varchar,
    census_tract varchar,
    tract_vintage smallint not null,
    msa_md_code varchar,
    msa_md_median_family_income bigint,
    construction_method varchar not null,
    occupancy_type varchar not null,
    total_units_band varchar not null,
    total_units bigint,
    property_value_midpoint bigint,
    property_value_status varchar not null,
    manufactured_home_secured_property_type varchar not null,
    manufactured_home_land_property_interest varchar not null,
    multifamily_affordable_units_percent bigint,
    multifamily_affordable_units_status varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.data.hmda.mortgages.census_tracts (
    activity_year smallint not null,
    census_tract varchar not null,
    tract_vintage smallint not null,
    acs_vintage varchar not null,
    population bigint,
    minority_population_percent double,
    tract_to_msa_income_percent double,
    owner_occupied_units bigint,
    one_to_four_family_homes bigint,
    median_housing_age_years bigint,
    median_housing_age_status varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- Why each column is in its table: one line of at most 80 characters, as V20.

-- lake.data.hmda.mortgages.filers
comment on column lake.data.hmda.mortgages.filers.activity_year is
    'Half of the filer key: a filer has one row per year, and its attributes change';
comment on column lake.data.hmda.mortgages.filers.lei is
    'Filer key, uppercased: 109 snapshot rows are lowercase in raw and would not join';
comment on column lake.data.hmda.mortgages.filers.respondent_name is
    'Filer-typed name for this year, 25 are a number or the lei; group filers by lei';
comment on column lake.data.hmda.mortgages.filers.agency is
    'Federal supervisor, not lender type: cfpb mixes large banks with nonbanks';
comment on column lake.data.hmda.mortgages.filers.tax_id is
    'Attribute, never a key: affiliates share one, it can change; null = placeholder';
comment on column lake.data.hmda.mortgages.filers.respondent_state is
    'State of the filer''s contact office, not of its lending: see subject_properties';
comment on column lake.data.hmda.mortgages.filers.respondent_city is
    'Contact office city as typed; free text, not a geography to join on';
comment on column lake.data.hmda.mortgages.filers.respondent_zip_code is
    'Contact office ZIP as 5 digits; 2018 zeros restored; null = 00000 placeholder';
comment on column lake.data.hmda.mortgages.filers.lar_count is
    'The filer''s own record total, a control for loans; 23 filers of 2018 differ';
comment on column lake.data.hmda.mortgages.filers.dd_effective_date is
    'March 1 after the activity year, the filing deadline; same rule as loans';
comment on column lake.data.hmda.mortgages.filers.dd_as_at_date is
    'Last-Modified of the snapshot TS file, seconds apart from the LAR file''s';
comment on column lake.data.hmda.mortgages.filers.dd_sourced_at is
    'Run that fetched the TS row; traces a filer row to its download';

-- lake.data.hmda.mortgages.loans
comment on column lake.data.hmda.mortgages.loans.loan_id is
    'The one join key: the raw row''s DuckLake rowid; not a loan number, see table';
comment on column lake.data.hmda.mortgages.loans.activity_year is
    'Year of final action, not of application; on every table to prune and replace';
comment on column lake.data.hmda.mortgages.loans.lei is
    'The filer, not the loan; joins filers on (activity_year, lei) for name, agency';
comment on column lake.data.hmda.mortgages.loans.action_taken is
    'First filter of every query: what kind of record this is and how it ended';
comment on column lake.data.hmda.mortgages.loans.purchaser_type is
    'Who bought the loan that same year; not_sold_in_year does not mean portfolio';
comment on column lake.data.hmda.mortgages.loans.preapproval_requested is
    'A fact about the request; preapproval records are the two preapproval_ actions';
comment on column lake.data.hmda.mortgages.loans.loan_type is
    'Product class: segment by it before comparing prices; conventional = residual';
comment on column lake.data.hmda.mortgages.loans.loan_purpose is
    'Product class; the cash-out split follows each lender''s own rules';
comment on column lake.data.hmda.mortgages.loans.lien_status is
    'Product class: lien position sets pricing and limits; reported, not verified';
comment on column lake.data.hmda.mortgages.loans.reverse_mortgage is
    'Decides what loan_amount_midpoint measures; null = exempt filer, product unknown';
comment on column lake.data.hmda.mortgages.loans.open_end_line_of_credit is
    'True makes the amount a credit limit, not a balance; null = exempt, unknown';
comment on column lake.data.hmda.mortgages.loans.business_or_commercial_purpose is
    'True puts the loan outside Regulation Z: no fees, rarely a spread; null = exempt';
comment on column lake.data.hmda.mortgages.loans.loan_amount_midpoint is
    'Center of a $10,000 band, not the amount; what it measures depends on the record';
comment on column lake.data.hmda.mortgages.loans.conforming_loan_limit is
    'Beside the amount it qualifies: CFPB set it from the exact amount; do not redo';
comment on column lake.data.hmda.mortgages.loans.hoepa_status is
    'A legal class of the loan, not a term; not_applicable on every non-loan';
comment on column lake.data.hmda.mortgages.loans.submission_of_application is
    'How the record reached the filer: with the next column, the channel';
comment on column lake.data.hmda.mortgages.loans.initially_payable_to_institution is
    'Other half of the channel data point; exempt on the same rows as submission';
comment on column lake.data.hmda.mortgages.loans.derived_ethnicity is
    'CFPB''s label for the record, not a person: here, while people are in applicants';
comment on column lake.data.hmda.mortgages.loans.derived_race is
    'CFPB''s record label, applicant-led; to match CFPB tables, not to count people';
comment on column lake.data.hmda.mortgages.loans.derived_sex is
    'CFPB''s record label; Joint also arises from one applicant selecting both';
comment on column lake.data.hmda.mortgages.loans.dd_effective_date is
    'March 1 after the activity year, the filing deadline; never moves';
comment on column lake.data.hmda.mortgages.loans.dd_as_at_date is
    'Last-Modified of the snapshot file; moves only if the CFPB re-posts the snapshot';
comment on column lake.data.hmda.mortgages.loans.dd_sourced_at is
    'Run that loaded the raw row; loan_id is valid for that load only';

-- lake.data.hmda.mortgages.applicants
comment on column lake.data.hmda.mortgages.applicants.loan_id is
    'Join key to loans; with applicant_role it is this table''s key';
comment on column lake.data.hmda.mortgages.applicants.activity_year is
    'On both rows of a record, so a year of people is filtered and replaced alone';
comment on column lake.data.hmda.mortgages.applicants.applicant_role is
    'Which person the row describes; filter to applicant for one row per loan';
comment on column lake.data.hmda.mortgages.applicants.ethnicities is
    'The five unordered slots as one list: test membership; subgroups do not roll up';
comment on column lake.data.hmda.mortgages.applicants.ethnicity_status is
    'Why ethnicities is empty: not provided, not applicable and free-form differ';
comment on column lake.data.hmda.mortgages.applicants.ethnicity_observed is
    'True = lender recorded ethnicity by sight or surname; null = not applicable';
comment on column lake.data.hmda.mortgages.applicants.races is
    'The five unordered slots as one list; a subgroup can appear without its parent';
comment on column lake.data.hmda.mortgages.applicants.race_status is
    'Why races is empty; no_co_applicant here means the row''s own fields disagree';
comment on column lake.data.hmda.mortgages.applicants.race_observed is
    'True = lender recorded race by sight or surname; null = not applicable';
comment on column lake.data.hmda.mortgages.applicants.sex is
    'One code per person, so one column; both is the person''s answer, not Joint';
comment on column lake.data.hmda.mortgages.applicants.sex_observed is
    'True = lender recorded sex by sight or surname; null = not applicable';
comment on column lake.data.hmda.mortgages.applicants.age_band is
    'Age at application as the public band, never a number; bands are unequal';
comment on column lake.data.hmda.mortgages.applicants.age_62_or_older is
    'Splits the 55-64 band at 62 (true from 62, despite the raw name); null = no age';
comment on column lake.data.hmda.mortgages.applicants.credit_score_model is
    'Filed per person, so here: which scoring model, never the score itself';
comment on column lake.data.hmda.mortgages.applicants.dd_effective_date is
    'March 1 after the activity year, as on the record both people belong to';
comment on column lake.data.hmda.mortgages.applicants.dd_as_at_date is
    'Snapshot file''s Last-Modified; unequal to loans'' only if built from stale raw';
comment on column lake.data.hmda.mortgages.applicants.dd_sourced_at is
    'dd-scrape run that loaded the raw row; equal to loans'', else rebuild the year';

-- lake.data.hmda.mortgages.underwriting
comment on column lake.data.hmda.mortgages.underwriting.loan_id is
    'Join key to loans, one row each: split off so loans stays narrow';
comment on column lake.data.hmda.mortgages.underwriting.activity_year is
    'Copied from loans so a year of underwriting prunes and replaces with no join';
comment on column lake.data.hmda.mortgages.underwriting.income_dollars is
    'One figure per record, maybe several people''s, so not on applicants; null = NA';
comment on column lake.data.hmda.mortgages.underwriting.debt_to_income_band is
    'The public file''s DTI, a band; 50%-60% includes 60, and 36-49 are whole points';
comment on column lake.data.hmda.mortgages.underwriting.debt_to_income_percent is
    'The truncated percent where the file gives one, 36-49 only; else read the band';
comment on column lake.data.hmda.mortgages.underwriting.combined_loan_to_value_ratio is
    'The lender''s ratio over all collateral, in percent (80 = 80%), kept as filed';
comment on column lake.data.hmda.mortgages.underwriting.combined_loan_to_value_status is
    'Why the ratio is null: not applicable to the record, or an exempt filer';
comment on column lake.data.hmda.mortgages.underwriting.aus_systems is
    'The five unranked AUS slots as one list; a system may repeat; no result public';
comment on column lake.data.hmda.mortgages.underwriting.aus_status is
    'Why aus_systems is empty: no AUS applied, or an exempt filer';
comment on column lake.data.hmda.mortgages.underwriting.denial_reasons is
    'Up to four stated reasons as one list; filled on denied records only';
comment on column lake.data.hmda.mortgages.underwriting.denial_reasons_status is
    'Why denial_reasons is empty; exempt on a non-denial does not mean denied';
comment on column lake.data.hmda.mortgages.underwriting.dd_effective_date is
    'March 1 after the activity year: the filing deadline of the record''s LAR';
comment on column lake.data.hmda.mortgages.underwriting.dd_as_at_date is
    'Last-Modified of the snapshot LAR zip; keys_in_loans holds it equal to loans''';
comment on column lake.data.hmda.mortgages.underwriting.dd_sourced_at is
    'Run that fetched the raw row, never the build''s clock; equal to loans''';

-- lake.data.hmda.mortgages.repayment_terms
comment on column lake.data.hmda.mortgages.repayment_terms.loan_id is
    'Join key to loans, one row each: the contract''s terms split off the hub';
comment on column lake.data.hmda.mortgages.repayment_terms.activity_year is
    'Copied from loans: fix it on both sides of a join so files are pruned';
comment on column lake.data.hmda.mortgages.repayment_terms.interest_rate is
    'The headline repayment term; 0 is real from 2019, above 20 is usually an error';
comment on column lake.data.hmda.mortgages.repayment_terms.interest_rate_status is
    'Why the rate is null: no rate on a denied or withdrawn file, or an exempt filer';
comment on column lake.data.hmda.mortgages.repayment_terms.rate_spread is
    'Next to the rate: APR (not published) minus the prime benchmark; can be below 0';
comment on column lake.data.hmda.mortgages.repayment_terms.rate_spread_status is
    'Why the spread is null; never reported on purchased loans or reverse mortgages';
comment on column lake.data.hmda.mortgages.repayment_terms.loan_term_months is
    'Months to maturity, not amortization; above 600 is an error or a typed code';
comment on column lake.data.hmda.mortgages.repayment_terms.loan_term_status is
    'Why the term is null: no definite term (not only reverse mortgages), or exempt';
comment on column lake.data.hmda.mortgages.repayment_terms.intro_rate_period_months is
    'Months until the rate may first change (adjustable); above 600 is a typed code';
comment on column lake.data.hmda.mortgages.repayment_terms.intro_rate_period_status is
    'not_applicable is a fixed rate; exempt is unknown, so never count it as fixed';
comment on column lake.data.hmda.mortgages.repayment_terms.prepayment_penalty_term_months is
    'Months a prepayment penalty may apply, mostly on lines; 0 is filed, not a term';
comment on column lake.data.hmda.mortgages.repayment_terms.prepayment_penalty_term_status is
    'not_applicable mixes no penalty with not covered; the two cannot be split';
comment on column lake.data.hmda.mortgages.repayment_terms.negative_amortization is
    'Contract allows the balance to grow; null = exempt, on all four flags at once';
comment on column lake.data.hmda.mortgages.repayment_terms.interest_only_payment is
    'Contract allows interest-only payments; common on lines, so split by product';
comment on column lake.data.hmda.mortgages.repayment_terms.balloon_payment is
    'Contract allows a balloon; a term of 360 with a balloon is common, read both';
comment on column lake.data.hmda.mortgages.repayment_terms.other_nonamortizing_features is
    'Residual flag for any other non-amortizing term; null = exempt filer';
comment on column lake.data.hmda.mortgages.repayment_terms.dd_effective_date is
    'March 1 after the activity year; not the closing or rate-lock date';
comment on column lake.data.hmda.mortgages.repayment_terms.dd_as_at_date is
    'Last-Modified of the snapshot LAR zip the terms were read from, as on loans';
comment on column lake.data.hmda.mortgages.repayment_terms.dd_sourced_at is
    'Run that fetched the raw row; loan_id joins only rows of that same load';

-- lake.data.hmda.mortgages.origination_fees
comment on column lake.data.hmda.mortgages.origination_fees.loan_id is
    'Join key to loans; present only for originated and purchased loans';
comment on column lake.data.hmda.mortgages.origination_fees.activity_year is
    'Copied from loans so a year of fees is filtered and replaced with no join';
comment on column lake.data.hmda.mortgages.origination_fees.total_loan_costs is
    'Borrower-paid costs from the Closing Disclosure; the usual fee total';
comment on column lake.data.hmda.mortgages.origination_fees.total_points_and_fees is
    'The total for loans without a Closing Disclosure; another law, never add the two';
comment on column lake.data.hmda.mortgages.origination_fees.fee_total_status is
    'One status for the two totals: they are one data point, exempt together';
comment on column lake.data.hmda.mortgages.origination_fees.origination_charges is
    'Borrower-paid part of the total, box A; 0 is real on piggy-back seconds';
comment on column lake.data.hmda.mortgages.origination_fees.origination_charges_status is
    'Why the charge is null; its own data point, so it can differ from the total''s';
comment on column lake.data.hmda.mortgages.origination_fees.discount_points is
    'Points paid by anyone, in dollars; 0 = the blank the FIG asks for when none';
comment on column lake.data.hmda.mortgages.origination_fees.discount_points_status is
    'Why points are null; a blank is a reported zero, not missing';
comment on column lake.data.hmda.mortgages.origination_fees.lender_credits is
    'General lender credits only, a lower bound; 0 = the blank filed when none';
comment on column lake.data.hmda.mortgages.origination_fees.lender_credits_status is
    'Why credits are null; a blank is a reported zero, not missing';
comment on column lake.data.hmda.mortgages.origination_fees.dd_effective_date is
    'March 1 after the activity year; the public file removes the closing date';
comment on column lake.data.hmda.mortgages.origination_fees.dd_as_at_date is
    'Last-Modified of the snapshot LAR zip; a re-posted file moves it and loan_id';
comment on column lake.data.hmda.mortgages.origination_fees.dd_sourced_at is
    'Run that fetched the raw row; a refetch renumbers loan_id, so rebuild all';

-- lake.data.hmda.mortgages.subject_properties
comment on column lake.data.hmda.mortgages.subject_properties.loan_id is
    'Join key to loans, one row each: the property the record identifies';
comment on column lake.data.hmda.mortgages.subject_properties.activity_year is
    'Repeated from loans; also half of the join to census_tracts';
comment on column lake.data.hmda.mortgages.subject_properties.state_code is
    'Property state as reported; null is not rural: location is optional on some';
comment on column lake.data.hmda.mortgages.subject_properties.county_code is
    '5-digit FIPS of the property; codes follow the year (CT 2024, AK 2022)';
comment on column lake.data.hmda.mortgages.subject_properties.census_tract is
    '11-digit tract as reported; joins census_tracts, within one tract_vintage only';
comment on column lake.data.hmda.mortgages.subject_properties.tract_vintage is
    'Census whose boundaries the tract code uses; the same code differs across them';
comment on column lake.data.hmda.mortgages.subject_properties.msa_md_code is
    'CFPB lookup from tract, else county; 99999 = outside any metro, null = unknown';
comment on column lake.data.hmda.mortgages.subject_properties.msa_md_median_family_income is
    'Area income of the year, same lookup as msa_md_code; never sum over loans';
comment on column lake.data.hmda.mortgages.subject_properties.construction_method is
    'Site-built or manufactured home; modular homes count as site-built';
comment on column lake.data.hmda.mortgages.subject_properties.occupancy_type is
    'Declared use of this property, not verified; investors are understated';
comment on column lake.data.hmda.mortgages.subject_properties.total_units_band is
    'Units securing the loan as published: exact to 4, bands from 5 (multifamily)';
comment on column lake.data.hmda.mortgages.subject_properties.total_units is
    'The exact count where the file gives one, 1-4 only; else read the band';
comment on column lake.data.hmda.mortgages.subject_properties.property_value_midpoint is
    'Center of a $10,000 band of the value relied on; use CLTV, not amount/value';
comment on column lake.data.hmda.mortgages.subject_properties.property_value_status is
    'Why the value is null; top_coded = about $2.1 billion or more';
comment on column lake.data.hmda.mortgages.subject_properties.manufactured_home_secured_property_type is
    'Whether land secures a manufactured home; site-built is not_applicable or exempt';
comment on column lake.data.hmda.mortgages.subject_properties.manufactured_home_land_property_interest is
    'How the borrower holds the land under a manufactured home; pairs with the above';
comment on column lake.data.hmda.mortgages.subject_properties.multifamily_affordable_units_percent is
    'Income-restricted share of units, a percent, not a count; 5+ unit dwellings only';
comment on column lake.data.hmda.mortgages.subject_properties.multifamily_affordable_units_status is
    'Why the share is null: not_applicable (under 5 units, some 5+) or exempt filer';
comment on column lake.data.hmda.mortgages.subject_properties.dd_effective_date is
    'March 1 after the activity year; not the date the property was valued';
comment on column lake.data.hmda.mortgages.subject_properties.dd_as_at_date is
    'Last-Modified of the snapshot LAR zip; one value on every row of the year';
comment on column lake.data.hmda.mortgages.subject_properties.dd_sourced_at is
    'Run that fetched the raw row; traces the property row to its download';

-- lake.data.hmda.mortgages.census_tracts
comment on column lake.data.hmda.mortgages.census_tracts.activity_year is
    'Half of the key: the appended values are those of this year''s FFIEC census file';
comment on column lake.data.hmda.mortgages.census_tracts.census_tract is
    'Half of the key and the join to subject_properties; 11-digit GEOID';
comment on column lake.data.hmda.mortgages.census_tracts.tract_vintage is
    'Census whose boundaries the code uses; never compare a code across vintages';
comment on column lake.data.hmda.mortgages.census_tracts.acs_vintage is
    'ACS behind income and housing; from 2022, population and minority: 2020 Census';
comment on column lake.data.hmda.mortgages.census_tracts.population is
    'Tract total, a constant per tract and year: here once so it is never summed';
comment on column lake.data.hmda.mortgages.census_tracts.minority_population_percent is
    'Share not non-Hispanic White alone; rounded to 2 places, raw has float noise';
comment on column lake.data.hmda.mortgages.census_tracts.tract_to_msa_income_percent is
    'Tract income relative to its area; whole percent in most years, 2 places in 2023';
comment on column lake.data.hmda.mortgages.census_tracts.owner_occupied_units is
    'Owner-occupied housing units, an ACS estimate; a per-tract constant';
comment on column lake.data.hmda.mortgages.census_tracts.one_to_four_family_homes is
    'Housing units in 1-4 family structures, an ACS estimate; units, not buildings';
comment on column lake.data.hmda.mortgages.census_tracts.median_housing_age_years is
    'Median age at the ACS end year (2015 or 2020), not at the activity year';
comment on column lake.data.hmda.mortgages.census_tracts.median_housing_age_status is
    'Why the age is null: the censoring codes differ between the two ACS vintages';
comment on column lake.data.hmda.mortgages.census_tracts.dd_effective_date is
    'March 1 after the activity year, as on the records that name the tract';
comment on column lake.data.hmda.mortgages.census_tracts.dd_as_at_date is
    'Last-Modified of the snapshot file whose records name the tract';
comment on column lake.data.hmda.mortgages.census_tracts.dd_sourced_at is
    'Run that loaded those records; equal to loans for the same year';

-- Why to use each table, laid out as a git commit message, as V21.

comment on table lake.data.hmda.mortgages.filers is
'Name the lender behind an lei and say who supervises it

One row per filer and year, from the snapshot Transmittal Sheet
Joins loans on (activity_year, lei); every loans row has its filer here
agency is the federal supervisor, not bank, credit union or nonbank
Names are typed by the filer each year: group by lei, never by name
lar_count is the filer''s own total; in 2018 it can differ from loans';

comment on table lake.data.hmda.mortgages.loans is
'Every HMDA record once: filer, kind, outcome and amount

The hub: five tables join here on loan_id, filers on (activity_year, lei)
A row is an application, loan, purchase or preapproval: filter action_taken
Snapshot filings of 2018-2025; late and corrected filings stay in raw
loan_id is the raw row''s id, not a loan number: it changes if raw reloads
Never add originated and purchased rows: one loan can be filed as both';

comment on table lake.data.hmda.mortgages.applicants is
'Ethnicity, race, sex, age band, score model of each person

One row for the applicant, a second if there is a first co-applicant
Filter applicant_role = ''applicant'' to keep one row per loan
Selections are lists: test membership, and read *_status when a list is empty
Not provided is common and not random; purchased loans are mostly not_applicable
Income is not here: it is one figure per record, in underwriting';

comment on table lake.data.hmda.mortgages.underwriting is
'Income, DTI, CLTV, underwriting systems and denial reasons

One row per record, joined to loans on loan_id
Income and both ratios are what the lender relied on, not verified facts
DTI is a band; debt_to_income_percent is filled only for 36 to 49
Purchased, withdrawn and incomplete records have no DTI or CLTV by rule
No credit score and no AUS result: the public file removes both';

comment on table lake.data.hmda.mortgages.repayment_terms is
'Rate, spread, term and payment features of each record

One row per record, joined to loans on loan_id
Each number has a _status: null is either not_applicable or exempt
Rates exist on loans and approved offers; spreads not on purchased loans
Outliers and typed sentinels are kept: bound rate and term before averaging
The four payment flags are contract terms; null means an exempt filer';

comment on table lake.data.hmda.mortgages.origination_fees is
'Closing costs, points and lender credits of each loan

One row per originated or purchased loan: other records cannot have fees
total_loan_costs and total_points_and_fees are alternatives: never add them
The two totals share fee_total_status: when reported, one of them is null
Amounts are as filed, unbounded: one 2025 total is $110 billion; use medians
A blank is 0 with status reported; trust it where total_loan_costs is set';

comment on table lake.data.hmda.mortgages.subject_properties is
'Where the property is and what kind of dwelling it is

One row per record, joined to loans on loan_id: not one row per house
Location is as the lender reported it; msa_md_ columns are the CFPB''s lookup
Tract codes are 2010 tracts to 2021, 2020 tracts after: see tract_vintage
Join census_tracts on (activity_year, census_tract) for tract context
Value and unit counts cover all collateral when a loan has several properties';

comment on table lake.data.hmda.mortgages.census_tracts is
'Population, income and housing context of a property''s tract

One row per tract and year, not per loan: join, never sum over loans
Join subject_properties on (activity_year, census_tract)
Only tracts with at least one HMDA record that year are listed
FFIEC census file: ACS 2011-2015 to 2021, then ACS 2016-2020 and Census 2020
Median housing age is censored: read median_housing_age_status first';
