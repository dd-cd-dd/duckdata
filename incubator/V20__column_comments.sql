-- Why each column exists, in the catalog where `duckdb_columns()` and every client show it. One
-- statement per column of every table the lake declares, grouped by the migration that made it.

-- lake.raw.bls.qcew.agglevel_titles (V5)
comment on column lake.raw.bls.qcew.agglevel_titles.agglvl_code is
    'Join key to agglvl_code, the column to filter on so levels are not summed twice';
comment on column lake.raw.bls.qcew.agglevel_titles.agglvl_title is
    'Says which geography and industry depth a level is, to pick the right one';
comment on column lake.raw.bls.qcew.agglevel_titles.filename is
    'Partition key, one value per table; kept so all raw tables reload the same way';
comment on column lake.raw.bls.qcew.agglevel_titles.dd_effective_date is
    'Titles have no period; taken from dd_as_at_date so lineage is never null';
comment on column lake.raw.bls.qcew.agglevel_titles.dd_as_at_date is
    'When BLS last changed the list; titles are today''s, not the data year''s';
comment on column lake.raw.bls.qcew.agglevel_titles.dd_sourced_at is
    'Start of the run that fetched the row; traces it to its cached download';

-- lake.raw.bls.qcew.annual_singlefile (V5)
comment on column lake.raw.bls.qcew.annual_singlefile.area_fips is
    'Join to area_titles; metro codes follow each year''s delineation, never recoded';
comment on column lake.raw.bls.qcew.annual_singlefile.own_code is
    'Rollups 0, 8 and 9 sit beside 1, 2, 3, 5; summing across owners double counts';
comment on column lake.raw.bls.qcew.annual_singlefile.industry_code is
    'Join to industry_titles; code length is no level guide, filter on agglvl_code';
comment on column lake.raw.bls.qcew.annual_singlefile.agglvl_code is
    'Every level shares the table; filter on one or totals count the nation 31 times';
comment on column lake.raw.bls.qcew.annual_singlefile.size_code is
    'Always 0, all sizes; kept to match the BLS layout and join size_titles';
comment on column lake.raw.bls.qcew.annual_singlefile.year is
    'Part of the row key; codes follow this year''s NAICS and metros, so trends break';
comment on column lake.raw.bls.qcew.annual_singlefile.qtr is
    'Always A; kept so annual rows stack with quarterly ones on the same key';
comment on column lake.raw.bls.qcew.annual_singlefile.disclosure_code is
    'Null means published; N rows carry 0 placeholders, filter before averaging';
comment on column lake.raw.bls.qcew.annual_singlefile.annual_avg_estabs is
    'Mean of four quarters, ties to even; real on N rows from 2004, can round to 0';
comment on column lake.raw.bls.qcew.annual_singlefile.annual_avg_emplvl is
    'Yearly jobs level; months a cell did not exist count as 0, which drags it down';
comment on column lake.raw.bls.qcew.annual_singlefile.total_annual_wages is
    'Sum of the four quarters in whole dollars; 0 when the annual cell is withheld';
comment on column lake.raw.bls.qcew.annual_singlefile.taxable_annual_wages is
    'State UI wage bases differ, so taxable wages do not compare across states';
comment on column lake.raw.bls.qcew.annual_singlefile.annual_contributions is
    'UI tax, not activity; 0 on federal rows by law, not a sign of missing data';
comment on column lake.raw.bls.qcew.annual_singlefile.annual_avg_wkly_wage is
    'Wages per job per week, not a pay rate; 0 on N rows drags unfiltered means';
comment on column lake.raw.bls.qcew.annual_singlefile.avg_annual_pay is
    'Uses unrounded employment, so it cannot be rebuilt from the published columns';
comment on column lake.raw.bls.qcew.annual_singlefile.lq_disclosure_code is
    'Null means the LQs are usable; N zeroes all lq_ but lq_annual_avg_estabs';
comment on column lake.raw.bls.qcew.annual_singlefile.lq_annual_avg_estabs is
    'Establishment concentration vs the US; real even when lq_disclosure_code is N';
comment on column lake.raw.bls.qcew.annual_singlefile.lq_annual_avg_emplvl is
    'Shows local job specialisation vs the US; a 0 is a placeholder if lq flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.lq_total_annual_wages is
    'Shows where an industry''s payroll concentrates vs the US; 0 if lq flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.lq_taxable_annual_wages is
    'State UI wage bases differ, so this LQ reflects tax law as much as activity';
comment on column lake.raw.bls.qcew.annual_singlefile.lq_annual_contributions is
    'UI tax law drives much of this LQ, not activity; 0 if the lq flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.lq_annual_avg_wkly_wage is
    'Weekly pay premium vs the US; a 0 is a placeholder if lq flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.lq_avg_annual_pay is
    'Annual pay premium vs the US, to compare pay levels; 0 if lq flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_disclosure_code is
    'Null means oty_ is usable; N on every 2001 row, which has no NAICS prior year';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_annual_avg_estabs_chg is
    'Ready-made yearly change; published even when oty_disclosure_code is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_annual_avg_estabs_pct_chg is
    'Reads 100.0 when last year was 0, so a new cell is not real 100% growth';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_annual_avg_emplvl_chg is
    'Unadjusted change of published values; NAICS breaks can fake jumps';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_annual_avg_emplvl_pct_chg is
    'Growth rate without a self-join; 0 is a placeholder when the oty flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_total_annual_wages_chg is
    'Nominal dollars, not inflation adjusted; 0 is a placeholder if oty flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_total_annual_wages_pct_chg is
    'Nominal growth; reads 100.0 when last year was 0, so screen new cells';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_taxable_annual_wages_chg is
    'Moves with state wage-base law as well as pay; 0 if the oty flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_taxable_annual_wages_pct_chg is
    'Wage-base changes move it as much as pay does; 0 if the oty flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_annual_contributions_chg is
    'Moves with UI tax law as well as payrolls; 0 if the oty flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_annual_contributions_pct_chg is
    'UI tax rates drive it as much as payrolls; 0 if the oty flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_annual_avg_wkly_wage_chg is
    'Difference of the two published wages, not recomputed; 0 if oty flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_annual_avg_wkly_wage_pct_chg is
    'Mix shifts move it as much as pay rises do; 0 is a placeholder if flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_avg_annual_pay_chg is
    'Difference of the two published pay figures, not recomputed; 0 if flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.oty_avg_annual_pay_pct_chg is
    'Mix shifts move it as much as pay rises do; 0 is a placeholder if flag is N';
comment on column lake.raw.bls.qcew.annual_singlefile.filename is
    'Partition key: one per yearly file; filter on it to prune scans by file';
comment on column lake.raw.bls.qcew.annual_singlefile.dd_effective_date is
    'When the period was meant to be out; nominal, so late releases never move it';
comment on column lake.raw.bls.qcew.annual_singlefile.dd_as_at_date is
    'Zip stamp, a week before release; bound it so backtests see no later data';
comment on column lake.raw.bls.qcew.annual_singlefile.dd_sourced_at is
    'Start of the run that fetched the row; traces it to its cached download';

-- lake.raw.bls.qcew.area_titles (V5)
comment on column lake.raw.bls.qcew.area_titles.area_fips is
    'Join key back to the data; varchar so codes like 01001 keep their leading zero';
comment on column lake.raw.bls.qcew.area_titles.area_title is
    'Readable labels; not unique, so join on area_fips, never on the title';
comment on column lake.raw.bls.qcew.area_titles.filename is
    'Partition key, one value per table; kept so all raw tables reload the same way';
comment on column lake.raw.bls.qcew.area_titles.dd_effective_date is
    'Titles have no period; taken from dd_as_at_date so lineage is never null';
comment on column lake.raw.bls.qcew.area_titles.dd_as_at_date is
    'When BLS last changed the list; titles are today''s, not the data year''s';
comment on column lake.raw.bls.qcew.area_titles.dd_sourced_at is
    'Start of the run that fetched the row; traces it to its cached download';

-- lake.raw.bls.qcew.industry_titles (V5)
comment on column lake.raw.bls.qcew.industry_titles.industry_code is
    'Join key to industry_code; varchar so hyphenated sectors like 31-33 survive';
comment on column lake.raw.bls.qcew.industry_titles.industry_title is
    'Labels for display; codes of older NAICS versions carry a NAICS12-style prefix';
comment on column lake.raw.bls.qcew.industry_titles.filename is
    'Partition key, one value per table; kept so all raw tables reload the same way';
comment on column lake.raw.bls.qcew.industry_titles.dd_effective_date is
    'Titles have no period; taken from dd_as_at_date so lineage is never null';
comment on column lake.raw.bls.qcew.industry_titles.dd_as_at_date is
    'When BLS last changed the list; titles are today''s, not the data year''s';
comment on column lake.raw.bls.qcew.industry_titles.dd_sourced_at is
    'Start of the run that fetched the row; traces it to its cached download';

-- lake.raw.bls.qcew.ownership_titles (V5)
comment on column lake.raw.bls.qcew.ownership_titles.own_code is
    'Join key to own_code in the data, where 0, 8 and 9 are rollup rows';
comment on column lake.raw.bls.qcew.ownership_titles.own_title is
    'Readable labels for reports; government is an ownership, not industry 92';
comment on column lake.raw.bls.qcew.ownership_titles.filename is
    'Partition key, one value per table; kept so all raw tables reload the same way';
comment on column lake.raw.bls.qcew.ownership_titles.dd_effective_date is
    'Titles have no period; taken from dd_as_at_date so lineage is never null';
comment on column lake.raw.bls.qcew.ownership_titles.dd_as_at_date is
    'When BLS last changed the list; titles are today''s, not the data year''s';
comment on column lake.raw.bls.qcew.ownership_titles.dd_sourced_at is
    'Start of the run that fetched the row; traces it to its cached download';

-- lake.raw.bls.qcew.qtrly_singlefile (V5)
comment on column lake.raw.bls.qcew.qtrly_singlefile.area_fips is
    'Join to area_titles; metro codes follow each year''s delineation, never recoded';
comment on column lake.raw.bls.qcew.qtrly_singlefile.own_code is
    'Rollups 0, 8 and 9 sit beside 1, 2, 3, 5; summing across owners double counts';
comment on column lake.raw.bls.qcew.qtrly_singlefile.industry_code is
    'Join to industry_titles; code length is no level guide, filter on agglvl_code';
comment on column lake.raw.bls.qcew.qtrly_singlefile.agglvl_code is
    'Every level shares the table; filter on one or totals count the nation 31 times';
comment on column lake.raw.bls.qcew.qtrly_singlefile.size_code is
    'Always 0, all sizes; kept to match the BLS layout and join size_titles';
comment on column lake.raw.bls.qcew.qtrly_singlefile.year is
    'Part of the row key; codes follow this year''s NAICS and metros, so trends break';
comment on column lake.raw.bls.qcew.qtrly_singlefile.qtr is
    'Part of the row key; the latest year holds only the quarters published so far';
comment on column lake.raw.bls.qcew.qtrly_singlefile.disclosure_code is
    'Null means published; N and - rows carry 0 placeholders, filter them out';
comment on column lake.raw.bls.qcew.qtrly_singlefile.qtrly_estabs is
    'Real even on N rows from 2004, so it sizes cells whose other measures are hidden';
comment on column lake.raw.bls.qcew.qtrly_singlefile.month1_emplvl is
    'Monthly detail inside the quarter; 0 is a placeholder when the row is withheld';
comment on column lake.raw.bls.qcew.qtrly_singlefile.month2_emplvl is
    'Q2 and Q4 month 2 are May and November, the months OEWS benchmarks to';
comment on column lake.raw.bls.qcew.qtrly_singlefile.month3_emplvl is
    'Q1 month 3 is March, the CES benchmark month; use it to reconcile with CES';
comment on column lake.raw.bls.qcew.qtrly_singlefile.total_qtrly_wages is
    'Whole nominal dollars paid in the quarter, whenever earned; 0 when withheld';
comment on column lake.raw.bls.qcew.qtrly_singlefile.taxable_qtrly_wages is
    'UI wage bases differ by state and fill through the year; not comparable';
comment on column lake.raw.bls.qcew.qtrly_singlefile.qtrly_contributions is
    'UI tax, not activity; 0 on federal and most state government rows by law';
comment on column lake.raw.bls.qcew.qtrly_singlefile.avg_wkly_wage is
    'Wages per job, not a pay rate; 0 on withheld rows drags unfiltered means down';
comment on column lake.raw.bls.qcew.qtrly_singlefile.lq_disclosure_code is
    'Null means the LQs are usable; N zeroes every lq_ column but lq_qtrly_estabs';
comment on column lake.raw.bls.qcew.qtrly_singlefile.lq_qtrly_estabs is
    'Establishment concentration vs the US; real even when lq_disclosure_code is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.lq_month1_emplvl is
    'Shows local job specialisation vs the US; a 0 is a placeholder if lq flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.lq_month2_emplvl is
    'Month 2 job concentration vs the US; a 0 is a placeholder if lq flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.lq_month3_emplvl is
    'Month 3 job concentration vs the US; a 0 is a placeholder if lq flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.lq_total_qtrly_wages is
    'Shows where an industry''s payroll concentrates vs the US; 0 if lq flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.lq_taxable_qtrly_wages is
    'State UI wage bases differ, so this LQ reflects tax law as much as activity';
comment on column lake.raw.bls.qcew.qtrly_singlefile.lq_qtrly_contributions is
    'UI tax law drives much of this LQ, not activity; 0 if the lq flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.lq_avg_wkly_wage is
    'Pay premium vs the US as a ratio of ratios, undocumented by BLS; 0 if flag N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_disclosure_code is
    'Null means oty_ is usable; N on every 2001 row, which has no NAICS prior year';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_qtrly_estabs_chg is
    'Ready-made yearly change; published even when oty_disclosure_code is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_qtrly_estabs_pct_chg is
    'Reads 100.0 when last year was 0, so a new cell is not real 100% growth';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_month1_emplvl_chg is
    'Unadjusted change of published values, not the news release''s adjusted figure';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_month1_emplvl_pct_chg is
    'Growth rate without a self-join; 0 is a placeholder when the oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_month2_emplvl_chg is
    'Saves a self-join on last year''s row; 0 is a placeholder when oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_month2_emplvl_pct_chg is
    'Reads 100.0 when last year was 0; 0 is a placeholder when oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_month3_emplvl_chg is
    'Unadjusted change of published values, not the news release''s adjusted figure';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_month3_emplvl_pct_chg is
    'Growth rate without a self-join; 0 is a placeholder when the oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_total_qtrly_wages_chg is
    'Nominal dollars, not inflation adjusted; 0 is a placeholder if oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_total_qtrly_wages_pct_chg is
    'Nominal growth; reads 100.0 when last year was 0, so screen new cells';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_taxable_qtrly_wages_chg is
    'Moves with state wage-base law as well as pay; 0 if the oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_taxable_qtrly_wages_pct_chg is
    'Wage-base changes move it as much as pay does; 0 if the oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_qtrly_contributions_chg is
    'Moves with UI tax law as well as payrolls; 0 if the oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_qtrly_contributions_pct_chg is
    'UI tax rates drive it as much as payrolls; 0 if the oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_avg_wkly_wage_chg is
    'Difference of the two published wages, not recomputed; 0 if oty flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.oty_avg_wkly_wage_pct_chg is
    'Mix shifts move it as much as pay rises do; 0 is a placeholder if flag is N';
comment on column lake.raw.bls.qcew.qtrly_singlefile.filename is
    'Partition key: one per yearly file; filter on it to prune scans by file';
comment on column lake.raw.bls.qcew.qtrly_singlefile.dd_effective_date is
    'When the period was meant to be out; nominal, so late releases never move it';
comment on column lake.raw.bls.qcew.qtrly_singlefile.dd_as_at_date is
    'Zip stamp, a week before release; bound it so backtests see no later data';
comment on column lake.raw.bls.qcew.qtrly_singlefile.dd_sourced_at is
    'Start of the run that fetched the row; traces it to its cached download';

-- lake.raw.bls.qcew.size_titles (V5)
comment on column lake.raw.bls.qcew.size_titles.size_code is
    'Join key to size_code; only 0 occurs in the data, other sizes are not fetched';
comment on column lake.raw.bls.qcew.size_titles.size_title is
    'Readable labels; the size bands are by March employment, all sizes is 0';
comment on column lake.raw.bls.qcew.size_titles.filename is
    'Partition key, one value per table; kept so all raw tables reload the same way';
comment on column lake.raw.bls.qcew.size_titles.dd_effective_date is
    'Titles have no period; taken from dd_as_at_date so lineage is never null';
comment on column lake.raw.bls.qcew.size_titles.dd_as_at_date is
    'When BLS last changed the list; titles are today''s, not the data year''s';
comment on column lake.raw.bls.qcew.size_titles.dd_sourced_at is
    'Start of the run that fetched the row; traces it to its cached download';

-- lake.raw.ffiec.hmda.lar (V6)
comment on column lake.raw.ffiec.hmda.lar.activity_year is
    'Year of final action, not filing; both products share it, so it cannot pick one';
comment on column lake.raw.ffiec.hmda.lar.lei is
    'Lender, not loan: no loan key; joins ts on it, activity_year and same product';
comment on column lake.raw.ffiec.hmda.lar.derived_msa_md is
    'Metro market for lending analysis; 99999 is non-metro, codes shift in 2021, 2024';
comment on column lake.raw.ffiec.hmda.lar.state_code is
    'Where the property is, not the lender; NA when unreported, so totals miss rows';
comment on column lake.raw.ffiec.hmda.lar.county_code is
    'Text so FIPS leading zeros survive; CT and AK codes change, map before trending';
comment on column lake.raw.ffiec.hmda.lar.census_tract is
    'Tract for fair lending maps; 2010 tracts to 2021, 2020 tracts from 2022';
comment on column lake.raw.ffiec.hmda.lar.conforming_loan_limit is
    'Shows GSE limit status that rounded loan_amount hides; U is unknown, not NC';
comment on column lake.raw.ffiec.hmda.lar.derived_loan_product_type is
    'Ready loan type by lien label to group on without mapping two code columns';
comment on column lake.raw.ffiec.hmda.lar.derived_dwelling_category is
    'Keeps multifamily and manufactured loans from skewing single family averages';
comment on column lake.raw.ffiec.hmda.lar.derived_ethnicity is
    'One CFPB ethnicity label per application for fair lending tables';
comment on column lake.raw.ffiec.hmda.lar.derived_race is
    'Fair lending race label; Joint hides minority applicants with White co-borrowers';
comment on column lake.raw.ffiec.hmda.lar.derived_sex is
    'One sex label per application; Male and Female also cover single applicants';
comment on column lake.raw.ffiec.hmda.lar.action_taken is
    'Rows are records, not loans: filter it first, 1 originations, 1-5 applications';
comment on column lake.raw.ffiec.hmda.lar.purchaser_type is
    'Same-year buyer only, so it understates sales; codes 71, 72 do not sort';
comment on column lake.raw.ffiec.hmda.lar.preapproval is
    'Isolates preapproval programme requests when comparing approval rates';
comment on column lake.raw.ffiec.hmda.lar.loan_type is
    'Splits conventional from FHA, VA, USDA loans, which price and deny differently';
comment on column lake.raw.ffiec.hmda.lar.loan_purpose is
    'Separates purchases from refis; codes 31, 32 do not sort, list them explicitly';
comment on column lake.raw.ffiec.hmda.lar.lien_status is
    'Subordinate liens are small loans; mixing them drags amounts and rates down';
comment on column lake.raw.ffiec.hmda.lar.reverse_mortgage is
    'Reverse mortgages force NA pricing, so drop them first; 1111 is an exempt filer';
comment on column lake.raw.ffiec.hmda.lar.open_end_line_of_credit is
    'Splits HELOCs from closed-end loans; not comparable across 2021 and 2022';
comment on column lake.raw.ffiec.hmda.lar.business_or_commercial_purpose is
    'Drops business-purpose loans from consumer analyses; 1111 is an exempt filer';
comment on column lake.raw.ffiec.hmda.lar.loan_amount is
    'Dollars at a 10k interval midpoint; text like 275000.0 in 2020, cast to sum';
comment on column lake.raw.ffiec.hmda.lar.combined_loan_to_value_ratio is
    'Collateral risk in percent; text holds NA, Exempt and outliers up to 1e11';
comment on column lake.raw.ffiec.hmda.lar.interest_rate is
    'Note rate in percent as filed; try_cast so NA and Exempt become null';
comment on column lake.raw.ffiec.hmda.lar.rate_spread is
    'Price over APOR in points, can be negative; the key higher-priced lending test';
comment on column lake.raw.ffiec.hmda.lar.hoepa_status is
    'Flags high-cost HOEPA loans; 3 means not applicable, not a low-cost loan';
comment on column lake.raw.ffiec.hmda.lar.total_loan_costs is
    'Closing Disclosure costs in dollars; a row has this or total_points_and_fees';
comment on column lake.raw.ffiec.hmda.lar.total_points_and_fees is
    'Fees for loans without a Closing Disclosure; NA on about 95% of rows';
comment on column lake.raw.ffiec.hmda.lar.origination_charges is
    'Borrower-paid origination fees in dollars, to compare lender pricing';
comment on column lake.raw.ffiec.hmda.lar.discount_points is
    'Rate buy-down cost in dollars; empty is a third state, distinct from NA';
comment on column lake.raw.ffiec.hmda.lar.lender_credits is
    'Credits offsetting closing costs in dollars; empty is distinct from NA, Exempt';
comment on column lake.raw.ffiec.hmda.lar.loan_term is
    'Months to maturity; separate 15 from 30 year loans before comparing rates';
comment on column lake.raw.ffiec.hmda.lar.prepayment_penalty_term is
    'Months a prepayment penalty applies, a consumer risk marker; mostly NA';
comment on column lake.raw.ffiec.hmda.lar.intro_rate_period is
    'Months before an ARM first resets; NA for fixed-rate loans';
comment on column lake.raw.ffiec.hmda.lar.negative_amortization is
    'Flags loans whose balance can grow, a product risk marker; 1111 is exempt';
comment on column lake.raw.ffiec.hmda.lar.interest_only_payment is
    'Flags interest-only loans, a payment shock risk; 1111 is an exempt filer';
comment on column lake.raw.ffiec.hmda.lar.balloon_payment is
    'Flags balloon loans, a refinance risk at maturity; 1111 is an exempt filer';
comment on column lake.raw.ffiec.hmda.lar.other_nonamortizing_features is
    'Catches non-amortizing terms the other three flags miss; 1111 is exempt';
comment on column lake.raw.ffiec.hmda.lar.property_value is
    'Dollars at a 10k interval midpoint; pair with loan_amount, cast past NA first';
comment on column lake.raw.ffiec.hmda.lar.construction_method is
    'Separates manufactured homes, whose loans price and deny very differently';
comment on column lake.raw.ffiec.hmda.lar.occupancy_type is
    'Separates owner-occupiers from second homes and investors, priced differently';
comment on column lake.raw.ffiec.hmda.lar.manufactured_home_secured_property_type is
    'Says if a manufactured home loan includes land; 3 is not manufactured';
comment on column lake.raw.ffiec.hmda.lar.manufactured_home_land_property_interest is
    'Land tenure behind manufactured home loans; 5, not applicable, on most rows';
comment on column lake.raw.ffiec.hmda.lar.total_units is
    'Exact for 1-4 only, binned text from 5-24 up; group on it, never cast it';
comment on column lake.raw.ffiec.hmda.lar.multifamily_affordable_units is
    'Percent of units income-restricted, not a count; NA under 5 units';
comment on column lake.raw.ffiec.hmda.lar.income is
    'Thousands of dollars, not dollars; may pool co-applicants, so not a wage';
comment on column lake.raw.ffiec.hmda.lar.debt_to_income_ratio is
    'Text bins mixed with whole numbers 36-49; group on it, never average it';
comment on column lake.raw.ffiec.hmda.lar.applicant_credit_score_type is
    'Model only, the score is removed; codes 11-15 appear from 2022 and 2024';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_credit_score_type is
    'Co-applicant score model, score removed; 10 means no co-applicant';
comment on column lake.raw.ffiec.hmda.lar.applicant_ethnicity_1 is
    'Ethnicity for custom groups; subcodes 11-14 do not sort, empty is free text only';
comment on column lake.raw.ffiec.hmda.lar.applicant_ethnicity_2 is
    'Further ethnicity picks for multi-ethnic counts; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.applicant_ethnicity_3 is
    'Further ethnicity picks for multi-ethnic counts; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.applicant_ethnicity_4 is
    'Further ethnicity picks for multi-ethnic counts; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.applicant_ethnicity_5 is
    'Further ethnicity picks for multi-ethnic counts; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_ethnicity_1 is
    'Co-applicant ethnicity for pair analysis; 5 means there is no co-applicant';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_ethnicity_2 is
    'Further co-applicant ethnicity picks; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_ethnicity_3 is
    'Further co-applicant ethnicity picks; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_ethnicity_4 is
    'Further co-applicant ethnicity picks; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_ethnicity_5 is
    'Further co-applicant ethnicity picks; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.applicant_ethnicity_observed is
    'Marks ethnicity set by observation, not self-report, for data quality checks';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_ethnicity_observed is
    'Marks observed co-applicant ethnicity; 4 means there is no co-applicant';
comment on column lake.raw.ffiec.hmda.lar.applicant_race_1 is
    'Race for custom groups; subcodes 21-27, 41-44 do not sort, empty is free text';
comment on column lake.raw.ffiec.hmda.lar.applicant_race_2 is
    'Further race picks for multiracial counts; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.applicant_race_3 is
    'Further race picks for multiracial counts; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.applicant_race_4 is
    'Further race picks for multiracial counts; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.applicant_race_5 is
    'Further race picks for multiracial counts; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_race_1 is
    'Co-applicant race for pair analysis; 8 means there is no co-applicant';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_race_2 is
    'Further co-applicant race picks; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_race_3 is
    'Further co-applicant race picks; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_race_4 is
    'Further co-applicant race picks; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_race_5 is
    'Further co-applicant race picks; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.applicant_race_observed is
    'Marks race set by observation, not self-report, for data quality checks';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_race_observed is
    'Marks observed co-applicant race; 4 means there is no co-applicant';
comment on column lake.raw.ffiec.hmda.lar.applicant_sex is
    'Sex for fair lending; 6 is both selected, 3 not provided, 4 not applicable';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_sex is
    'Co-applicant sex for pair analysis; 5 means there is no co-applicant';
comment on column lake.raw.ffiec.hmda.lar.applicant_sex_observed is
    'Marks sex set by observation, not self-report, for data quality checks';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_sex_observed is
    'Marks observed co-applicant sex; 4 means there is no co-applicant';
comment on column lake.raw.ffiec.hmda.lar.applicant_age is
    'Text age bins, the exact age is removed; 8888 not applicable, 9999 undocumented';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_age is
    'Co-applicant age bins; 9999 means no co-applicant, 8888 not applicable';
comment on column lake.raw.ffiec.hmda.lar.applicant_age_above_62 is
    'Only exact age hint: splits the 55-64 bin at 62 for senior lending work';
comment on column lake.raw.ffiec.hmda.lar.co_applicant_age_above_62 is
    'Splits the co-applicant 55-64 bin at 62; NA when there is no age to test';
comment on column lake.raw.ffiec.hmda.lar.submission_of_application is
    'Separates direct applications from broker and correspondent channels';
comment on column lake.raw.ffiec.hmda.lar.initially_payable_to_institution is
    'Tells loans the filer funded from those payable to a third party';
comment on column lake.raw.ffiec.hmda.lar.aus_1 is
    'Underwriting system used, result removed; 6 not applicable, 1111 exempt';
comment on column lake.raw.ffiec.hmda.lar.aus_2 is
    'Further underwriting systems used; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.aus_3 is
    'Further underwriting systems used; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.aus_4 is
    'Further underwriting systems used; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.aus_5 is
    'Further underwriting systems used; empty when the slot is unused';
comment on column lake.raw.ffiec.hmda.lar.denial_reason_1 is
    'Why denied, only for action_taken 3 and 7; 10 means not denied or not reported';
comment on column lake.raw.ffiec.hmda.lar.denial_reason_2 is
    'Further denial reasons; empty when unused, so count reasons across all slots';
comment on column lake.raw.ffiec.hmda.lar.denial_reason_3 is
    'Further denial reasons; empty when unused, so count reasons across all slots';
comment on column lake.raw.ffiec.hmda.lar.denial_reason_4 is
    'Further denial reasons; empty when unused, so count reasons across all slots';
comment on column lake.raw.ffiec.hmda.lar.tract_population is
    'Census vintage, not activity year; repeated per record, dedupe before summing';
comment on column lake.raw.ffiec.hmda.lar.tract_minority_population_percent is
    'Minority share for fair lending tract maps; 0 when the tract is unknown';
comment on column lake.raw.ffiec.hmda.lar.ffiec_msa_md_median_family_income is
    'Area income benchmark in dollars, re-estimated yearly; 0 when ungeocoded';
comment on column lake.raw.ffiec.hmda.lar.tract_to_msa_income_percentage is
    'Basis of low to upper tract income levels; a new delineation can move it';
comment on column lake.raw.ffiec.hmda.lar.tract_owner_occupied_units is
    'Denominator for lending penetration; a tract constant, dedupe before summing';
comment on column lake.raw.ffiec.hmda.lar.tract_one_to_four_family_homes is
    'Housing stock denominator for 1-4 family lending; 0 when the tract is unknown';
comment on column lake.raw.ffiec.hmda.lar.tract_median_age_of_housing_units is
    'Housing age context; 0 is an unknown tract and -1 is undocumented';
comment on column lake.raw.ffiec.hmda.lar.filename is
    'Fix it in every query: a year''s snapshot and dynamic rows coexist, double count';
comment on column lake.raw.ffiec.hmda.lar.dd_effective_date is
    'Nominal availability, March 1 after activity_year; late uploads never move it';
comment on column lake.raw.ffiec.hmda.lar.dd_as_at_date is
    'Zip upload time; bound it so backtests see no file posted after the test date';
comment on column lake.raw.ffiec.hmda.lar.dd_sourced_at is
    'Start of the fetch run that downloaded the file, to trace a row to its download';

-- lake.raw.ffiec.hmda.ts (V6)
comment on column lake.raw.ffiec.hmda.ts.activity_year is
    'Year of final action, not filing; both products share it, so it cannot pick one';
comment on column lake.raw.ffiec.hmda.ts.calendar_quarter is
    'Annual filing marker only; read the 2022 values 1, 3, 12, 1231, 2022 as 4';
comment on column lake.raw.ffiec.hmda.ts.lei is
    'Stable filer key; join lar on it plus activity_year within the same product';
comment on column lake.raw.ffiec.hmda.ts.tax_id is
    'Second filer id for matching outside HMDA; prefer lei for joins';
comment on column lake.raw.ffiec.hmda.ts.agency_code is
    'Supervisor, a coarse bank, credit union or nonbank filer type';
comment on column lake.raw.ffiec.hmda.ts.respondent_name is
    'For display: names come from GLEIF, change by year, hold odd bytes; never join';
comment on column lake.raw.ffiec.hmda.ts.respondent_state is
    'Filer''s address, not where it lends; use lar geography for lending markets';
comment on column lake.raw.ffiec.hmda.ts.respondent_city is
    'Free-text filer city for display; says nothing about where it lends';
comment on column lake.raw.ffiec.hmda.ts.respondent_zip_code is
    'Text so leading zeros survive; some are ZIP+4, cut to 5 before geo joins';
comment on column lake.raw.ffiec.hmda.ts.lar_count is
    'Filer size in records, not loans; sums to lar rows except 2018, 2019 dynamic';
comment on column lake.raw.ffiec.hmda.ts.filename is
    'Fix it in every query: a year''s snapshot and dynamic rows coexist, double count';
comment on column lake.raw.ffiec.hmda.ts.dd_effective_date is
    'Nominal availability, March 1 after activity_year; late uploads never move it';
comment on column lake.raw.ffiec.hmda.ts.dd_as_at_date is
    'Zip upload time; bound it so backtests see no file posted after the test date';
comment on column lake.raw.ffiec.hmda.ts.dd_sourced_at is
    'Start of the fetch run that downloaded the file, to trace a row to its download';

-- lake.data.bls.oews.metro (V10)
comment on column lake.data.bls.oews.metro.year is
    'May reference of a 3-year pooled sample; BLS warns against time-series use';
comment on column lake.data.bls.oews.metro.methodology_code is
    'Compare years only within one code: SOC, NAICS, estimator or wage ceiling shift';
comment on column lake.data.bls.oews.metro.area_vintage is
    'Area codes are comparable only within one vintage; fix it before comparing years';
comment on column lake.data.bls.oews.metro.metro_code is
    'CBSA join key; pre-2024 New England NECTA codes match no later CBSA code';
comment on column lake.data.bls.oews.metro.metro_name is
    'Readable label; a cross-state metro''s states are the codes after its comma';
comment on column lake.data.bls.oews.metro.occupation_code is
    'Filter and join on this, not the title; SOC and O*NET of the matching vintage';
comment on column lake.data.bls.oews.metro.occupation_name is
    'That year''s own title, never crosswalked; filter on the code, not on this';
comment on column lake.data.bls.oews.metro.occupation_group is
    'Levels nest and totals are rows: fix one level before summing employment';
comment on column lake.data.bls.oews.metro.employment is
    'Wage jobs, not people, self-employed excluded; null is unreleased, never zero';
comment on column lake.data.bls.oews.metro.employment_rse_pct is
    'Weigh or drop noisy estimates; a 90% interval is about +/-1.6 x this percent';
comment on column lake.data.bls.oews.metro.employment_per_1000_jobs is
    'Compares how common a job is across areas of very different size';
comment on column lake.data.bls.oews.metro.location_quotient is
    'Above 1 means more concentrated here than nationally: a specialisation test';
comment on column lake.data.bls.oews.metro.hourly_mean_wage is
    'Straight-time pay, no overtime or benefits; null if annual-only or top-coded';
comment on column lake.data.bls.oews.metro.hourly_p10_wage is
    'Low-end pay; null for annual-only jobs such as teachers, not for zero pay';
comment on column lake.data.bls.oews.metro.hourly_p25_wage is
    'Lower-quartile pay; null for annual-only jobs or when BLS withheld wages';
comment on column lake.data.bls.oews.metro.hourly_median_wage is
    'Headline pay, robust to the top-coded tail; null for annual-only jobs';
comment on column lake.data.bls.oews.metro.hourly_p75_wage is
    'Upper-quartile pay; may be null at or above the year''s top-code ceiling';
comment on column lake.data.bls.oews.metro.hourly_p90_wage is
    'Most often top-coded: a null may mean very high pay, check the flag';
comment on column lake.data.bls.oews.metro.annual_mean_wage is
    'Hourly x 2,080, so not actual earnings of part-timers; else reported salary';
comment on column lake.data.bls.oews.metro.annual_p10_wage is
    'Hourly x 2,080 for most jobs; null for hourly-only jobs such as actors';
comment on column lake.data.bls.oews.metro.annual_p25_wage is
    'Same 2,080-hour rule; rounded to $10, so small gaps to hourly are rounding';
comment on column lake.data.bls.oews.metro.annual_median_wage is
    'Headline salary; teachers and pilots have this but no hourly median';
comment on column lake.data.bls.oews.metro.annual_p75_wage is
    'May be null at or above the year''s annual ceiling; see the top-coded flag';
comment on column lake.data.bls.oews.metro.annual_p90_wage is
    'Most often top-coded: a null may mean very high pay, not missing pay';
comment on column lake.data.bls.oews.metro.mean_wage_rse_pct is
    'Precision of both means only, none exists for percentiles; -100s are null';
comment on column lake.data.bls.oews.metro.hourly_wages_top_coded is
    'True means a null hourly wage is above the ceiling: rank it high, not missing';
comment on column lake.data.bls.oews.metro.annual_wages_top_coded is
    'Separate from hourly: annual-only jobs can be top-coded in annual cells only';
comment on column lake.data.bls.oews.metro.dd_effective_date is
    'Nominal release (April 1 after year): align to it, not to the May reference';
comment on column lake.data.bls.oews.metro.dd_as_at_date is
    'Workbook''s last repost, late not early; bound it so backtests see no later data';
comment on column lake.data.bls.oews.metro.dd_sourced_at is
    'Start of the fetch run that downloaded it; traces a row back to its scrape';

-- lake.data.bls.oews.metro_division (V10)
comment on column lake.data.bls.oews.metro_division.year is
    'May reference of a 3-year pooled sample; BLS warns against time-series use';
comment on column lake.data.bls.oews.metro_division.methodology_code is
    'Compare years only within one code: SOC, NAICS, estimator or wage ceiling shift';
comment on column lake.data.bls.oews.metro_division.area_vintage is
    'Area codes are comparable only within one vintage; fix it before comparing years';
comment on column lake.data.bls.oews.metro_division.division_code is
    'Each division lies inside a metro: never add this table to metro';
comment on column lake.data.bls.oews.metro_division.division_name is
    'Readable label; filter and join on division_code instead';
comment on column lake.data.bls.oews.metro_division.occupation_code is
    'Filter and join on this, not the title; SOC and O*NET of the matching vintage';
comment on column lake.data.bls.oews.metro_division.occupation_name is
    'That year''s own title, never crosswalked; filter on the code, not on this';
comment on column lake.data.bls.oews.metro_division.occupation_group is
    'Levels nest and totals are rows: fix one level before summing employment';
comment on column lake.data.bls.oews.metro_division.employment is
    'Wage jobs, not people, self-employed excluded; null is unreleased, never zero';
comment on column lake.data.bls.oews.metro_division.employment_rse_pct is
    'Weigh or drop noisy estimates; a 90% interval is about +/-1.6 x this percent';
comment on column lake.data.bls.oews.metro_division.employment_per_1000_jobs is
    'Compares how common a job is across areas of very different size';
comment on column lake.data.bls.oews.metro_division.location_quotient is
    'Above 1 means more concentrated here than nationally: a specialisation test';
comment on column lake.data.bls.oews.metro_division.hourly_mean_wage is
    'Straight-time pay, no overtime or benefits; null if annual-only or top-coded';
comment on column lake.data.bls.oews.metro_division.hourly_p10_wage is
    'Low-end pay; null for annual-only jobs such as teachers, not for zero pay';
comment on column lake.data.bls.oews.metro_division.hourly_p25_wage is
    'Lower-quartile pay; null for annual-only jobs or when BLS withheld wages';
comment on column lake.data.bls.oews.metro_division.hourly_median_wage is
    'Headline pay, robust to the top-coded tail; null for annual-only jobs';
comment on column lake.data.bls.oews.metro_division.hourly_p75_wage is
    'Upper-quartile pay; may be null at or above the year''s top-code ceiling';
comment on column lake.data.bls.oews.metro_division.hourly_p90_wage is
    'Most often top-coded: a null may mean very high pay, check the flag';
comment on column lake.data.bls.oews.metro_division.annual_mean_wage is
    'Hourly x 2,080, so not actual earnings of part-timers; else reported salary';
comment on column lake.data.bls.oews.metro_division.annual_p10_wage is
    'Hourly x 2,080 for most jobs; null for hourly-only jobs such as actors';
comment on column lake.data.bls.oews.metro_division.annual_p25_wage is
    'Same 2,080-hour rule; rounded to $10, so small gaps to hourly are rounding';
comment on column lake.data.bls.oews.metro_division.annual_median_wage is
    'Headline salary; teachers and pilots have this but no hourly median';
comment on column lake.data.bls.oews.metro_division.annual_p75_wage is
    'May be null at or above the year''s annual ceiling; see the top-coded flag';
comment on column lake.data.bls.oews.metro_division.annual_p90_wage is
    'Most often top-coded: a null may mean very high pay, not missing pay';
comment on column lake.data.bls.oews.metro_division.mean_wage_rse_pct is
    'Precision of both means only, none exists for percentiles; -100s are null';
comment on column lake.data.bls.oews.metro_division.hourly_wages_top_coded is
    'True means a null hourly wage is above the ceiling: rank it high, not missing';
comment on column lake.data.bls.oews.metro_division.annual_wages_top_coded is
    'Separate from hourly: annual-only jobs can be top-coded in annual cells only';
comment on column lake.data.bls.oews.metro_division.dd_effective_date is
    'Nominal release (April 1 after year): align to it, not to the May reference';
comment on column lake.data.bls.oews.metro_division.dd_as_at_date is
    'Workbook''s last repost, late not early; bound it so backtests see no later data';
comment on column lake.data.bls.oews.metro_division.dd_sourced_at is
    'Start of the fetch run that downloaded it; traces a row back to its scrape';

-- lake.data.bls.oews.national_industry (V10)
comment on column lake.data.bls.oews.national_industry.year is
    'May reference of a 3-year pooled sample; BLS warns against time-series use';
comment on column lake.data.bls.oews.national_industry.methodology_code is
    'Compare years only within one code: SOC, NAICS, estimator or wage ceiling shift';
comment on column lake.data.bls.oews.national_industry.naics_code is
    'Kept as BLS writes it: ranges and letters (31-33, 3250A1) would break casts';
comment on column lake.data.bls.oews.national_industry.industry_name is
    'That year''s title, wording drifts across years: filter on naics_code instead';
comment on column lake.data.bls.oews.national_industry.industry_level is
    'Industries nest: fix one level before summing or jobs count several times';
comment on column lake.data.bls.oews.national_industry.sector_code is
    'Rolls any industry up to its sector without parsing irregular NAICS codes';
comment on column lake.data.bls.oews.national_industry.sector_name is
    'Readable sector label for rollups; group on sector_code, it is stable';
comment on column lake.data.bls.oews.national_industry.occupation_code is
    'Filter and join on this, not the title; SOC and O*NET of the matching vintage';
comment on column lake.data.bls.oews.national_industry.occupation_name is
    'That year''s own title, never crosswalked; filter on the code, not on this';
comment on column lake.data.bls.oews.national_industry.occupation_group is
    'Levels nest and totals are rows: fix one level before summing employment';
comment on column lake.data.bls.oews.national_industry.employment is
    'Wage jobs, no self-employed; 99999 on some 2011-13 rows is a placeholder, drop';
comment on column lake.data.bls.oews.national_industry.employment_rse_pct is
    'Weigh or drop noisy estimates; a 90% interval is about +/-1.6 x this percent';
comment on column lake.data.bls.oews.national_industry.pct_of_industry_employment is
    'Staffing mix: the occupation''s share of the industry''s jobs, already percent';
comment on column lake.data.bls.oews.national_industry.hourly_mean_wage is
    'Straight-time pay, no overtime or benefits; null if annual-only or top-coded';
comment on column lake.data.bls.oews.national_industry.hourly_p10_wage is
    'Low-end pay; null for annual-only jobs such as teachers, not for zero pay';
comment on column lake.data.bls.oews.national_industry.hourly_p25_wage is
    'Lower-quartile pay; null for annual-only jobs or when BLS withheld wages';
comment on column lake.data.bls.oews.national_industry.hourly_median_wage is
    'Headline pay, robust to the top-coded tail; null for annual-only jobs';
comment on column lake.data.bls.oews.national_industry.hourly_p75_wage is
    'Upper-quartile pay; may be null at or above the year''s top-code ceiling';
comment on column lake.data.bls.oews.national_industry.hourly_p90_wage is
    'Most often top-coded: a null may mean very high pay, check the flag';
comment on column lake.data.bls.oews.national_industry.annual_mean_wage is
    'Hourly x 2,080, so not actual earnings of part-timers; else reported salary';
comment on column lake.data.bls.oews.national_industry.annual_p10_wage is
    'Hourly x 2,080 for most jobs; null for hourly-only jobs such as actors';
comment on column lake.data.bls.oews.national_industry.annual_p25_wage is
    'Same 2,080-hour rule; rounded to $10, so small gaps to hourly are rounding';
comment on column lake.data.bls.oews.national_industry.annual_median_wage is
    'Headline salary; teachers and pilots have this but no hourly median';
comment on column lake.data.bls.oews.national_industry.annual_p75_wage is
    'May be null at or above the year''s annual ceiling; see the top-coded flag';
comment on column lake.data.bls.oews.national_industry.annual_p90_wage is
    'Most often top-coded: a null may mean very high pay, not missing pay';
comment on column lake.data.bls.oews.national_industry.mean_wage_rse_pct is
    'Precision of both means only, none exists for percentiles; -100s are null';
comment on column lake.data.bls.oews.national_industry.hourly_wages_top_coded is
    'True means a null hourly wage is above the ceiling: rank it high, not missing';
comment on column lake.data.bls.oews.national_industry.annual_wages_top_coded is
    'Separate from hourly: annual-only jobs can be top-coded in annual cells only';
comment on column lake.data.bls.oews.national_industry.dd_effective_date is
    'Nominal release (April 1 after year): align to it, not to the May reference';
comment on column lake.data.bls.oews.national_industry.dd_as_at_date is
    'Workbook''s last repost, late not early; bound it so backtests see no later data';
comment on column lake.data.bls.oews.national_industry.dd_sourced_at is
    'Start of the fetch run that downloaded it; traces a row back to its scrape';

-- lake.data.bls.oews.national_occupation (V10)
comment on column lake.data.bls.oews.national_occupation.year is
    'May reference of a 3-year pooled sample; BLS warns against time-series use';
comment on column lake.data.bls.oews.national_occupation.methodology_code is
    'Compare years only within one code: SOC, NAICS, estimator or wage ceiling shift';
comment on column lake.data.bls.oews.national_occupation.occupation_code is
    'Filter and join on this, not the title; SOC and O*NET of the matching vintage';
comment on column lake.data.bls.oews.national_occupation.occupation_name is
    'That year''s own title, never crosswalked; filter on the code, not on this';
comment on column lake.data.bls.oews.national_occupation.occupation_group is
    'Levels nest and totals are rows: fix one level before summing employment';
comment on column lake.data.bls.oews.national_occupation.employment is
    'Wage jobs, no self-employed; 99999 on some 2011-13 rows is a placeholder, drop';
comment on column lake.data.bls.oews.national_occupation.employment_rse_pct is
    'Weigh or drop noisy estimates; a 90% interval is about +/-1.6 x this percent';
comment on column lake.data.bls.oews.national_occupation.hourly_mean_wage is
    'Straight-time pay, no overtime or benefits; null if annual-only or top-coded';
comment on column lake.data.bls.oews.national_occupation.hourly_p10_wage is
    'Low-end pay; null for annual-only jobs such as teachers, not for zero pay';
comment on column lake.data.bls.oews.national_occupation.hourly_p25_wage is
    'Lower-quartile pay; null for annual-only jobs or when BLS withheld wages';
comment on column lake.data.bls.oews.national_occupation.hourly_median_wage is
    'Headline pay, robust to the top-coded tail; null for annual-only jobs';
comment on column lake.data.bls.oews.national_occupation.hourly_p75_wage is
    'Upper-quartile pay; may be null at or above the year''s top-code ceiling';
comment on column lake.data.bls.oews.national_occupation.hourly_p90_wage is
    'Most often top-coded: a null may mean very high pay, check the flag';
comment on column lake.data.bls.oews.national_occupation.annual_mean_wage is
    'Hourly x 2,080, so not actual earnings of part-timers; else reported salary';
comment on column lake.data.bls.oews.national_occupation.annual_p10_wage is
    'Hourly x 2,080 for most jobs; null for hourly-only jobs such as actors';
comment on column lake.data.bls.oews.national_occupation.annual_p25_wage is
    'Same 2,080-hour rule; rounded to $10, so small gaps to hourly are rounding';
comment on column lake.data.bls.oews.national_occupation.annual_median_wage is
    'Headline salary; teachers and pilots have this but no hourly median';
comment on column lake.data.bls.oews.national_occupation.annual_p75_wage is
    'May be null at or above the year''s annual ceiling; see the top-coded flag';
comment on column lake.data.bls.oews.national_occupation.annual_p90_wage is
    'Most often top-coded: a null may mean very high pay, not missing pay';
comment on column lake.data.bls.oews.national_occupation.mean_wage_rse_pct is
    'Precision of both means only, none exists for percentiles; -100s are null';
comment on column lake.data.bls.oews.national_occupation.hourly_wages_top_coded is
    'True means a null hourly wage is above the ceiling: rank it high, not missing';
comment on column lake.data.bls.oews.national_occupation.annual_wages_top_coded is
    'Separate from hourly: annual-only jobs can be top-coded in annual cells only';
comment on column lake.data.bls.oews.national_occupation.dd_effective_date is
    'Nominal release (April 1 after year): align to it, not to the May reference';
comment on column lake.data.bls.oews.national_occupation.dd_as_at_date is
    'Workbook''s last repost, late not early; bound it so backtests see no later data';
comment on column lake.data.bls.oews.national_occupation.dd_sourced_at is
    'Start of the fetch run that downloaded it; traces a row back to its scrape';

-- lake.data.bls.oews.national_ownership (V10)
comment on column lake.data.bls.oews.national_ownership.year is
    'May reference of a 3-year pooled sample; BLS warns against time-series use';
comment on column lake.data.bls.oews.national_ownership.methodology_code is
    'Compare years only within one code: SOC, NAICS, estimator or wage ceiling shift';
comment on column lake.data.bls.oews.national_ownership.naics_code is
    '611xxx and 622xxx lie inside 000000 and each other: fix one before summing';
comment on column lake.data.bls.oews.national_ownership.industry_name is
    'Never names an owner, so one label groups every ownership slice';
comment on column lake.data.bls.oews.national_ownership.ownership is
    'government is federal + state + local: never add it to them, it double counts';
comment on column lake.data.bls.oews.national_ownership.occupation_code is
    'Filter and join on this, not the title; SOC and O*NET of the matching vintage';
comment on column lake.data.bls.oews.national_ownership.occupation_name is
    'That year''s own title, never crosswalked; filter on the code, not on this';
comment on column lake.data.bls.oews.national_ownership.occupation_group is
    'Levels nest and totals are rows: fix one level before summing employment';
comment on column lake.data.bls.oews.national_ownership.employment is
    'Wage jobs, no self-employed; 99999 on some 2011-13 rows is a placeholder, drop';
comment on column lake.data.bls.oews.national_ownership.employment_rse_pct is
    'Weigh or drop noisy estimates; a 90% interval is about +/-1.6 x this percent';
comment on column lake.data.bls.oews.national_ownership.pct_of_industry_employment is
    'Share of the owner''s jobs in the industry; null on most 000000 rows';
comment on column lake.data.bls.oews.national_ownership.hourly_mean_wage is
    'Straight-time pay, no overtime or benefits; null if annual-only or top-coded';
comment on column lake.data.bls.oews.national_ownership.hourly_p10_wage is
    'Low-end pay; null for annual-only jobs such as teachers, not for zero pay';
comment on column lake.data.bls.oews.national_ownership.hourly_p25_wage is
    'Lower-quartile pay; null for annual-only jobs or when BLS withheld wages';
comment on column lake.data.bls.oews.national_ownership.hourly_median_wage is
    'Headline pay, robust to the top-coded tail; null for annual-only jobs';
comment on column lake.data.bls.oews.national_ownership.hourly_p75_wage is
    'Upper-quartile pay; may be null at or above the year''s top-code ceiling';
comment on column lake.data.bls.oews.national_ownership.hourly_p90_wage is
    'Most often top-coded: a null may mean very high pay, check the flag';
comment on column lake.data.bls.oews.national_ownership.annual_mean_wage is
    'Hourly x 2,080, so not actual earnings of part-timers; else reported salary';
comment on column lake.data.bls.oews.national_ownership.annual_p10_wage is
    'Hourly x 2,080 for most jobs; null for hourly-only jobs such as actors';
comment on column lake.data.bls.oews.national_ownership.annual_p25_wage is
    'Same 2,080-hour rule; rounded to $10, so small gaps to hourly are rounding';
comment on column lake.data.bls.oews.national_ownership.annual_median_wage is
    'Headline salary; teachers and pilots have this but no hourly median';
comment on column lake.data.bls.oews.national_ownership.annual_p75_wage is
    'May be null at or above the year''s annual ceiling; see the top-coded flag';
comment on column lake.data.bls.oews.national_ownership.annual_p90_wage is
    'Most often top-coded: a null may mean very high pay, not missing pay';
comment on column lake.data.bls.oews.national_ownership.mean_wage_rse_pct is
    'Precision of both means only, none exists for percentiles; -100s are null';
comment on column lake.data.bls.oews.national_ownership.hourly_wages_top_coded is
    'True means a null hourly wage is above the ceiling: rank it high, not missing';
comment on column lake.data.bls.oews.national_ownership.annual_wages_top_coded is
    'Separate from hourly: annual-only jobs can be top-coded in annual cells only';
comment on column lake.data.bls.oews.national_ownership.dd_effective_date is
    'Nominal release (April 1 after year): align to it, not to the May reference';
comment on column lake.data.bls.oews.national_ownership.dd_as_at_date is
    'Workbook''s last repost, late not early; bound it so backtests see no later data';
comment on column lake.data.bls.oews.national_ownership.dd_sourced_at is
    'Start of the fetch run that downloaded it; traces a row back to its scrape';

-- lake.data.bls.oews.nonmetro (V10)
comment on column lake.data.bls.oews.nonmetro.year is
    'May reference of a 3-year pooled sample; BLS warns against time-series use';
comment on column lake.data.bls.oews.nonmetro.methodology_code is
    'Compare years only within one code: SOC, NAICS, estimator or wage ceiling shift';
comment on column lake.data.bls.oews.nonmetro.area_vintage is
    'Area codes are comparable only within one vintage; fix it before comparing years';
comment on column lake.data.bls.oews.nonmetro.nonmetro_code is
    'OEWS-only grouping: stable only within area_vintage, joins nothing outside';
comment on column lake.data.bls.oews.nonmetro.nonmetro_name is
    'Readable label; filter on nonmetro_code, and only within one area_vintage';
comment on column lake.data.bls.oews.nonmetro.state_fips is
    'Rolls a nonmetro area up to its state: joins state.state_fips';
comment on column lake.data.bls.oews.nonmetro.occupation_code is
    'Filter and join on this, not the title; SOC and O*NET of the matching vintage';
comment on column lake.data.bls.oews.nonmetro.occupation_name is
    'That year''s own title, never crosswalked; filter on the code, not on this';
comment on column lake.data.bls.oews.nonmetro.occupation_group is
    'Levels nest and totals are rows: fix one level before summing employment';
comment on column lake.data.bls.oews.nonmetro.employment is
    'Wage jobs, not people, self-employed excluded; null is unreleased, never zero';
comment on column lake.data.bls.oews.nonmetro.employment_rse_pct is
    'Weigh or drop noisy estimates; a 90% interval is about +/-1.6 x this percent';
comment on column lake.data.bls.oews.nonmetro.employment_per_1000_jobs is
    'Compares how common a job is across areas of very different size';
comment on column lake.data.bls.oews.nonmetro.location_quotient is
    'Above 1 means more concentrated here than nationally: a specialisation test';
comment on column lake.data.bls.oews.nonmetro.hourly_mean_wage is
    'Straight-time pay, no overtime or benefits; null if annual-only or top-coded';
comment on column lake.data.bls.oews.nonmetro.hourly_p10_wage is
    'Low-end pay; null for annual-only jobs such as teachers, not for zero pay';
comment on column lake.data.bls.oews.nonmetro.hourly_p25_wage is
    'Lower-quartile pay; null for annual-only jobs or when BLS withheld wages';
comment on column lake.data.bls.oews.nonmetro.hourly_median_wage is
    'Headline pay, robust to the top-coded tail; null for annual-only jobs';
comment on column lake.data.bls.oews.nonmetro.hourly_p75_wage is
    'Upper-quartile pay; may be null at or above the year''s top-code ceiling';
comment on column lake.data.bls.oews.nonmetro.hourly_p90_wage is
    'Most often top-coded: a null may mean very high pay, check the flag';
comment on column lake.data.bls.oews.nonmetro.annual_mean_wage is
    'Hourly x 2,080, so not actual earnings of part-timers; else reported salary';
comment on column lake.data.bls.oews.nonmetro.annual_p10_wage is
    'Hourly x 2,080 for most jobs; null for hourly-only jobs such as actors';
comment on column lake.data.bls.oews.nonmetro.annual_p25_wage is
    'Same 2,080-hour rule; rounded to $10, so small gaps to hourly are rounding';
comment on column lake.data.bls.oews.nonmetro.annual_median_wage is
    'Headline salary; teachers and pilots have this but no hourly median';
comment on column lake.data.bls.oews.nonmetro.annual_p75_wage is
    'May be null at or above the year''s annual ceiling; see the top-coded flag';
comment on column lake.data.bls.oews.nonmetro.annual_p90_wage is
    'Most often top-coded: a null may mean very high pay, not missing pay';
comment on column lake.data.bls.oews.nonmetro.mean_wage_rse_pct is
    'Precision of both means only, none exists for percentiles; -100s are null';
comment on column lake.data.bls.oews.nonmetro.hourly_wages_top_coded is
    'True means a null hourly wage is above the ceiling: rank it high, not missing';
comment on column lake.data.bls.oews.nonmetro.annual_wages_top_coded is
    'Separate from hourly: annual-only jobs can be top-coded in annual cells only';
comment on column lake.data.bls.oews.nonmetro.dd_effective_date is
    'Nominal release (April 1 after year): align to it, not to the May reference';
comment on column lake.data.bls.oews.nonmetro.dd_as_at_date is
    'Workbook''s last repost, late not early; bound it so backtests see no later data';
comment on column lake.data.bls.oews.nonmetro.dd_sourced_at is
    'Start of the fetch run that downloaded it; traces a row back to its scrape';

-- lake.data.bls.oews.series (V10)
comment on column lake.data.bls.oews.series.series_id is
    'BLS''s own key: lets a value be checked against BLS''s published series';
comment on column lake.data.bls.oews.series.year is
    'Holds one release only; for a history use the yearly workbook tables';
comment on column lake.data.bls.oews.series.methodology_code is
    'Always the latest code: matches only the same year''s workbook rows like for like';
comment on column lake.data.bls.oews.series.area_type is
    'Every geography shares the table: filter one or totals double count';
comment on column lake.data.bls.oews.series.area_code is
    'BLS 7-char code; joins state_fips+00000, 00+metro_code or nonmetro_code as is';
comment on column lake.data.bls.oews.series.area_name is
    'BLS label (National, not U.S.): join on area_code, not on this';
comment on column lake.data.bls.oews.series.industry_code is
    'BLS code with ownership folded in; use naics_code to join the workbooks';
comment on column lake.data.bls.oews.series.industry_name is
    'BLS label that names the owner: do not group by it across ownerships';
comment on column lake.data.bls.oews.series.naics_code is
    'Workbook-style industry code: joins series to the workbook tables';
comment on column lake.data.bls.oews.series.ownership is
    'all is the whole industry: filter one value or owner slices double count';
comment on column lake.data.bls.oews.series.occupation_code is
    'Filter and join on this, not the title; SOC and O*NET of the matching vintage';
comment on column lake.data.bls.oews.series.occupation_name is
    'BLS series label, differs from the workbook title on 2 codes: join on the code';
comment on column lake.data.bls.oews.series.measure is
    'One row per measure: filter it before aggregating or units mix';
comment on column lake.data.bls.oews.series.value is
    'Unit set by measure; null exactly when value_status is not published';
comment on column lake.data.bls.oews.series.value_status is
    'Says why value is null: top_coded is very high pay, not missing data';
comment on column lake.data.bls.oews.series.dd_effective_date is
    'Nominal release (April 1 after year): align to it, not to the May reference';
comment on column lake.data.bls.oews.series.dd_as_at_date is
    'When oe.data.1.AllData was last posted; bound it so backtests see no later data';
comment on column lake.data.bls.oews.series.dd_sourced_at is
    'Start of the fetch run that downloaded it; traces a row back to its scrape';

-- lake.data.bls.oews.state (V10)
comment on column lake.data.bls.oews.state.year is
    'May reference of a 3-year pooled sample; BLS warns against time-series use';
comment on column lake.data.bls.oews.state.methodology_code is
    'Compare years only within one code: SOC, NAICS, estimator or wage ceiling shift';
comment on column lake.data.bls.oews.state.state_fips is
    'FIPS join key, varchar so leading zeros survive; 60+ are not in national totals';
comment on column lake.data.bls.oews.state.state_name is
    'Readable label; join and filter on state_fips, which is stable';
comment on column lake.data.bls.oews.state.occupation_code is
    'Filter and join on this, not the title; SOC and O*NET of the matching vintage';
comment on column lake.data.bls.oews.state.occupation_name is
    'That year''s own title, never crosswalked; filter on the code, not on this';
comment on column lake.data.bls.oews.state.occupation_group is
    'Levels nest and totals are rows: fix one level before summing employment';
comment on column lake.data.bls.oews.state.employment is
    'Wage jobs, not people, self-employed excluded; null is unreleased, never zero';
comment on column lake.data.bls.oews.state.employment_rse_pct is
    'Weigh or drop noisy estimates; a 90% interval is about +/-1.6 x this percent';
comment on column lake.data.bls.oews.state.employment_per_1000_jobs is
    'Compares how common a job is across areas of very different size';
comment on column lake.data.bls.oews.state.location_quotient is
    'Above 1 means more concentrated here than nationally: a specialisation test';
comment on column lake.data.bls.oews.state.hourly_mean_wage is
    'Straight-time pay, no overtime or benefits; null if annual-only or top-coded';
comment on column lake.data.bls.oews.state.hourly_p10_wage is
    'Low-end pay; null for annual-only jobs such as teachers, not for zero pay';
comment on column lake.data.bls.oews.state.hourly_p25_wage is
    'Lower-quartile pay; null for annual-only jobs or when BLS withheld wages';
comment on column lake.data.bls.oews.state.hourly_median_wage is
    'Headline pay, robust to the top-coded tail; null for annual-only jobs';
comment on column lake.data.bls.oews.state.hourly_p75_wage is
    'Upper-quartile pay; may be null at or above the year''s top-code ceiling';
comment on column lake.data.bls.oews.state.hourly_p90_wage is
    'Most often top-coded: a null may mean very high pay, check the flag';
comment on column lake.data.bls.oews.state.annual_mean_wage is
    'Hourly x 2,080, so not actual earnings of part-timers; else reported salary';
comment on column lake.data.bls.oews.state.annual_p10_wage is
    'Hourly x 2,080 for most jobs; null for hourly-only jobs such as actors';
comment on column lake.data.bls.oews.state.annual_p25_wage is
    'Same 2,080-hour rule; rounded to $10, so small gaps to hourly are rounding';
comment on column lake.data.bls.oews.state.annual_median_wage is
    'Headline salary; teachers and pilots have this but no hourly median';
comment on column lake.data.bls.oews.state.annual_p75_wage is
    'May be null at or above the year''s annual ceiling; see the top-coded flag';
comment on column lake.data.bls.oews.state.annual_p90_wage is
    'Most often top-coded: a null may mean very high pay, not missing pay';
comment on column lake.data.bls.oews.state.mean_wage_rse_pct is
    'Precision of both means only, none exists for percentiles; -100s are null';
comment on column lake.data.bls.oews.state.hourly_wages_top_coded is
    'True means a null hourly wage is above the ceiling: rank it high, not missing';
comment on column lake.data.bls.oews.state.annual_wages_top_coded is
    'Separate from hourly: annual-only jobs can be top-coded in annual cells only';
comment on column lake.data.bls.oews.state.dd_effective_date is
    'Nominal release (April 1 after year): align to it, not to the May reference';
comment on column lake.data.bls.oews.state.dd_as_at_date is
    'Workbook''s last repost, late not early; bound it so backtests see no later data';
comment on column lake.data.bls.oews.state.dd_sourced_at is
    'Start of the fetch run that downloaded it; traces a row back to its scrape';

-- lake.data.bls.ces.annual (V12)
comment on column lake.data.bls.ces.annual.year is
    'Key with industry_code; a year has no row until the January release';
comment on column lake.data.bls.ces.annual.industry_code is
    'CES key, not NAICS or QCEW''s code; join those via naics_code or naics_text';
comment on column lake.data.bls.ces.annual.industry_name is
    'Readable label for output; filter and join on industry_code instead';
comment on column lake.data.bls.ces.annual.display_level is
    'Only level 2 sums to total nonfarm; levels 1 and 3-7 overlap and double count';
comment on column lake.data.bls.ces.annual.supersector_industry_code is
    'Roll-up key, null on levels 0-1; filter display_level too or sums double count';
comment on column lake.data.bls.ces.annual.supersector_industry_name is
    'Readable label of the supersector roll-up; null where its code is null';
comment on column lake.data.bls.ces.annual.naics_code is
    'Join key to OEWS in its padded form; null for lists and parts that cannot match';
comment on column lake.data.bls.ces.annual.naics_text is
    'QCEW join key via coalesce(naics_text, naics_code); lists are left unparsed';
comment on column lake.data.bls.ces.annual.seasonally_adjusted is
    'Always false; lets a join to monthly using it pick only unadjusted months';
comment on column lake.data.bls.ces.annual.employment is
    'Whole jobs, not thousands; level 2 rows sum to total nonfarm within 3,000';
comment on column lake.data.bls.ces.annual.women_employment is
    'Whole jobs, not thousands; null where BLS publishes no women count, not 0';
comment on column lake.data.bls.ces.annual.production_employment is
    'Whole jobs; null for government and service-providing totals, not 0';
comment on column lake.data.bls.ces.annual.avg_weekly_hours is
    'Employment-weighted by BLS; a plain mean of monthly will not reproduce it';
comment on column lake.data.bls.ces.annual.avg_weekly_overtime_hours is
    'Manufacturing only, BLS-weighted; a mean of monthly will not reproduce it';
comment on column lake.data.bls.ces.annual.avg_hourly_earnings is
    'Hours-weighted by BLS; a mean of the monthly values will not reproduce it';
comment on column lake.data.bls.ces.annual.avg_hourly_earnings_excl_overtime is
    'Removes the overtime premium (time and a half assumed); manufacturing only';
comment on column lake.data.bls.ces.annual.avg_weekly_earnings is
    'Not the year''s hours times hourly earnings; use it as published';
comment on column lake.data.bls.ces.annual.real_avg_hourly_earnings is
    'Inflation-adjusted (CPI-U); 2025 averages 11 months, see the omit flag';
comment on column lake.data.bls.ces.annual.real_avg_weekly_earnings is
    'Inflation-adjusted (CPI-U); 2025 averages 11 months, see the omit flag';
comment on column lake.data.bls.ces.annual.aggregate_weekly_hours is
    'Whole hours, not thousands; the weight for averaging hours across industries';
comment on column lake.data.bls.ces.annual.aggregate_weekly_overtime_hours is
    'Whole hours, manufacturing only; weights overtime averages across industries';
comment on column lake.data.bls.ces.annual.aggregate_weekly_payrolls is
    'Whole dollars, not thousands; over aggregate hours gives weighted earnings';
comment on column lake.data.bls.ces.annual.aggregate_weekly_hours_index_2007 is
    'Labour input trend at 2007 = 100; BLS''s own, it does not recompute exactly';
comment on column lake.data.bls.ces.annual.aggregate_weekly_payrolls_index_2007 is
    'Payroll trend at 2007 = 100; not comparable with the 2002-based production one';
comment on column lake.data.bls.ces.annual.production_avg_weekly_hours is
    'Hours of the production group only; null where it is unpublished, not 0';
comment on column lake.data.bls.ces.annual.production_avg_weekly_overtime_hours is
    'Manufacturing production overtime; history from 1956, far before all-employee';
comment on column lake.data.bls.ces.annual.production_avg_hourly_earnings is
    'Production group pay; the earnings series for history before 2006';
comment on column lake.data.bls.ces.annual.production_avg_hourly_earnings_excl_overtime is
    'Production pay without the overtime premium; manufacturing only';
comment on column lake.data.bls.ces.annual.production_avg_weekly_earnings is
    'Production group weekly pay; not the year''s hours times hourly, use as published';
comment on column lake.data.bls.ces.annual.production_real_avg_hourly_earnings is
    'Deflated by CPI-W, so not comparable with the CPI-U all-employee real pay';
comment on column lake.data.bls.ces.annual.production_real_avg_weekly_earnings is
    'Deflated by CPI-W, so not comparable with the CPI-U all-employee real pay';
comment on column lake.data.bls.ces.annual.production_aggregate_weekly_hours is
    'Whole hours, not thousands; weight for production hours across industries';
comment on column lake.data.bls.ces.annual.production_aggregate_weekly_overtime_hours is
    'Whole hours, manufacturing only; weights production overtime averages';
comment on column lake.data.bls.ces.annual.production_aggregate_weekly_payrolls is
    'Whole dollars; over production aggregate hours gives weighted pay';
comment on column lake.data.bls.ces.annual.production_aggregate_weekly_hours_index_2002 is
    'Base 2002 = 100, not 2007 like the all-employee index; compare growth only';
comment on column lake.data.bls.ces.annual.production_aggregate_weekly_payrolls_index_2002 is
    'Base 2002 = 100, not 2007 like the all-employee index; compare growth only';
comment on column lake.data.bls.ces.annual.real_earnings_omit_october is
    '2025 real earnings average 11 months; flag them before comparing years';
comment on column lake.data.bls.ces.annual.dd_effective_date is
    'Earliest a backtest may use the average: January 1 after year, nominal';
comment on column lake.data.bls.ces.annual.dd_as_at_date is
    'Vintage of every row; BLS restates history, so this is not first-print data';
comment on column lake.data.bls.ces.annual.dd_sourced_at is
    'When our scrape fetched the file; tells a stale lake from a stale BLS upload';

-- lake.data.bls.ces.collection_rates (V12)
comment on column lake.data.bls.ces.collection_rates.year is
    'Filters and joins by year like monthly, without extracting it from date';
comment on column lake.data.bls.ces.collection_rates.date is
    'Sole key: the month whose estimate these rates qualify; joins monthly';
comment on column lake.data.bls.ces.collection_rates.collection_rate_first_closing_pct is
    'Sample share behind the first print; a low value flags a shakier estimate';
comment on column lake.data.bls.ces.collection_rates.collection_rate_second_closing_pct is
    'Share by the second estimate; null until that closing, not a zero rate';
comment on column lake.data.bls.ces.collection_rates.collection_rate_third_closing_pct is
    'Final sample share; against the first closing, shows how much came in late';
comment on column lake.data.bls.ces.collection_rates.private_response_rate_third_closing_pct is
    'Response, not collection, rate: refusals stay in the denominator; from 2009';
comment on column lake.data.bls.ces.collection_rates.dd_effective_date is
    'Month after date, nominal; second and third closings arrive 1-2 months later';
comment on column lake.data.bls.ces.collection_rates.dd_as_at_date is
    'Vintage of every row; BLS restates history, so this is not first-print data';
comment on column lake.data.bls.ces.collection_rates.dd_sourced_at is
    'When our scrape fetched the file; tells a stale lake from a stale BLS upload';

-- lake.data.bls.ces.diffusion (V12)
comment on column lake.data.bls.ces.diffusion.year is
    'Filters and joins by year like monthly, without extracting it from date';
comment on column lake.data.bls.ces.diffusion.date is
    'Month the span ends in; joins monthly on (date, industry_code)';
comment on column lake.data.bls.ces.diffusion.industry_code is
    'Index''s industry set; manufacturing is inside total private, never average';
comment on column lake.data.bls.ces.diffusion.industry_name is
    'Readable label for output; filter and join on industry_code instead';
comment on column lake.data.bls.ces.diffusion.diffusion_index_1_month is
    'Breadth of job gains, not size; 50 means as many industries grew as shrank';
comment on column lake.data.bls.ces.diffusion.diffusion_index_3_month is
    'Smoother breadth over 3 months, seasonally adjusted; never sum or average rows';
comment on column lake.data.bls.ces.diffusion.diffusion_index_6_month is
    'Breadth over 6 months, seasonally adjusted; less noisy than the 1-month span';
comment on column lake.data.bls.ces.diffusion.diffusion_index_12_month is
    'Not seasonally adjusted, unlike the shorter spans; compare it only to itself';
comment on column lake.data.bls.ces.diffusion.preliminary is
    'Two latest months, revised by the next two releases; treat as provisional';
comment on column lake.data.bls.ces.diffusion.dd_effective_date is
    'Earliest a backtest may use the row: month after date, nominal not actual';
comment on column lake.data.bls.ces.diffusion.dd_as_at_date is
    'Vintage of every row; BLS restates history, so this is not first-print data';
comment on column lake.data.bls.ces.diffusion.dd_sourced_at is
    'When our scrape fetched the file; tells a stale lake from a stale BLS upload';

-- lake.data.bls.ces.monthly (V12)
comment on column lake.data.bls.ces.monthly.year is
    'Join key to annual and OEWS; there is no month column, use month(date)';
comment on column lake.data.bls.ces.monthly.date is
    'Reference month; contiguous per industry and adjustment, so lag() works';
comment on column lake.data.bls.ces.monthly.industry_code is
    'CES key, not NAICS or QCEW''s code; join those via naics_code or naics_text';
comment on column lake.data.bls.ces.monthly.industry_name is
    'Readable label for output; filter and join on industry_code instead';
comment on column lake.data.bls.ces.monthly.display_level is
    'Only level 2 sums to total nonfarm; levels 1 and 3-7 overlap and double count';
comment on column lake.data.bls.ces.monthly.supersector_industry_code is
    'Roll-up key, null on levels 0-1; filter display_level too or sums double count';
comment on column lake.data.bls.ces.monthly.supersector_industry_name is
    'Readable label of the supersector roll-up; null where its code is null';
comment on column lake.data.bls.ces.monthly.naics_code is
    'Join key to OEWS in its padded form; null for lists and parts that cannot match';
comment on column lake.data.bls.ces.monthly.naics_text is
    'QCEW join key via coalesce(naics_text, naics_code); lists are left unparsed';
comment on column lake.data.bls.ces.monthly.seasonally_adjusted is
    'Splits SA from NSA rows; filter one or every sum double counts';
comment on column lake.data.bls.ces.monthly.employment is
    'Whole jobs, not thousands; sum only display_level 2 within one adjustment';
comment on column lake.data.bls.ces.monthly.women_employment is
    'Whole jobs, not thousands; null where BLS publishes no women count, not 0';
comment on column lake.data.bls.ces.monthly.production_employment is
    'Whole jobs; null for government and service-providing totals, not 0';
comment on column lake.data.bls.ces.monthly.avg_weekly_hours is
    'An average, never sum it; weight by employment or use aggregate hours';
comment on column lake.data.bls.ces.monthly.avg_weekly_overtime_hours is
    'Manufacturing only, from 2006; null elsewhere means unpublished, not 0';
comment on column lake.data.bls.ces.monthly.avg_hourly_earnings is
    'Payroll over hours, not a wage rate; combine industries via the aggregates';
comment on column lake.data.bls.ces.monthly.avg_hourly_earnings_excl_overtime is
    'Removes the overtime premium (time and a half assumed); manufacturing only';
comment on column lake.data.bls.ces.monthly.avg_weekly_earnings is
    'Use as published; hours times hourly on doubles misses the cent on 1% of rows';
comment on column lake.data.bls.ces.monthly.real_avg_hourly_earnings is
    'Inflation-adjusted pay trend (CPI-U); null for October 2025, not 0';
comment on column lake.data.bls.ces.monthly.real_avg_weekly_earnings is
    'Inflation-adjusted weekly pay (CPI-U); null for October 2025, not 0';
comment on column lake.data.bls.ces.monthly.aggregate_weekly_hours is
    'Whole hours, not thousands; the weight for averaging hours across industries';
comment on column lake.data.bls.ces.monthly.aggregate_weekly_overtime_hours is
    'Whole hours, manufacturing only; weights overtime averages across industries';
comment on column lake.data.bls.ces.monthly.aggregate_weekly_payrolls is
    'Whole dollars, not thousands; over aggregate hours gives weighted earnings';
comment on column lake.data.bls.ces.monthly.aggregate_weekly_hours_index_2007 is
    'Labour input trend at 2007 = 100; BLS''s own, it does not recompute exactly';
comment on column lake.data.bls.ces.monthly.aggregate_weekly_payrolls_index_2007 is
    'Payroll trend at 2007 = 100; not comparable with the 2002-based production one';
comment on column lake.data.bls.ces.monthly.production_avg_weekly_hours is
    'Hours of the production group only; null where it is unpublished, not 0';
comment on column lake.data.bls.ces.monthly.production_avg_weekly_overtime_hours is
    'Manufacturing production overtime; history from 1956, far before all-employee';
comment on column lake.data.bls.ces.monthly.production_avg_hourly_earnings is
    'Production group pay; the earnings series for history before 2006';
comment on column lake.data.bls.ces.monthly.production_avg_hourly_earnings_excl_overtime is
    'Production pay without the overtime premium; manufacturing only';
comment on column lake.data.bls.ces.monthly.production_avg_weekly_earnings is
    'Production group weekly pay; use as published, doubles can miss the cent';
comment on column lake.data.bls.ces.monthly.production_real_avg_hourly_earnings is
    'Deflated by CPI-W, so not comparable with the CPI-U all-employee real pay';
comment on column lake.data.bls.ces.monthly.production_real_avg_weekly_earnings is
    'Deflated by CPI-W, so not comparable with the CPI-U all-employee real pay';
comment on column lake.data.bls.ces.monthly.production_aggregate_weekly_hours is
    'Whole hours, not thousands; weight for production hours across industries';
comment on column lake.data.bls.ces.monthly.production_aggregate_weekly_overtime_hours is
    'Whole hours, manufacturing only; weights production overtime averages';
comment on column lake.data.bls.ces.monthly.production_aggregate_weekly_payrolls is
    'Whole dollars; over production aggregate hours gives weighted pay';
comment on column lake.data.bls.ces.monthly.production_aggregate_weekly_hours_index_2002 is
    'Base 2002 = 100, not 2007 like the all-employee index; compare growth only';
comment on column lake.data.bls.ces.monthly.production_aggregate_weekly_payrolls_index_2002 is
    'Base 2002 = 100, not 2007 like the all-employee index; compare growth only';
comment on column lake.data.bls.ces.monthly.preliminary is
    'Latest release, revised by the next two; filter on it, not on max(date)';
comment on column lake.data.bls.ces.monthly.dd_effective_date is
    'Earliest a backtest may use the row: month after date, nominal not actual';
comment on column lake.data.bls.ces.monthly.dd_as_at_date is
    'Vintage of every row; BLS restates history, so this is not first-print data';
comment on column lake.data.bls.ces.monthly.dd_sourced_at is
    'When our scrape fetched the file; tells a stale lake from a stale BLS upload';

-- lake.data.bls.sae.diffusion_index (V13)
comment on column lake.data.bls.sae.diffusion_index.year is
    'Calendar year of date, for grouping; the key and range filters use date';
comment on column lake.data.bls.sae.diffusion_index.date is
    'Key; first of the month, but the estimate is the pay period with the 12th';
comment on column lake.data.bls.sae.diffusion_index.universe is
    'Filter first: states and msas are separate indexes, never mix or average';
comment on column lake.data.bls.sae.diffusion_index.span_months is
    'Filter first: each span is its own index of the same month, never combine';
comment on column lake.data.bls.sae.diffusion_index.diffusion_index is
    'Breadth, not size: over 50 means more areas gained jobs than lost, unweighted';
comment on column lake.data.bls.sae.diffusion_index.preliminary is
    'Marks the latest month, revised in the next release; exclude for stable data';
comment on column lake.data.bls.sae.diffusion_index.dd_effective_date is
    'First of the next month; BLS publishes weeks later, so it is no release date';
comment on column lake.data.bls.sae.diffusion_index.dd_as_at_date is
    'One BLS vintage per table; history is restated, so no first-published values';
comment on column lake.data.bls.sae.diffusion_index.dd_sourced_at is
    'Ties rows to the scrape run that downloaded the file; never the build time';

-- lake.data.bls.sae.metro_annual (V13)
comment on column lake.data.bls.sae.metro_annual.year is
    'The year BLS averaged (M13); with area and industry it is the row key';
comment on column lake.data.bls.sae.metro_annual.metro_code is
    'Joins OEWS, QCEW, HMDA; 2023 delineations, so codes match 1:1 only from 2024';
comment on column lake.data.bls.sae.metro_annual.metro_name is
    'Display label; the six ending '', PR'' are not among BLS''s 387 U.S. MSAs';
comment on column lake.data.bls.sae.metro_annual.industry_code is
    'Key; verbatim 8-digit CES code, kept as text so 00000000 survives';
comment on column lake.data.bls.sae.metro_annual.industry_name is
    'Display label; filter on industry_code or industry_level, not this text';
comment on column lake.data.bls.sae.metro_annual.industry_level is
    'Filter one level before summing: industries nest, so a bare sum is 5-7x total';
comment on column lake.data.bls.sae.metro_annual.supersector_code is
    'Rolls detail up to the ten summing supersectors; 00 and 05-08 keep their own';
comment on column lake.data.bls.sae.metro_annual.supersector_name is
    'Label for grouping by supersector_code, in BLS''s supersector file spelling';
comment on column lake.data.bls.sae.metro_annual.employment_not_seasonally_adjusted is
    'BLS''s annual average in whole jobs; rounded alone, so sums miss by up to 100';
comment on column lake.data.bls.sae.metro_annual.production_employment is
    'A subset of all jobs, never add it to them; null outside BLS''s 137 PE series';
comment on column lake.data.bls.sae.metro_annual.avg_weekly_hours is
    'BLS''s weighted annual average; a mean of the monthly rows will not match it';
comment on column lake.data.bls.sae.metro_annual.avg_hourly_earnings is
    'Nominal USD, BLS-weighted; null when the year has under 12 monthly values';
comment on column lake.data.bls.sae.metro_annual.avg_weekly_earnings is
    'Kept as published: hours x hourly earnings only approximates it';
comment on column lake.data.bls.sae.metro_annual.production_avg_weekly_hours is
    'Production-worker history from 2001, six years before all-employee hours';
comment on column lake.data.bls.sae.metro_annual.production_avg_hourly_earnings is
    'Nominal USD; null with PE hours, not always with PE weekly earnings (2001-04)';
comment on column lake.data.bls.sae.metro_annual.production_avg_weekly_earnings is
    'Kept as published, not hours x hourly; may be null when its pair is not';
comment on column lake.data.bls.sae.metro_annual.dd_effective_date is
    'January 1 after the averaged year; a revision never moves it';
comment on column lake.data.bls.sae.metro_annual.dd_as_at_date is
    'One BLS vintage per table; history is restated, so no first-published values';
comment on column lake.data.bls.sae.metro_annual.dd_sourced_at is
    'Ties rows to the scrape run that downloaded the file; never the build time';

-- lake.data.bls.sae.metro_division_annual (V13)
comment on column lake.data.bls.sae.metro_division_annual.year is
    'The year BLS averaged (M13); with area and industry it is the row key';
comment on column lake.data.bls.sae.metro_division_annual.division_code is
    'Key; annual averages miss their MSA''s by up to 200 jobs; the MSA is no column';
comment on column lake.data.bls.sae.metro_division_annual.division_name is
    'Display label only; filter and join on division_code instead';
comment on column lake.data.bls.sae.metro_division_annual.industry_code is
    'Key; verbatim 8-digit CES code, kept as text so 00000000 survives';
comment on column lake.data.bls.sae.metro_division_annual.industry_name is
    'Display label; filter on industry_code or industry_level, not this text';
comment on column lake.data.bls.sae.metro_division_annual.industry_level is
    'Filter one level before summing: industries nest, so a bare sum is 5-7x total';
comment on column lake.data.bls.sae.metro_division_annual.supersector_code is
    'Rolls detail up to the ten summing supersectors; 00 and 05-08 keep their own';
comment on column lake.data.bls.sae.metro_division_annual.supersector_name is
    'Label for grouping by supersector_code, in BLS''s supersector file spelling';
comment on column lake.data.bls.sae.metro_division_annual.employment_not_seasonally_adjusted is
    'BLS''s annual average in whole jobs; rounded alone, so sums miss by up to 100';
comment on column lake.data.bls.sae.metro_division_annual.production_employment is
    'A subset of all jobs, never add it to them; null outside BLS''s 137 PE series';
comment on column lake.data.bls.sae.metro_division_annual.avg_weekly_hours is
    'BLS''s weighted annual average; a mean of the monthly rows will not match it';
comment on column lake.data.bls.sae.metro_division_annual.avg_hourly_earnings is
    'Nominal USD, BLS-weighted; null when the year has under 12 monthly values';
comment on column lake.data.bls.sae.metro_division_annual.avg_weekly_earnings is
    'Kept as published: hours x hourly earnings only approximates it';
comment on column lake.data.bls.sae.metro_division_annual.production_avg_weekly_hours is
    'Production-worker history from 2001, six years before all-employee hours';
comment on column lake.data.bls.sae.metro_division_annual.production_avg_hourly_earnings is
    'Nominal USD; null with PE hours, not always with PE weekly earnings (2001-04)';
comment on column lake.data.bls.sae.metro_division_annual.production_avg_weekly_earnings is
    'Kept as published, not hours x hourly; may be null when its pair is not';
comment on column lake.data.bls.sae.metro_division_annual.dd_effective_date is
    'January 1 after the averaged year; a revision never moves it';
comment on column lake.data.bls.sae.metro_division_annual.dd_as_at_date is
    'One BLS vintage per table; history is restated, so no first-published values';
comment on column lake.data.bls.sae.metro_division_annual.dd_sourced_at is
    'Ties rows to the scrape run that downloaded the file; never the build time';

-- lake.data.bls.sae.metro_division_monthly (V13)
comment on column lake.data.bls.sae.metro_division_monthly.year is
    'Calendar year of date, for grouping; the key and range filters use date';
comment on column lake.data.bls.sae.metro_division_monthly.date is
    'Key; first of the month, but the estimate is the pay period with the 12th';
comment on column lake.data.bls.sae.metro_division_monthly.division_code is
    'Key; adds exactly to its MSA on unadjusted monthly jobs; the MSA is no column';
comment on column lake.data.bls.sae.metro_division_monthly.division_name is
    'Display label only; filter and join on division_code instead';
comment on column lake.data.bls.sae.metro_division_monthly.industry_code is
    'Key; verbatim 8-digit CES code, kept as text so 00000000 survives';
comment on column lake.data.bls.sae.metro_division_monthly.industry_name is
    'Display label; filter on industry_code or industry_level, not this text';
comment on column lake.data.bls.sae.metro_division_monthly.industry_level is
    'Filter one level before summing: industries nest, so a bare sum is 5-7x total';
comment on column lake.data.bls.sae.metro_division_monthly.supersector_code is
    'Rolls detail up to the ten summing supersectors; 00 and 05-08 keep their own';
comment on column lake.data.bls.sae.metro_division_monthly.supersector_name is
    'Label for grouping by supersector_code, in BLS''s supersector file spelling';
comment on column lake.data.bls.sae.metro_division_monthly.employment_not_seasonally_adjusted is
    'Whole jobs, not thousands; never null, and the level to compare with QCEW';
comment on column lake.data.bls.sae.metro_division_monthly.employment_seasonally_adjusted is
    'Total nonfarm only; adjusted directly, so divisions do not sum to their MSA';
comment on column lake.data.bls.sae.metro_division_monthly.production_employment is
    'A subset of all jobs, never add it to them; null outside BLS''s 137 PE series';
comment on column lake.data.bls.sae.metro_division_monthly.avg_weekly_hours is
    'An average: read the industry''s own row, never sum or average across rows';
comment on column lake.data.bls.sae.metro_division_monthly.avg_hourly_earnings is
    'Nominal USD, not inflation adjusted; null for government and before 2007';
comment on column lake.data.bls.sae.metro_division_monthly.avg_weekly_earnings is
    'Kept as published: hours x hourly earnings only approximates it';
comment on column lake.data.bls.sae.metro_division_monthly.production_avg_weekly_hours is
    'Production-worker history from 2001, six years before all-employee hours';
comment on column lake.data.bls.sae.metro_division_monthly.production_avg_hourly_earnings is
    'Nominal USD; null with PE hours, not always with PE weekly earnings (2001-04)';
comment on column lake.data.bls.sae.metro_division_monthly.production_avg_weekly_earnings is
    'Kept as published, not hours x hourly; may be null when its pair is not';
comment on column lake.data.bls.sae.metro_division_monthly.preliminary is
    'Marks the latest month, revised in the next release; exclude for stable data';
comment on column lake.data.bls.sae.metro_division_monthly.dd_effective_date is
    'First of the next month; BLS publishes weeks later, so it is no release date';
comment on column lake.data.bls.sae.metro_division_monthly.dd_as_at_date is
    'One BLS vintage per table; history is restated, so no first-published values';
comment on column lake.data.bls.sae.metro_division_monthly.dd_sourced_at is
    'Ties rows to the scrape run that downloaded the file; never the build time';

-- lake.data.bls.sae.metro_monthly (V13)
comment on column lake.data.bls.sae.metro_monthly.year is
    'Calendar year of date, for grouping; the key and range filters use date';
comment on column lake.data.bls.sae.metro_monthly.date is
    'Key; first of the month, but the estimate is the pay period with the 12th';
comment on column lake.data.bls.sae.metro_monthly.metro_code is
    'Joins OEWS, QCEW, HMDA; 2023 delineations, so codes match 1:1 only from 2024';
comment on column lake.data.bls.sae.metro_monthly.metro_name is
    'Display label; the six ending '', PR'' are not among BLS''s 387 U.S. MSAs';
comment on column lake.data.bls.sae.metro_monthly.industry_code is
    'Key; verbatim 8-digit CES code, kept as text so 00000000 survives';
comment on column lake.data.bls.sae.metro_monthly.industry_name is
    'Display label; filter on industry_code or industry_level, not this text';
comment on column lake.data.bls.sae.metro_monthly.industry_level is
    'Filter one level before summing: industries nest, so a bare sum is 5-7x total';
comment on column lake.data.bls.sae.metro_monthly.supersector_code is
    'Rolls detail up to the ten summing supersectors; 00 and 05-08 keep their own';
comment on column lake.data.bls.sae.metro_monthly.supersector_name is
    'Label for grouping by supersector_code, in BLS''s supersector file spelling';
comment on column lake.data.bls.sae.metro_monthly.employment_not_seasonally_adjusted is
    'Whole jobs, not thousands; never null, and the level to compare with QCEW';
comment on column lake.data.bls.sae.metro_monthly.employment_seasonally_adjusted is
    'Use for month-on-month change; total nonfarm only, null on other industries';
comment on column lake.data.bls.sae.metro_monthly.production_employment is
    'A subset of all jobs, never add it to them; null outside BLS''s 137 PE series';
comment on column lake.data.bls.sae.metro_monthly.avg_weekly_hours is
    'An average: read the industry''s own row, never sum or average across rows';
comment on column lake.data.bls.sae.metro_monthly.avg_hourly_earnings is
    'Nominal USD, not inflation adjusted; null for government and before 2007';
comment on column lake.data.bls.sae.metro_monthly.avg_weekly_earnings is
    'Kept as published: hours x hourly earnings only approximates it';
comment on column lake.data.bls.sae.metro_monthly.production_avg_weekly_hours is
    'Production-worker history from 2001, six years before all-employee hours';
comment on column lake.data.bls.sae.metro_monthly.production_avg_hourly_earnings is
    'Nominal USD; null with PE hours, not always with PE weekly earnings (2001-04)';
comment on column lake.data.bls.sae.metro_monthly.production_avg_weekly_earnings is
    'Kept as published, not hours x hourly; may be null when its pair is not';
comment on column lake.data.bls.sae.metro_monthly.preliminary is
    'Marks the latest month, revised in the next release; exclude for stable data';
comment on column lake.data.bls.sae.metro_monthly.dd_effective_date is
    'First of the next month; BLS publishes weeks later, so it is no release date';
comment on column lake.data.bls.sae.metro_monthly.dd_as_at_date is
    'One BLS vintage per table; history is restated, so no first-published values';
comment on column lake.data.bls.sae.metro_monthly.dd_sourced_at is
    'Ties rows to the scrape run that downloaded the file; never the build time';

-- lake.data.bls.sae.new_york_city_annual (V13)
comment on column lake.data.bls.sae.new_york_city_annual.year is
    'The year BLS averaged (M13); with industry_code it is the row key';
comment on column lake.data.bls.sae.new_york_city_annual.industry_code is
    'Key; verbatim 8-digit CES code, kept as text so 00000000 survives';
comment on column lake.data.bls.sae.new_york_city_annual.industry_name is
    'Display label; filter on industry_code or industry_level, not this text';
comment on column lake.data.bls.sae.new_york_city_annual.industry_level is
    'Filter one level before summing: industries nest, so a bare sum is 5-7x total';
comment on column lake.data.bls.sae.new_york_city_annual.supersector_code is
    'Rolls detail up to the ten summing supersectors; 00 and 05-08 keep their own';
comment on column lake.data.bls.sae.new_york_city_annual.supersector_name is
    'Label for grouping by supersector_code, in BLS''s supersector file spelling';
comment on column lake.data.bls.sae.new_york_city_annual.employment_not_seasonally_adjusted is
    'BLS''s annual average in whole jobs; rounded alone, so sums miss by up to 100';
comment on column lake.data.bls.sae.new_york_city_annual.production_employment is
    'A subset of all jobs, never add it to them; null outside BLS''s 137 PE series';
comment on column lake.data.bls.sae.new_york_city_annual.avg_weekly_hours is
    'BLS''s weighted annual average; a mean of the monthly rows will not match it';
comment on column lake.data.bls.sae.new_york_city_annual.avg_hourly_earnings is
    'Nominal USD, BLS-weighted; null when the year has under 12 monthly values';
comment on column lake.data.bls.sae.new_york_city_annual.avg_weekly_earnings is
    'Kept as published: hours x hourly earnings only approximates it';
comment on column lake.data.bls.sae.new_york_city_annual.production_avg_weekly_hours is
    'Production-worker history from 2001, six years before all-employee hours';
comment on column lake.data.bls.sae.new_york_city_annual.production_avg_hourly_earnings is
    'Nominal USD; null with PE hours, not always with PE weekly earnings (2001-04)';
comment on column lake.data.bls.sae.new_york_city_annual.production_avg_weekly_earnings is
    'Kept as published, not hours x hourly; may be null when its pair is not';
comment on column lake.data.bls.sae.new_york_city_annual.dd_effective_date is
    'January 1 after the averaged year; a revision never moves it';
comment on column lake.data.bls.sae.new_york_city_annual.dd_as_at_date is
    'One BLS vintage per table; history is restated, so no first-published values';
comment on column lake.data.bls.sae.new_york_city_annual.dd_sourced_at is
    'Ties rows to the scrape run that downloaded the file; never the build time';

-- lake.data.bls.sae.new_york_city_monthly (V13)
comment on column lake.data.bls.sae.new_york_city_monthly.year is
    'Calendar year of date, for grouping; the key and range filters use date';
comment on column lake.data.bls.sae.new_york_city_monthly.date is
    'Key; first of the month, but the estimate is the pay period with the 12th';
comment on column lake.data.bls.sae.new_york_city_monthly.industry_code is
    'Key; verbatim 8-digit CES code, kept as text so 00000000 survives';
comment on column lake.data.bls.sae.new_york_city_monthly.industry_name is
    'Display label; filter on industry_code or industry_level, not this text';
comment on column lake.data.bls.sae.new_york_city_monthly.industry_level is
    'Filter one level before summing: industries nest, so a bare sum is 5-7x total';
comment on column lake.data.bls.sae.new_york_city_monthly.supersector_code is
    'Rolls detail up to the ten summing supersectors; 00 and 05-08 keep their own';
comment on column lake.data.bls.sae.new_york_city_monthly.supersector_name is
    'Label for grouping by supersector_code, in BLS''s supersector file spelling';
comment on column lake.data.bls.sae.new_york_city_monthly.employment_not_seasonally_adjusted is
    'Whole jobs, not thousands; never null, and the level to compare with QCEW';
comment on column lake.data.bls.sae.new_york_city_monthly.employment_seasonally_adjusted is
    'Use for month-on-month change; total nonfarm only, null on other industries';
comment on column lake.data.bls.sae.new_york_city_monthly.production_employment is
    'A subset of all jobs, never add it to them; null outside BLS''s 137 PE series';
comment on column lake.data.bls.sae.new_york_city_monthly.avg_weekly_hours is
    'An average: read the industry''s own row, never sum or average across rows';
comment on column lake.data.bls.sae.new_york_city_monthly.avg_hourly_earnings is
    'Nominal USD, not inflation adjusted; null for government and before 2007';
comment on column lake.data.bls.sae.new_york_city_monthly.avg_weekly_earnings is
    'Kept as published: hours x hourly earnings only approximates it';
comment on column lake.data.bls.sae.new_york_city_monthly.production_avg_weekly_hours is
    'Production-worker history from 2001, six years before all-employee hours';
comment on column lake.data.bls.sae.new_york_city_monthly.production_avg_hourly_earnings is
    'Nominal USD; null with PE hours, not always with PE weekly earnings (2001-04)';
comment on column lake.data.bls.sae.new_york_city_monthly.production_avg_weekly_earnings is
    'Kept as published, not hours x hourly; may be null when its pair is not';
comment on column lake.data.bls.sae.new_york_city_monthly.preliminary is
    'Marks the latest month, revised in the next release; exclude for stable data';
comment on column lake.data.bls.sae.new_york_city_monthly.dd_effective_date is
    'First of the next month; BLS publishes weeks later, so it is no release date';
comment on column lake.data.bls.sae.new_york_city_monthly.dd_as_at_date is
    'One BLS vintage per table; history is restated, so no first-published values';
comment on column lake.data.bls.sae.new_york_city_monthly.dd_sourced_at is
    'Ties rows to the scrape run that downloaded the file; never the build time';

-- lake.data.bls.sae.state_annual (V13)
comment on column lake.data.bls.sae.state_annual.year is
    'The year BLS averaged (M13); with area and industry it is the row key';
comment on column lake.data.bls.sae.state_annual.state_fips is
    'Joins OEWS and QCEW states; drop 72 and 78 (PR, VI) to sum 50 states + DC';
comment on column lake.data.bls.sae.state_annual.state_name is
    'Display label only; filter and join on state_fips instead';
comment on column lake.data.bls.sae.state_annual.industry_code is
    'Key; joins ces.annual on year; 8 digits kept as text so 00000000 survives';
comment on column lake.data.bls.sae.state_annual.industry_name is
    'Display label; filter on industry_code or industry_level, not this text';
comment on column lake.data.bls.sae.state_annual.industry_level is
    'Filter one level before summing: industries nest, so a bare sum is 5-7x total';
comment on column lake.data.bls.sae.state_annual.supersector_code is
    'Rolls detail up to the ten summing supersectors; 00 and 05-08 keep their own';
comment on column lake.data.bls.sae.state_annual.supersector_name is
    'Label for grouping by supersector_code, in BLS''s supersector file spelling';
comment on column lake.data.bls.sae.state_annual.employment_not_seasonally_adjusted is
    'BLS''s annual average in whole jobs; rounded alone, so sums miss by up to 100';
comment on column lake.data.bls.sae.state_annual.production_employment is
    'A subset of all jobs, never add it to them; null outside BLS''s 137 PE series';
comment on column lake.data.bls.sae.state_annual.avg_weekly_hours is
    'BLS''s weighted annual average; a mean of the monthly rows will not match it';
comment on column lake.data.bls.sae.state_annual.avg_hourly_earnings is
    'Nominal USD, BLS-weighted; null when the year has under 12 monthly values';
comment on column lake.data.bls.sae.state_annual.avg_weekly_earnings is
    'Kept as published: hours x hourly earnings only approximates it';
comment on column lake.data.bls.sae.state_annual.production_avg_weekly_hours is
    'Production-worker history from 2001, six years before all-employee hours';
comment on column lake.data.bls.sae.state_annual.production_avg_hourly_earnings is
    'Nominal USD; null with PE hours, not always with PE weekly earnings (2001-04)';
comment on column lake.data.bls.sae.state_annual.production_avg_weekly_earnings is
    'Kept as published, not hours x hourly; may be null when its pair is not';
comment on column lake.data.bls.sae.state_annual.dd_effective_date is
    'January 1 after the averaged year; a revision never moves it';
comment on column lake.data.bls.sae.state_annual.dd_as_at_date is
    'One BLS vintage per table; history is restated, so no first-published values';
comment on column lake.data.bls.sae.state_annual.dd_sourced_at is
    'Ties rows to the scrape run that downloaded the file; never the build time';

-- lake.data.bls.sae.state_monthly (V13)
comment on column lake.data.bls.sae.state_monthly.year is
    'Calendar year of date, for grouping; the key and range filters use date';
comment on column lake.data.bls.sae.state_monthly.date is
    'Key; first of the month, but the estimate is the pay period with the 12th';
comment on column lake.data.bls.sae.state_monthly.state_fips is
    'Joins OEWS and QCEW states; drop 72 and 78 (PR, VI) to sum 50 states + DC';
comment on column lake.data.bls.sae.state_monthly.state_name is
    'Display label only; filter and join on state_fips instead';
comment on column lake.data.bls.sae.state_monthly.industry_code is
    'Key; joins ces.monthly on date only with the SA flag, else each row meets two';
comment on column lake.data.bls.sae.state_monthly.industry_name is
    'Display label; filter on industry_code or industry_level, not this text';
comment on column lake.data.bls.sae.state_monthly.industry_level is
    'Filter one level before summing: industries nest, so a bare sum is 5-7x total';
comment on column lake.data.bls.sae.state_monthly.supersector_code is
    'Rolls detail up to the ten summing supersectors; 00 and 05-08 keep their own';
comment on column lake.data.bls.sae.state_monthly.supersector_name is
    'Label for grouping by supersector_code, in BLS''s supersector file spelling';
comment on column lake.data.bls.sae.state_monthly.employment_not_seasonally_adjusted is
    'Whole jobs, not thousands; never null, and the level to compare with QCEW';
comment on column lake.data.bls.sae.state_monthly.employment_seasonally_adjusted is
    'Use for month-on-month change; null outside the 34 adjusted state industries';
comment on column lake.data.bls.sae.state_monthly.production_employment is
    'A subset of all jobs, never add it to them; null outside BLS''s 137 PE series';
comment on column lake.data.bls.sae.state_monthly.avg_weekly_hours is
    'An average: read the industry''s own row, never sum or average across rows';
comment on column lake.data.bls.sae.state_monthly.avg_hourly_earnings is
    'Nominal USD, not inflation adjusted; null for government and before 2007';
comment on column lake.data.bls.sae.state_monthly.avg_weekly_earnings is
    'Kept as published: hours x hourly earnings only approximates it';
comment on column lake.data.bls.sae.state_monthly.production_avg_weekly_hours is
    'Production-worker history from 2001, six years before all-employee hours';
comment on column lake.data.bls.sae.state_monthly.production_avg_hourly_earnings is
    'Nominal USD; null with PE hours, not always with PE weekly earnings (2001-04)';
comment on column lake.data.bls.sae.state_monthly.production_avg_weekly_earnings is
    'Kept as published, not hours x hourly; may be null when its pair is not';
comment on column lake.data.bls.sae.state_monthly.preliminary is
    'Marks the latest month, revised in the next release; exclude for stable data';
comment on column lake.data.bls.sae.state_monthly.dd_effective_date is
    'First of the next month; BLS publishes weeks later, so it is no release date';
comment on column lake.data.bls.sae.state_monthly.dd_as_at_date is
    'One BLS vintage per table; history is restated, so no first-published values';
comment on column lake.data.bls.sae.state_monthly.dd_sourced_at is
    'Ties rows to the scrape run that downloaded the file; never the build time';

-- lake.data.bls.qcew.county_annual (V14)
comment on column lake.data.bls.qcew.county_annual.year is
    'Period key; industry codes follow this year''s NAICS vintage, so trends can break';
comment on column lake.data.bls.qcew.county_annual.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.county_annual.area_code is
    'Key; drop ''__999'' unknown-county rows to rank counties, keep them to sum states';
comment on column lake.data.bls.qcew.county_annual.area_name is
    'Current BLS title for every year, unique only within a year; key on area_code';
comment on column lake.data.bls.qcew.county_annual.state_fips is
    'Rolls counties up to state rows; adds up only with the SS999 rows kept';
comment on column lake.data.bls.qcew.county_annual.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.county_annual.ownership_code is
    'Key; 0 is only the total row, while 1, 2, 3 and 5 are disjoint and can be summed';
comment on column lake.data.bls.qcew.county_annual.ownership is
    'Government is an ownership, not industry 92; filter ''all'', never code 10 alone';
comment on column lake.data.bls.qcew.county_annual.industry_code is
    'Key verbatim in the year''s NAICS (31-33 hyphenated); ''10'' sits at two levels';
comment on column lake.data.bls.qcew.county_annual.industry_name is
    'Readable label with the NAICS prefix stripped; filter and join on industry_code';
comment on column lake.data.bls.qcew.county_annual.aggregation_level is
    'The only thing that nests: fix one level before summing or jobs count many times';
comment on column lake.data.bls.qcew.county_annual.agglvl_code is
    'Kept verbatim to trace a row to the raw file and BLS''s own level definitions';
comment on column lake.data.bls.qcew.county_annual.avg_establishments is
    'Mean of four quarters, can round to 0; null on suppressed rows before 2004';
comment on column lake.data.bls.qcew.county_annual.avg_employment is
    'Rounded 12-month mean, can be 0 with jobs; null means suppressed, not zero';
comment on column lake.data.bls.qcew.county_annual.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.county_annual.ui_taxable_wages is
    'Each state sets its own UI wage base, so compare within a state; 0 for federal';
comment on column lake.data.bls.qcew.county_annual.ui_contributions is
    'Employer state UI tax in whole dollars; 0 on federal rows is real, not missing';
comment on column lake.data.bls.qcew.county_annual.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.county_annual.avg_annual_pay is
    'Per job over unrounded employment; null if suppressed or no jobs, never 0';
comment on column lake.data.bls.qcew.county_annual.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.county_annual.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.county_annual.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.county_quarterly (V14)
comment on column lake.data.bls.qcew.county_quarterly.year is
    'Period key; industry codes follow this year''s NAICS vintage, so trends can break';
comment on column lake.data.bls.qcew.county_quarterly.quarter is
    'Nothing is seasonally adjusted: compare with the same quarter a year earlier';
comment on column lake.data.bls.qcew.county_quarterly.date is
    'Quarter''s first day, for interval maths; max(date) is the latest quarter';
comment on column lake.data.bls.qcew.county_quarterly.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.county_quarterly.area_code is
    'Key; drop ''__999'' unknown-county rows to rank counties, keep them to sum states';
comment on column lake.data.bls.qcew.county_quarterly.area_name is
    'Current BLS title for every year, unique only within a year; key on area_code';
comment on column lake.data.bls.qcew.county_quarterly.state_fips is
    'Rolls counties up to state rows; adds up only with the SS999 rows kept';
comment on column lake.data.bls.qcew.county_quarterly.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.county_quarterly.ownership_code is
    'Key; 0 is only the total row, while 1, 2, 3 and 5 are disjoint and can be summed';
comment on column lake.data.bls.qcew.county_quarterly.ownership is
    'Government is an ownership, not industry 92; filter ''all'', never code 10 alone';
comment on column lake.data.bls.qcew.county_quarterly.industry_code is
    'Key verbatim in the year''s NAICS (31-33 hyphenated); ''10'' sits at two levels';
comment on column lake.data.bls.qcew.county_quarterly.industry_name is
    'Readable label with the NAICS prefix stripped; filter and join on industry_code';
comment on column lake.data.bls.qcew.county_quarterly.aggregation_level is
    'The only thing that nests: fix one level before summing or jobs count many times';
comment on column lake.data.bls.qcew.county_quarterly.agglvl_code is
    'Kept verbatim to trace a row to the raw file and BLS''s own level definitions';
comment on column lake.data.bls.qcew.county_quarterly.establishments is
    'Locations, not firms; still published on suppressed rows from 2004, so sums hold';
comment on column lake.data.bls.qcew.county_quarterly.employment_month1 is
    'Null means BLS suppressed the cell, never zero: guard sums, a 0 is a real 0';
comment on column lake.data.bls.qcew.county_quarterly.employment_month2 is
    'With month1 and month3 gives the quarter''s average jobs; null when suppressed';
comment on column lake.data.bls.qcew.county_quarterly.employment_month3 is
    'March in Q1, the CES benchmark month; null when the cell is suppressed';
comment on column lake.data.bls.qcew.county_quarterly.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.county_quarterly.ui_taxable_wages is
    'Each state sets its own UI wage base, so compare within a state; 0 for federal';
comment on column lake.data.bls.qcew.county_quarterly.ui_contributions is
    'Employer state UI tax in whole dollars; 0 on federal rows is real, not missing';
comment on column lake.data.bls.qcew.county_quarterly.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.county_quarterly.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.county_quarterly.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.county_quarterly.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.csa_annual (V14)
comment on column lake.data.bls.qcew.csa_annual.year is
    'Period key; area codes follow this year''s delineation, so a code can move area';
comment on column lake.data.bls.qcew.csa_annual.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.csa_annual.area_code is
    'Key, one area only within a delineation; lettered codes are not FIPS codes';
comment on column lake.data.bls.qcew.csa_annual.area_name is
    'Current title for every year, so wrong on old delineations; key on area_code';
comment on column lake.data.bls.qcew.csa_annual.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.csa_annual.avg_establishments is
    'Mean of the four quarters; use it, not a sum of quarterly counts, for a year';
comment on column lake.data.bls.qcew.csa_annual.avg_employment is
    'Rounded 12-month mean, so areas add up only to within a few jobs';
comment on column lake.data.bls.qcew.csa_annual.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.csa_annual.ui_taxable_wages is
    'Compare within one state only: each state sets its own UI taxable wage base';
comment on column lake.data.bls.qcew.csa_annual.ui_contributions is
    'Employer state UI tax in whole dollars, for comparing UI cost across areas';
comment on column lake.data.bls.qcew.csa_annual.avg_weekly_wage is
    'BLS-rounded; never avg() it across rows, divide summed wages by summed jobs';
comment on column lake.data.bls.qcew.csa_annual.avg_annual_pay is
    'Over unrounded employment, so it differs from total_wages / avg_employment';
comment on column lake.data.bls.qcew.csa_annual.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.csa_annual.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.csa_annual.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.csa_quarterly (V14)
comment on column lake.data.bls.qcew.csa_quarterly.year is
    'Period key; area codes follow this year''s delineation, so a code can move area';
comment on column lake.data.bls.qcew.csa_quarterly.quarter is
    'Nothing is seasonally adjusted: compare with the same quarter a year earlier';
comment on column lake.data.bls.qcew.csa_quarterly.date is
    'Quarter''s first day, for interval maths; max(date) is the latest quarter';
comment on column lake.data.bls.qcew.csa_quarterly.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.csa_quarterly.area_code is
    'Key, one area only within a delineation; lettered codes are not FIPS codes';
comment on column lake.data.bls.qcew.csa_quarterly.area_name is
    'Current title for every year, so wrong on old delineations; key on area_code';
comment on column lake.data.bls.qcew.csa_quarterly.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.csa_quarterly.establishments is
    'Counts locations, not firms; CSA totals are never suppressed';
comment on column lake.data.bls.qcew.csa_quarterly.employment_month1 is
    'Never suppressed in CSA totals, so sums over CSAs need no null guard';
comment on column lake.data.bls.qcew.csa_quarterly.employment_month2 is
    'Middle month, with month1 and month3 gives the quarter''s average jobs';
comment on column lake.data.bls.qcew.csa_quarterly.employment_month3 is
    'March in Q1, the CES benchmark month, so it is the one to compare with CES';
comment on column lake.data.bls.qcew.csa_quarterly.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.csa_quarterly.ui_taxable_wages is
    'Compare within one state only: each state sets its own UI taxable wage base';
comment on column lake.data.bls.qcew.csa_quarterly.ui_contributions is
    'Employer state UI tax in whole dollars, for comparing UI cost across areas';
comment on column lake.data.bls.qcew.csa_quarterly.avg_weekly_wage is
    'BLS-rounded; never avg() it across rows, divide summed wages by summed jobs';
comment on column lake.data.bls.qcew.csa_quarterly.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.csa_quarterly.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.csa_quarterly.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.microsa_annual (V14)
comment on column lake.data.bls.qcew.microsa_annual.year is
    'Period key; area codes follow this year''s delineation, so a code can move area';
comment on column lake.data.bls.qcew.microsa_annual.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.microsa_annual.area_code is
    'Key, one area only within a delineation; lettered codes are not FIPS codes';
comment on column lake.data.bls.qcew.microsa_annual.area_name is
    'Current title for every year, so wrong on old delineations; key on area_code';
comment on column lake.data.bls.qcew.microsa_annual.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.microsa_annual.avg_establishments is
    'Mean of four quarters, can round to 0; null on suppressed rows before 2004';
comment on column lake.data.bls.qcew.microsa_annual.avg_employment is
    'Rounded 12-month mean, can be 0 with jobs; null means suppressed, not zero';
comment on column lake.data.bls.qcew.microsa_annual.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.microsa_annual.ui_taxable_wages is
    'Compare within one state only: each state sets its own UI taxable wage base';
comment on column lake.data.bls.qcew.microsa_annual.ui_contributions is
    'Employer state UI tax in whole dollars, for comparing UI cost across areas';
comment on column lake.data.bls.qcew.microsa_annual.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.microsa_annual.avg_annual_pay is
    'Per job over unrounded employment; null if suppressed or no jobs, never 0';
comment on column lake.data.bls.qcew.microsa_annual.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.microsa_annual.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.microsa_annual.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.microsa_quarterly (V14)
comment on column lake.data.bls.qcew.microsa_quarterly.year is
    'Period key; area codes follow this year''s delineation, so a code can move area';
comment on column lake.data.bls.qcew.microsa_quarterly.quarter is
    'Nothing is seasonally adjusted: compare with the same quarter a year earlier';
comment on column lake.data.bls.qcew.microsa_quarterly.date is
    'Quarter''s first day, for interval maths; max(date) is the latest quarter';
comment on column lake.data.bls.qcew.microsa_quarterly.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.microsa_quarterly.area_code is
    'Key, one area only within a delineation; lettered codes are not FIPS codes';
comment on column lake.data.bls.qcew.microsa_quarterly.area_name is
    'Current title for every year, so wrong on old delineations; key on area_code';
comment on column lake.data.bls.qcew.microsa_quarterly.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.microsa_quarterly.establishments is
    'Locations, not firms; still published on suppressed rows from 2004, so sums hold';
comment on column lake.data.bls.qcew.microsa_quarterly.employment_month1 is
    'Null means BLS suppressed the cell, never zero: guard sums, a 0 is a real 0';
comment on column lake.data.bls.qcew.microsa_quarterly.employment_month2 is
    'With month1 and month3 gives the quarter''s average jobs; null when suppressed';
comment on column lake.data.bls.qcew.microsa_quarterly.employment_month3 is
    'March in Q1, the CES benchmark month; null when the cell is suppressed';
comment on column lake.data.bls.qcew.microsa_quarterly.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.microsa_quarterly.ui_taxable_wages is
    'Compare within one state only: each state sets its own UI taxable wage base';
comment on column lake.data.bls.qcew.microsa_quarterly.ui_contributions is
    'Employer state UI tax in whole dollars, for comparing UI cost across areas';
comment on column lake.data.bls.qcew.microsa_quarterly.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.microsa_quarterly.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.microsa_quarterly.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.microsa_quarterly.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.msa_annual (V14)
comment on column lake.data.bls.qcew.msa_annual.year is
    'Period key; area codes follow this year''s delineation, so a code can move area';
comment on column lake.data.bls.qcew.msa_annual.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.msa_annual.area_code is
    'Key, one area only within a delineation; joins no other dataset, use metro_code';
comment on column lake.data.bls.qcew.msa_annual.metro_code is
    'Join key to OEWS and SAE metro tables, which area_code never matches';
comment on column lake.data.bls.qcew.msa_annual.area_name is
    'Current title for every year, so wrong on old delineations; key on area_code';
comment on column lake.data.bls.qcew.msa_annual.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.msa_annual.ownership_code is
    'Key; 0 is only the total row, while 1, 2, 3 and 5 are disjoint and can be summed';
comment on column lake.data.bls.qcew.msa_annual.ownership is
    'Government is an ownership, not industry 92; filter ''all'', never code 10 alone';
comment on column lake.data.bls.qcew.msa_annual.industry_code is
    'Key verbatim in the year''s NAICS (31-33 hyphenated); ''10'' sits at two levels';
comment on column lake.data.bls.qcew.msa_annual.industry_name is
    'Readable label with the NAICS prefix stripped; filter and join on industry_code';
comment on column lake.data.bls.qcew.msa_annual.aggregation_level is
    'The only thing that nests: fix one level before summing or jobs count many times';
comment on column lake.data.bls.qcew.msa_annual.agglvl_code is
    'Kept verbatim to trace a row to the raw file and BLS''s own level definitions';
comment on column lake.data.bls.qcew.msa_annual.avg_establishments is
    'Mean of four quarters, can round to 0; null on suppressed rows before 2004';
comment on column lake.data.bls.qcew.msa_annual.avg_employment is
    'Rounded 12-month mean, can be 0 with jobs; null means suppressed, not zero';
comment on column lake.data.bls.qcew.msa_annual.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.msa_annual.ui_taxable_wages is
    'Each state sets its own UI wage base, so compare within a state; 0 for federal';
comment on column lake.data.bls.qcew.msa_annual.ui_contributions is
    'Employer state UI tax in whole dollars; 0 on federal rows is real, not missing';
comment on column lake.data.bls.qcew.msa_annual.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.msa_annual.avg_annual_pay is
    'Per job over unrounded employment; null if suppressed or no jobs, never 0';
comment on column lake.data.bls.qcew.msa_annual.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.msa_annual.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.msa_annual.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.msa_quarterly (V14)
comment on column lake.data.bls.qcew.msa_quarterly.year is
    'Period key; area codes follow this year''s delineation, so a code can move area';
comment on column lake.data.bls.qcew.msa_quarterly.quarter is
    'Nothing is seasonally adjusted: compare with the same quarter a year earlier';
comment on column lake.data.bls.qcew.msa_quarterly.date is
    'Quarter''s first day, for interval maths; max(date) is the latest quarter';
comment on column lake.data.bls.qcew.msa_quarterly.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.msa_quarterly.area_code is
    'Key, one area only within a delineation; joins no other dataset, use metro_code';
comment on column lake.data.bls.qcew.msa_quarterly.metro_code is
    'Join key to OEWS and SAE metro tables, which area_code never matches';
comment on column lake.data.bls.qcew.msa_quarterly.area_name is
    'Current title for every year, so wrong on old delineations; key on area_code';
comment on column lake.data.bls.qcew.msa_quarterly.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.msa_quarterly.ownership_code is
    'Key; 0 is only the total row, while 1, 2, 3 and 5 are disjoint and can be summed';
comment on column lake.data.bls.qcew.msa_quarterly.ownership is
    'Government is an ownership, not industry 92; filter ''all'', never code 10 alone';
comment on column lake.data.bls.qcew.msa_quarterly.industry_code is
    'Key verbatim in the year''s NAICS (31-33 hyphenated); ''10'' sits at two levels';
comment on column lake.data.bls.qcew.msa_quarterly.industry_name is
    'Readable label with the NAICS prefix stripped; filter and join on industry_code';
comment on column lake.data.bls.qcew.msa_quarterly.aggregation_level is
    'The only thing that nests: fix one level before summing or jobs count many times';
comment on column lake.data.bls.qcew.msa_quarterly.agglvl_code is
    'Kept verbatim to trace a row to the raw file and BLS''s own level definitions';
comment on column lake.data.bls.qcew.msa_quarterly.establishments is
    'Locations, not firms; still published on suppressed rows from 2004, so sums hold';
comment on column lake.data.bls.qcew.msa_quarterly.employment_month1 is
    'Null means BLS suppressed the cell, never zero: guard sums, a 0 is a real 0';
comment on column lake.data.bls.qcew.msa_quarterly.employment_month2 is
    'With month1 and month3 gives the quarter''s average jobs; null when suppressed';
comment on column lake.data.bls.qcew.msa_quarterly.employment_month3 is
    'March in Q1, the CES benchmark month; null when the cell is suppressed';
comment on column lake.data.bls.qcew.msa_quarterly.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.msa_quarterly.ui_taxable_wages is
    'Each state sets its own UI wage base, so compare within a state; 0 for federal';
comment on column lake.data.bls.qcew.msa_quarterly.ui_contributions is
    'Employer state UI tax in whole dollars; 0 on federal rows is real, not missing';
comment on column lake.data.bls.qcew.msa_quarterly.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.msa_quarterly.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.msa_quarterly.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.msa_quarterly.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.national_annual (V14)
comment on column lake.data.bls.qcew.national_annual.year is
    'Period key; industry codes follow this year''s NAICS vintage, so trends can break';
comment on column lake.data.bls.qcew.national_annual.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.national_annual.ownership_code is
    'Key; 0 is only the total row, while 1, 2, 3 and 5 are disjoint and can be summed';
comment on column lake.data.bls.qcew.national_annual.ownership is
    'Government is an ownership, not industry 92; filter ''all'', never code 10 alone';
comment on column lake.data.bls.qcew.national_annual.industry_code is
    'Key verbatim in the year''s NAICS (31-33 hyphenated); ''10'' sits at two levels';
comment on column lake.data.bls.qcew.national_annual.industry_name is
    'Readable label with the NAICS prefix stripped; filter and join on industry_code';
comment on column lake.data.bls.qcew.national_annual.aggregation_level is
    'The only thing that nests: fix one level before summing or jobs count many times';
comment on column lake.data.bls.qcew.national_annual.agglvl_code is
    'Kept verbatim to trace a row to the raw file and BLS''s own level definitions';
comment on column lake.data.bls.qcew.national_annual.avg_establishments is
    'Mean of four quarters, can round to 0; null on suppressed rows before 2004';
comment on column lake.data.bls.qcew.national_annual.avg_employment is
    'Rounded 12-month mean, can be 0 with jobs; null means suppressed, not zero';
comment on column lake.data.bls.qcew.national_annual.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.national_annual.ui_taxable_wages is
    'Each state sets its own UI wage base, so compare within a state; 0 for federal';
comment on column lake.data.bls.qcew.national_annual.ui_contributions is
    'Employer state UI tax in whole dollars; 0 on federal rows is real, not missing';
comment on column lake.data.bls.qcew.national_annual.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.national_annual.avg_annual_pay is
    'Per job over unrounded employment; null if suppressed or no jobs, never 0';
comment on column lake.data.bls.qcew.national_annual.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.national_annual.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.national_annual.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.national_quarterly (V14)
comment on column lake.data.bls.qcew.national_quarterly.year is
    'Period key; industry codes follow this year''s NAICS vintage, so trends can break';
comment on column lake.data.bls.qcew.national_quarterly.quarter is
    'Nothing is seasonally adjusted: compare with the same quarter a year earlier';
comment on column lake.data.bls.qcew.national_quarterly.date is
    'Quarter''s first day, for interval maths; max(date) is the latest quarter';
comment on column lake.data.bls.qcew.national_quarterly.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.national_quarterly.ownership_code is
    'Key; 0 is only the total row, while 1, 2, 3 and 5 are disjoint and can be summed';
comment on column lake.data.bls.qcew.national_quarterly.ownership is
    'Government is an ownership, not industry 92; filter ''all'', never code 10 alone';
comment on column lake.data.bls.qcew.national_quarterly.industry_code is
    'Key verbatim in the year''s NAICS (31-33 hyphenated); ''10'' sits at two levels';
comment on column lake.data.bls.qcew.national_quarterly.industry_name is
    'Readable label with the NAICS prefix stripped; filter and join on industry_code';
comment on column lake.data.bls.qcew.national_quarterly.aggregation_level is
    'The only thing that nests: fix one level before summing or jobs count many times';
comment on column lake.data.bls.qcew.national_quarterly.agglvl_code is
    'Kept verbatim to trace a row to the raw file and BLS''s own level definitions';
comment on column lake.data.bls.qcew.national_quarterly.establishments is
    'Locations, not firms; still published on suppressed rows from 2004, so sums hold';
comment on column lake.data.bls.qcew.national_quarterly.employment_month1 is
    'Null means BLS suppressed the cell, never zero: guard sums, a 0 is a real 0';
comment on column lake.data.bls.qcew.national_quarterly.employment_month2 is
    'With month1 and month3 gives the quarter''s average jobs; null when suppressed';
comment on column lake.data.bls.qcew.national_quarterly.employment_month3 is
    'March in Q1, the CES benchmark month; null when the cell is suppressed';
comment on column lake.data.bls.qcew.national_quarterly.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.national_quarterly.ui_taxable_wages is
    'Each state sets its own UI wage base, so compare within a state; 0 for federal';
comment on column lake.data.bls.qcew.national_quarterly.ui_contributions is
    'Employer state UI tax in whole dollars; 0 on federal rows is real, not missing';
comment on column lake.data.bls.qcew.national_quarterly.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.national_quarterly.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.national_quarterly.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.national_quarterly.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.state_annual (V14)
comment on column lake.data.bls.qcew.state_annual.year is
    'Period key; industry codes follow this year''s NAICS vintage, so trends can break';
comment on column lake.data.bls.qcew.state_annual.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.state_annual.area_code is
    'Key; varchar so leading zeros survive, but join other datasets on state_fips';
comment on column lake.data.bls.qcew.state_annual.area_name is
    'Current BLS title for every year, unique only within a year; key on area_code';
comment on column lake.data.bls.qcew.state_annual.state_fips is
    'Joins OEWS and SAE state tables; QCEW has no Guam, so one OEWS state won''t match';
comment on column lake.data.bls.qcew.state_annual.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.state_annual.ownership_code is
    'Key; 0 is only the total row, while 1, 2, 3 and 5 are disjoint and can be summed';
comment on column lake.data.bls.qcew.state_annual.ownership is
    'Government is an ownership, not industry 92; filter ''all'', never code 10 alone';
comment on column lake.data.bls.qcew.state_annual.industry_code is
    'Key verbatim in the year''s NAICS (31-33 hyphenated); ''10'' sits at two levels';
comment on column lake.data.bls.qcew.state_annual.industry_name is
    'Readable label with the NAICS prefix stripped; filter and join on industry_code';
comment on column lake.data.bls.qcew.state_annual.aggregation_level is
    'The only thing that nests: fix one level before summing or jobs count many times';
comment on column lake.data.bls.qcew.state_annual.agglvl_code is
    'Kept verbatim to trace a row to the raw file and BLS''s own level definitions';
comment on column lake.data.bls.qcew.state_annual.avg_establishments is
    'Mean of four quarters, can round to 0; null on suppressed rows before 2004';
comment on column lake.data.bls.qcew.state_annual.avg_employment is
    'Rounded 12-month mean, can be 0 with jobs; null means suppressed, not zero';
comment on column lake.data.bls.qcew.state_annual.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.state_annual.ui_taxable_wages is
    'Each state sets its own UI wage base, so compare within a state; 0 for federal';
comment on column lake.data.bls.qcew.state_annual.ui_contributions is
    'Employer state UI tax in whole dollars; 0 on federal rows is real, not missing';
comment on column lake.data.bls.qcew.state_annual.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.state_annual.avg_annual_pay is
    'Per job over unrounded employment; null if suppressed or no jobs, never 0';
comment on column lake.data.bls.qcew.state_annual.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.state_annual.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.state_annual.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.data.bls.qcew.state_quarterly (V14)
comment on column lake.data.bls.qcew.state_quarterly.year is
    'Period key; industry codes follow this year''s NAICS vintage, so trends can break';
comment on column lake.data.bls.qcew.state_quarterly.quarter is
    'Nothing is seasonally adjusted: compare with the same quarter a year earlier';
comment on column lake.data.bls.qcew.state_quarterly.date is
    'Quarter''s first day, for interval maths; max(date) is the latest quarter';
comment on column lake.data.bls.qcew.state_quarterly.preliminary is
    'BLS revises this year until the next Q1 file lands; filter out for final data';
comment on column lake.data.bls.qcew.state_quarterly.area_code is
    'Key; varchar so leading zeros survive, but join other datasets on state_fips';
comment on column lake.data.bls.qcew.state_quarterly.area_name is
    'Current BLS title for every year, unique only within a year; key on area_code';
comment on column lake.data.bls.qcew.state_quarterly.state_fips is
    'Joins OEWS and SAE state tables; QCEW has no Guam, so one OEWS state won''t match';
comment on column lake.data.bls.qcew.state_quarterly.in_us_total is
    'Filter true to add up to the nation, whose rows exclude Puerto Rico and VI';
comment on column lake.data.bls.qcew.state_quarterly.ownership_code is
    'Key; 0 is only the total row, while 1, 2, 3 and 5 are disjoint and can be summed';
comment on column lake.data.bls.qcew.state_quarterly.ownership is
    'Government is an ownership, not industry 92; filter ''all'', never code 10 alone';
comment on column lake.data.bls.qcew.state_quarterly.industry_code is
    'Key verbatim in the year''s NAICS (31-33 hyphenated); ''10'' sits at two levels';
comment on column lake.data.bls.qcew.state_quarterly.industry_name is
    'Readable label with the NAICS prefix stripped; filter and join on industry_code';
comment on column lake.data.bls.qcew.state_quarterly.aggregation_level is
    'The only thing that nests: fix one level before summing or jobs count many times';
comment on column lake.data.bls.qcew.state_quarterly.agglvl_code is
    'Kept verbatim to trace a row to the raw file and BLS''s own level definitions';
comment on column lake.data.bls.qcew.state_quarterly.establishments is
    'Locations, not firms; still published on suppressed rows from 2004, so sums hold';
comment on column lake.data.bls.qcew.state_quarterly.employment_month1 is
    'Null means BLS suppressed the cell, never zero: guard sums, a 0 is a real 0';
comment on column lake.data.bls.qcew.state_quarterly.employment_month2 is
    'With month1 and month3 gives the quarter''s average jobs; null when suppressed';
comment on column lake.data.bls.qcew.state_quarterly.employment_month3 is
    'March in Q1, the CES benchmark month; null when the cell is suppressed';
comment on column lake.data.bls.qcew.state_quarterly.total_wages is
    'Nominal whole dollars; divide summed wages by summed jobs to re-average pay';
comment on column lake.data.bls.qcew.state_quarterly.ui_taxable_wages is
    'Each state sets its own UI wage base, so compare within a state; 0 for federal';
comment on column lake.data.bls.qcew.state_quarterly.ui_contributions is
    'Employer state UI tax in whole dollars; 0 on federal rows is real, not missing';
comment on column lake.data.bls.qcew.state_quarterly.avg_weekly_wage is
    'BLS-rounded; null if suppressed or no jobs, not 0; never avg() it across rows';
comment on column lake.data.bls.qcew.state_quarterly.dd_effective_date is
    'Scheduled release month of the period; a late release or revision never moves it';
comment on column lake.data.bls.qcew.state_quarterly.dd_as_at_date is
    'Last-Modified of the yearly file; bound it so backtests see no later vintage';
comment on column lake.data.bls.qcew.state_quarterly.dd_sourced_at is
    'When dd-scrape fetched the file, never the build; traces a row to its scrape run';

-- lake.raw.fred.catalog.category_children (V15)
comment on column lake.raw.fred.catalog.category_children.category_id is
    'Request id, the parent asked for; same as parent_id, 0 for the root';
comment on column lake.raw.fred.catalog.category_children.id is
    'Category key: joins category_series.category_id and children''s parent_id';
comment on column lake.raw.fred.catalog.category_children.name is
    'Not unique (MSAs 52 times): identify a category by id or its path';
comment on column lake.raw.fred.catalog.category_children.parent_id is
    'Walk the tree from parent_id = 0; the root has no row or name';
comment on column lake.raw.fred.catalog.category_children.notes is
    'Null on nearly every category; navigate by name and path instead';
comment on column lake.raw.fred.catalog.category_children.dd_effective_date is
    'UTC date of dd_as_at_date, as the catalog states no period; not run date';
comment on column lake.raw.fred.catalog.category_children.dd_as_at_date is
    'When FRED generated the page, can be after dd_sourced_at; bound backtests by it';
comment on column lake.raw.fred.catalog.category_children.dd_sourced_at is
    'Names the crawl: one run start for all rows, kept on resume, not fetch time';

-- lake.raw.fred.catalog.category_series (V15)
comment on column lake.raw.fred.catalog.category_series.category_id is
    'Direct filings only, never 0; walk category_children to cover a topic';
comment on column lake.raw.fred.catalog.category_series.id is
    'Repeats once per category filed, up to 8; count series with distinct';
comment on column lake.raw.fred.catalog.category_series.realtime_start is
    'Request vintage, not when a series starts; that is observation_start';
comment on column lake.raw.fred.catalog.category_series.realtime_end is
    'Equals realtime_start on every row; kept to land FRED''s item as sent';
comment on column lake.raw.fred.catalog.category_series.title is
    'Shared by SA and NSA variants; its (DISCONTINUED) tag is unreliable';
comment on column lake.raw.fred.catalog.category_series.observation_start is
    'First period, dated by its first day; the string compares as a date';
comment on column lake.raw.fred.catalog.category_series.observation_end is
    'Paged later than release_series and can differ; read it from that table';
comment on column lake.raw.fred.catalog.category_series.frequency is
    'Filter on this; the qualifier says which day of a period is observed';
comment on column lake.raw.fred.catalog.category_series.frequency_short is
    'Display code only: SA means semiannual here, 10 Year has two codes';
comment on column lake.raw.fred.catalog.category_series.units is
    'Group by this before comparing values; indexes name their base period';
comment on column lake.raw.fred.catalog.category_series.units_short is
    'Display label; drifts from units in case and typos, so group on units';
comment on column lake.raw.fred.catalog.category_series.seasonal_adjustment is
    'Filter one adjustment or SA and NSA variants of a measure double count';
comment on column lake.raw.fred.catalog.category_series.seasonal_adjustment_short is
    'Display code; some annual-rate series are coded SA, so filter long form';
comment on column lake.raw.fred.catalog.category_series.last_updated is
    'Paged later than release_series and can differ; read it from that table';
comment on column lake.raw.fred.catalog.category_series.popularity is
    'Picks among SA, NSA and other variants of one concept; FRED sorts by it';
comment on column lake.raw.fred.catalog.category_series.group_popularity is
    'Ranks concepts rather than variants: one value across a series group';
comment on column lake.raw.fred.catalog.category_series.notes is
    'Source''s own account of the measure; often boilerplate for a release';
comment on column lake.raw.fred.catalog.category_series.dd_effective_date is
    'UTC date of dd_as_at_date, as the catalog states no period; not run date';
comment on column lake.raw.fred.catalog.category_series.dd_as_at_date is
    'When FRED generated the page, can be after dd_sourced_at; bound backtests by it';
comment on column lake.raw.fred.catalog.category_series.dd_sourced_at is
    'Names the crawl: one run start for all rows, kept on resume, not fetch time';

-- lake.raw.fred.catalog.release_series (V15)
comment on column lake.raw.fred.catalog.release_series.release_id is
    'The series'' only release; joins releases.id to group by publication';
comment on column lake.raw.fred.catalog.release_series.id is
    'Series key for series/observations and every catalog join; unique here';
comment on column lake.raw.fred.catalog.release_series.realtime_start is
    'Request vintage, not when a series starts; that is observation_start';
comment on column lake.raw.fred.catalog.release_series.realtime_end is
    'Equals realtime_start on every row; kept to land FRED''s item as sent';
comment on column lake.raw.fred.catalog.release_series.title is
    'Shared by SA and NSA variants; its (DISCONTINUED) tag is unreliable';
comment on column lake.raw.fred.catalog.release_series.observation_start is
    'First period, dated by its first day; the string compares as a date';
comment on column lake.raw.fred.catalog.release_series.observation_end is
    'Judge liveness against frequency; projections run past the run date';
comment on column lake.raw.fred.catalog.release_series.frequency is
    'Filter on this; the qualifier says which day of a period is observed';
comment on column lake.raw.fred.catalog.release_series.frequency_short is
    'Display code only: SA means semiannual here, 10 Year has two codes';
comment on column lake.raw.fred.catalog.release_series.units is
    'Group by this before comparing values; indexes name their base period';
comment on column lake.raw.fred.catalog.release_series.units_short is
    'Display label; drifts from units in case and typos, so group on units';
comment on column lake.raw.fred.catalog.release_series.seasonal_adjustment is
    'Filter one adjustment or SA and NSA variants of a measure double count';
comment on column lake.raw.fred.catalog.release_series.seasonal_adjustment_short is
    'Display code; some annual-rate series are coded SA, so filter long form';
comment on column lake.raw.fred.catalog.release_series.last_updated is
    'Latest revision, not liveness; US Central text, cast before comparing';
comment on column lake.raw.fred.catalog.release_series.popularity is
    'Picks among SA, NSA and other variants of one concept; FRED sorts by it';
comment on column lake.raw.fred.catalog.release_series.group_popularity is
    'Ranks concepts rather than variants: one value across a series group';
comment on column lake.raw.fred.catalog.release_series.notes is
    'Source''s own account of the measure; often boilerplate for a release';
comment on column lake.raw.fred.catalog.release_series.dd_effective_date is
    'UTC date of dd_as_at_date, as the catalog states no period; not run date';
comment on column lake.raw.fred.catalog.release_series.dd_as_at_date is
    'When FRED generated the page, can be after dd_sourced_at; bound backtests by it';
comment on column lake.raw.fred.catalog.release_series.dd_sourced_at is
    'Names the crawl: one run start for all rows, kept on resume, not fetch time';

-- lake.raw.fred.catalog.releases (V15)
comment on column lake.raw.fred.catalog.releases.id is
    'Release key: joins release_series.release_id and source_releases.id';
comment on column lake.raw.fred.catalog.releases.realtime_start is
    'Request vintage, not when a series starts; that is observation_start';
comment on column lake.raw.fred.catalog.releases.realtime_end is
    'Equals realtime_start on every row; kept to land FRED''s item as sent';
comment on column lake.raw.fred.catalog.releases.name is
    'Unique label to search by; other tables carry only the id, so join on that';
comment on column lake.raw.fred.catalog.releases.press_release is
    'Kept as sent though its meaning is unverified; FRED only sorts by it';
comment on column lake.raw.fred.catalog.releases.link is
    'Website to read further; null where FRED omits it, never empty';
comment on column lake.raw.fred.catalog.releases.notes is
    'Free-text description; null where FRED sent none, never empty';
comment on column lake.raw.fred.catalog.releases.dd_effective_date is
    'UTC date of dd_as_at_date, as the catalog states no period; not run date';
comment on column lake.raw.fred.catalog.releases.dd_as_at_date is
    'When FRED generated the page, can be after dd_sourced_at; bound backtests by it';
comment on column lake.raw.fred.catalog.releases.dd_sourced_at is
    'Names the crawl: one run start for all rows, kept on resume, not fetch time';

-- lake.raw.fred.catalog.source_releases (V15)
comment on column lake.raw.fred.catalog.source_releases.source_id is
    'Request id, not a FRED field: joins sources.id, a series'' only path there';
comment on column lake.raw.fred.catalog.source_releases.id is
    'Joins releases.id; a release repeats once per co-source, up to 4 rows';
comment on column lake.raw.fred.catalog.source_releases.realtime_start is
    'Request vintage, not when a series starts; that is observation_start';
comment on column lake.raw.fred.catalog.source_releases.realtime_end is
    'Equals realtime_start on every row; kept to land FRED''s item as sent';
comment on column lake.raw.fred.catalog.source_releases.name is
    'Same as releases.name; repeats once per co-source, so count distinct id';
comment on column lake.raw.fred.catalog.source_releases.press_release is
    'Kept as sent though its meaning is unverified; FRED only sorts by it';
comment on column lake.raw.fred.catalog.source_releases.link is
    'Website to read further; null where FRED omits it, never empty';
comment on column lake.raw.fred.catalog.source_releases.notes is
    'Free-text description; null where FRED sent none, never empty';
comment on column lake.raw.fred.catalog.source_releases.dd_effective_date is
    'UTC date of dd_as_at_date, as the catalog states no period; not run date';
comment on column lake.raw.fred.catalog.source_releases.dd_as_at_date is
    'When FRED generated the page, can be after dd_sourced_at; bound backtests by it';
comment on column lake.raw.fred.catalog.source_releases.dd_sourced_at is
    'Names the crawl: one run start for all rows, kept on resume, not fetch time';

-- lake.raw.fred.catalog.sources (V15)
comment on column lake.raw.fred.catalog.sources.id is
    'Source key: joins source_releases.source_id to reach a series'' sources';
comment on column lake.raw.fred.catalog.sources.realtime_start is
    'Request vintage, not when a series starts; that is observation_start';
comment on column lake.raw.fred.catalog.sources.realtime_end is
    'Equals realtime_start on every row; kept to land FRED''s item as sent';
comment on column lake.raw.fred.catalog.sources.name is
    'Publisher to search by, some written Last, First; join on id instead';
comment on column lake.raw.fred.catalog.sources.link is
    'Website to read further; null where FRED omits it, never empty';
comment on column lake.raw.fred.catalog.sources.notes is
    'Free-text description; null where FRED sent none, never empty';
comment on column lake.raw.fred.catalog.sources.dd_effective_date is
    'UTC date of dd_as_at_date, as the catalog states no period; not run date';
comment on column lake.raw.fred.catalog.sources.dd_as_at_date is
    'When FRED generated the page, can be after dd_sourced_at; bound backtests by it';
comment on column lake.raw.fred.catalog.sources.dd_sourced_at is
    'Names the crawl: one run start for all rows, kept on resume, not fetch time';

-- lake.raw.fred.series.observations (V16)
comment on column lake.raw.fred.series.observations.series_id is
    'Series asked for, which FRED omits; joins series.id and the catalog''s id';
comment on column lake.raw.fred.series.observations.realtime_start is
    'Vintage; bound it for as-of-day backtests; null where ALFRED holds no vintages';
comment on column lake.raw.fred.series.observations.date is
    'Period the value describes, not when it was known; that is realtime_start';
comment on column lake.raw.fred.series.observations.value is
    'Kept as FRED''s string so ''.'' (missing or withdrawn) survives; try_cast it';
comment on column lake.raw.fred.series.observations.dd_effective_date is
    'Typed copy of date, for range filters and joins with other datasets';
comment on column lake.raw.fred.series.observations.dd_as_at_date is
    'Mostly FRED''s last update of the series; never the vintage, use realtime_start';
comment on column lake.raw.fred.series.observations.dd_sourced_at is
    'Latest wins a repeated vintage; the only as-at clock where ALFRED has none';

-- lake.raw.fred.series.release (V16)
comment on column lake.raw.fred.series.release.series_id is
    'Series asked for, which FRED omits; joins series.id and the catalog''s id';
comment on column lake.raw.fred.series.release.id is
    'Release that carried the series then; the catalog''s release_id is only today''s';
comment on column lake.raw.fred.series.release.realtime_start is
    'First day of the interval; null where ALFRED holds no vintages of the series';
comment on column lake.raw.fred.series.release.realtime_end is
    'Last day, inclusive; 9999-12-31 marks the release carrying the series today';
comment on column lake.raw.fred.series.release.name is
    'Name as it was then; a rename starts a new row for the same release id';
comment on column lake.raw.fred.series.release.press_release is
    'Kept as sent; FRED does not document its meaning, so do not filter on a guess';
comment on column lake.raw.fred.series.release.link is
    'Release page as it was over the interval; null where FRED omits it';
comment on column lake.raw.fred.series.release.notes is
    'Release notes as they were then; a change starts a new row, null if omitted';
comment on column lake.raw.fred.series.release.dd_effective_date is
    'Only the UTC day of dd_as_at_date, as these rows name no period of their own';
comment on column lake.raw.fred.series.release.dd_as_at_date is
    'When FRED generated the response; can postdate dd_sourced_at, never a vintage';
comment on column lake.raw.fred.series.release.dd_sourced_at is
    'The pull that wrote these rows; each pull replaces them, so it shows staleness';

-- lake.raw.fred.series.series (V16)
comment on column lake.raw.fred.series.series.id is
    'Series key; joins series_id in observations, release, tags and the catalog';
comment on column lake.raw.fred.series.series.realtime_start is
    'First day this version held; join vintages here for units; null if not in ALFRED';
comment on column lake.raw.fred.series.series.realtime_end is
    'Last day this version held, inclusive; 9999-12-31 marks the current one';
comment on column lake.raw.fred.series.series.title is
    'Can change between versions, so label an old vintage from its own row';
comment on column lake.raw.fred.series.series.observation_start is
    'Can predate the first landed date: observations floor at 1600-01-01';
comment on column lake.raw.fred.series.series.observation_end is
    'As it stood when the version ended; only the current row''s is today''s';
comment on column lake.raw.fred.series.series.frequency is
    'Filter on this: it keeps the week''s ending day that dates are stamped with';
comment on column lake.raw.fred.series.series.frequency_short is
    'Coarse code; SA here means semiannual and 10 Year has two codes, avoid it';
comment on column lake.raw.fred.series.series.units is
    'Can change between vintages; read each vintage with the version that held';
comment on column lake.raw.fred.series.series.units_short is
    'Short label for axes; changes with units, so take it from the same version';
comment on column lake.raw.fred.series.series.seasonal_adjustment is
    'Can change between versions; check it before comparing old and new vintages';
comment on column lake.raw.fred.series.series.seasonal_adjustment_short is
    'Coarse code; some SAAR series are coded SA, so filter on the long form';
comment on column lake.raw.fred.series.series.last_updated is
    'Only time of day FRED gives for an update; ended versions keep their own';
comment on column lake.raw.fred.series.series.popularity is
    'Today''s on every row, ended versions too; never a historical ranking';
comment on column lake.raw.fred.series.series.notes is
    'Source caveats as they stood in this version; null where FRED omits them';
comment on column lake.raw.fred.series.series.dd_effective_date is
    'Only the UTC day of dd_as_at_date, as these rows name no period of their own';
comment on column lake.raw.fred.series.series.dd_as_at_date is
    'Mostly FRED''s last update of the series; never the vintage, use realtime_start';
comment on column lake.raw.fred.series.series.dd_sourced_at is
    'The pull that wrote these rows; each pull replaces them, so it shows staleness';

-- lake.raw.fred.series.tags (V16)
comment on column lake.raw.fred.series.tags.series_id is
    'Series asked for, which FRED omits; joins series.id and the catalog''s id';
comment on column lake.raw.fred.series.tags.name is
    'Tag key with series_id, as FRED tags have no id; free text with spaces';
comment on column lake.raw.fred.series.tags.group_id is
    'Picks tags by kind (geo, freq, src); cc is the licence class the catalog lacks';
comment on column lake.raw.fred.series.tags.notes is
    'FRED sends both null and '''' for no notes, so test for both';
comment on column lake.raw.fred.series.tags.created is
    'Kept as FRED''s text with a -05 or -06 offset; parse it before comparing';
comment on column lake.raw.fred.series.tags.popularity is
    'The tag''s, not the series''; the same on every row of one name';
comment on column lake.raw.fred.series.tags.dd_effective_date is
    'Only the UTC day of dd_as_at_date, as these rows name no period of their own';
comment on column lake.raw.fred.series.tags.dd_as_at_date is
    'When FRED generated the response; can postdate dd_sourced_at, never a vintage';
comment on column lake.raw.fred.series.tags.dd_sourced_at is
    'The pull that wrote these rows; each pull replaces them, so it shows staleness';

-- lake.data.fred.series.observations (V18)
comment on column lake.data.fred.series.observations.series_id is
    'Join key to meta for titles, current units, release and licence';
comment on column lake.data.fred.series.observations.date is
    'Period label, not an event day: months sit on the 1st, fiscal years on their end';
comment on column lake.data.fred.series.observations.units is
    'Units as of this vintage; a rebased series mixes units across its rows';
comment on column lake.data.fred.series.observations.seasonal_adjustment_short is
    'SA or NSA as of this vintage; it can switch within one series'' history';
comment on column lake.data.fred.series.observations.value is
    'Null is FRED''s dot (holiday, unpublished or withdrawn); do not fill with zero';
comment on column lake.data.fred.series.observations.latest is
    'Filter true for today''s values, or every past revision double counts';
comment on column lake.data.fred.series.observations.as_at_basis is
    'Says if dd_as_at_date is a real publication date or only an upper bound';
comment on column lake.data.fred.series.observations.dd_effective_date is
    'Equals date; kept so lineage queries work alike on every lake table';
comment on column lake.data.fred.series.observations.dd_as_at_date is
    'Published by then, 00:00 Chicago; bound it so backtests see no later data';
comment on column lake.data.fred.series.observations.dd_sourced_at is
    'Which scrape run fetched the value, for audits; not when it was published';

-- lake.data.fred.series.meta (V19)
comment on column lake.data.fred.series.meta.series_id is
    'Join key to observations and raw series; unique here, the build asserts it';
comment on column lake.data.fred.series.meta.title is
    'Current title only; DISCONTINUED in it is FRED''s, older titles in versions';
comment on column lake.data.fred.series.meta.units is
    'Current units only; older observations may be in others, check versions';
comment on column lake.data.fred.series.meta.units_short is
    'Compact current units for chart axes; older rows may differ, see versions';
comment on column lake.data.fred.series.meta.frequency is
    'Spacing of observation dates; how often data lands is release_periodicity';
comment on column lake.data.fred.series.meta.frequency_short is
    'Code to filter on by spacing; not how often new values are published';
comment on column lake.data.fred.series.meta.seasonal_adjustment is
    'Compare like with like, SA to SA; current only, older rows may differ';
comment on column lake.data.fred.series.meta.seasonal_adjustment_short is
    'Short SA or NSA code to filter on; current only, older rows may differ';
comment on column lake.data.fred.series.meta.last_updated is
    'Spots stale or dead series; FRED''s stamp as of the pull, not a vintage';
comment on column lake.data.fred.series.meta.popularity is
    'Ranks series by FRED usage, 0 to 100, to pick headline ones; as of the pull';
comment on column lake.data.fred.series.meta.group_popularity is
    'Catalog ranking to sort by; joined on series_id alone, may be another release''s';
comment on column lake.data.fred.series.meta.licence is
    'Filters on FRED''s cc tag without unnesting fred_tags; unstated if none';
comment on column lake.data.fred.series.meta.release_id is
    'Join key to the current release in raw and catalog; earlier: release_history';
comment on column lake.data.fred.series.meta.release_name is
    'Readable label of the current release; earlier ones are in release_history';
comment on column lake.data.fred.series.meta.first_date is
    'Start of usable history in the lake; may precede FRED''s observation_start';
comment on column lake.data.fred.series.meta.last_date is
    'Last period with a value; can be in the future where a rate is set ahead';
comment on column lake.data.fred.series.meta.latest_values is
    'Non-null latest values; size a series or spot gaps without scanning rows';
comment on column lake.data.fred.series.meta.observation_start is
    'FRED''s start; later than first_date once FRED trims history the lake keeps';
comment on column lake.data.fred.series.meta.observation_end is
    'FRED''s end; a gap from last_date flags drift between FRED and the lake';
comment on column lake.data.fred.series.meta.releases is
    'Gauges revision churn; counts vintage days, so excludes the first vintage';
comment on column lake.data.fred.series.meta.recent_releases is
    'Last 13 publication days, ascending; schedules backtests on real releases';
comment on column lake.data.fred.series.meta.release_periodicity is
    'Publication cadence, not observation spacing; a heuristic, none under two';
comment on column lake.data.fred.series.meta.versions is
    'Labels in force at any past date; units change, so old values need them';
comment on column lake.data.fred.series.meta.notes is
    'Notes over time to explain breaks; a gap is no notes then, [] never any';
comment on column lake.data.fred.series.meta.release_history is
    'Which release carried the series when; links old vintages to their release';
comment on column lake.data.fred.series.meta.sources is
    'Agencies behind the current release, for citation; link and notes nullable';
comment on column lake.data.fred.series.meta.categories is
    'Groups series by FRED''s category tree; path names from the root''s child';
comment on column lake.data.fred.series.meta.fred_tags is
    'Filters by geography, source or frequency tag without a catalog join';
comment on column lake.data.fred.series.meta.tags is
    'Placeholder, always []; a tag written by hand is erased by the next build';
comment on column lake.data.fred.series.meta.as_at_basis is
    'Says if dd_as_at_date is a true vintage or only an upper bound; check it';
comment on column lake.data.fred.series.meta.dd_effective_date is
    'Last period FRED dates; past last_date where the last value was withdrawn';
comment on column lake.data.fred.series.meta.dd_as_at_date is
    'Latest publication of any value; bound it so backtests see no later data';
comment on column lake.data.fred.series.meta.dd_sourced_at is
    'Last scrape run that downloaded a value; not the later metadata pull';
