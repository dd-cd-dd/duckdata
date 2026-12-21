/**
 * Home buyers in 2025 by age and sex: originated first-lien home-purchase loans on an
 * owner-occupied, site-built home of 1 to 4 units. Loans to a man and a woman together ("Joint") are
 * left out, as are the 94 with no age. The age is the first applicant's. Kept as an extract because
 * the query takes some 765 range requests (75 MiB), too slow for a page. Each row is the age band,
 * then loans and median income (dollars) for women, then the same two for men; the lake's names for
 * the end bands are '<25' and '>74'. From the lake:
 *
 * select a.age_band, l.derived_sex as sex, count(*)::int as loans,
 *   median(u.income_dollars)::double as median_income
 * from lake.data.ffiec.hmda.loans l
 * join lake.data.ffiec.hmda.underwriting u on u.activity_year = 2025 and u.loan_id = l.loan_id
 * join lake.data.ffiec.hmda.applicants a on a.activity_year = 2025 and a.loan_id = l.loan_id and a.applicant_role = 'applicant'
 * join lake.data.ffiec.hmda.subject_properties p on p.activity_year = 2025 and p.loan_id = l.loan_id
 * where l.activity_year = 2025 and l.action_taken = 'originated' and l.loan_purpose = 'home_purchase'
 *   and l.lien_status = 'first_lien' and l.derived_sex in ('Female', 'Male')
 *   and not coalesce(l.business_or_commercial_purpose, false) and not coalesce(l.reverse_mortgage, false)
 *   and not coalesce(l.open_end_line_of_credit, false)
 *   and p.occupancy_type = 'principal_residence' and p.construction_method = 'site_built' and p.total_units between 1 and 4
 *   and p.state_code not in ('PR', 'GU', 'VI', 'AS', 'MP') and u.income_dollars > 0
 *   and a.age_band <> 'not_applicable'
 * group by 1, 2
 * order by 1, 2
 */
export const HOME_BUYERS: readonly (readonly [
  age: string,
  womenLoans: number,
  womenIncome: number,
  menLoans: number,
  menIncome: number,
])[] = [
  ["Under 25", 34382, 65000, 86478, 69000],
  ["25 to 34", 170026, 85000, 325579, 93000],
  ["35 to 44", 154310, 98000, 251233, 119000],
  ["45 to 54", 108701, 98000, 143784, 125000],
  ["55 to 64", 76662, 90000, 88667, 116000],
  ["65 to 74", 41105, 78000, 35913, 95000],
  ["Over 74", 13137, 73000, 11351, 86000],
];
