/**
 * Home buyers in 2025 by state and sex: originated first-lien home-purchase loans on an
 * owner-occupied, site-built home of 1 to 4 units. Loans to a man and a woman together ("Joint") are
 * left out. Kept as an extract because the query takes some 450 range requests (93 MiB), too slow
 * for a page. Each row is the state, then loans, median income and median home value (dollars) for
 * women, then the same three for men. From the lake:
 *
 * select p.state_code as state, l.derived_sex as sex, count(*)::int as loans,
 *   median(u.income_dollars)::double as median_income,
 *   median(p.property_value_midpoint)::double as median_value
 * from lake.data.ffiec.hmda.loans l
 * join lake.data.ffiec.hmda.underwriting u on u.activity_year = 2025 and u.loan_id = l.loan_id
 * join lake.data.ffiec.hmda.subject_properties p on p.activity_year = 2025 and p.loan_id = l.loan_id
 * where l.activity_year = 2025 and l.action_taken = 'originated' and l.loan_purpose = 'home_purchase'
 *   and l.lien_status = 'first_lien' and l.derived_sex in ('Female', 'Male')
 *   and not coalesce(l.business_or_commercial_purpose, false) and not coalesce(l.reverse_mortgage, false)
 *   and not coalesce(l.open_end_line_of_credit, false)
 *   and p.occupancy_type = 'principal_residence' and p.construction_method = 'site_built' and p.total_units between 1 and 4
 *   and p.state_code not in ('PR', 'GU', 'VI', 'AS', 'MP') and u.income_dollars > 0
 * group by 1, 2
 * order by 1, 2
 */
export const HOME_BUYERS: readonly (readonly [
  state: string,
  womenLoans: number,
  womenIncome: number,
  womenValue: number,
  menLoans: number,
  menIncome: number,
  menValue: number,
])[] = [
  ["AK", 1313, 95000, 365000, 2449, 110000, 385000],
  ["AL", 10638, 71000, 255000, 17954, 85000, 275000],
  ["AR", 5854, 69000, 225000, 9333, 80000, 255000],
  ["AZ", 14713, 88000, 405000, 23913, 103000, 425000],
  ["CA", 36903, 140000, 615000, 59943, 159000, 675000],
  ["CO", 12679, 105000, 485000, 19581, 119000, 505000],
  ["CT", 6687, 96000, 365000, 9545, 108000, 395000],
  ["DC", 1403, 135000, 515000, 1399, 164000, 615000],
  ["DE", 2948, 87000, 365000, 3292, 97000, 385000],
  ["FL", 50336, 92000, 355000, 78884, 109000, 385000],
  ["GA", 25705, 89000, 335000, 37075, 102000, 365000],
  ["HI", 1372, 124000, 600000, 2442, 137000, 655000],
  ["IA", 6721, 65000, 215000, 10834, 72000, 215000],
  ["ID", 3122, 89000, 425000, 6102, 100000, 435000],
  ["IL", 25079, 82000, 265000, 36959, 95000, 305000],
  ["IN", 16055, 68000, 245000, 26738, 78000, 255000],
  ["KS", 5025, 72000, 245000, 8729, 80000, 255000],
  ["KY", 8596, 70000, 245000, 13540, 78000, 255000],
  ["LA", 7792, 70000, 235000, 11377, 86000, 255000],
  ["MA", 10626, 116000, 525000, 13969, 134000, 565000],
  ["MD", 14365, 105000, 395000, 17025, 115000, 425000],
  ["ME", 2496, 89000, 365000, 3577, 94000, 355000],
  ["MI", 19431, 72000, 235000, 32466, 83000, 265000],
  ["MN", 12297, 84000, 315000, 17565, 88000, 325000],
  ["MO", 13473, 71000, 245000, 20588, 79000, 255000],
  ["MS", 4927, 68000, 235000, 7527, 82000, 255000],
  ["MT", 1500, 88000, 395000, 2570, 99000, 395000],
  ["NC", 25703, 86000, 335000, 38759, 99000, 355000],
  ["ND", 1052, 73000, 265000, 2530, 85000, 285000],
  ["NE", 3502, 75000, 265000, 6076, 81000, 265000],
  ["NH", 2011, 110000, 445000, 3546, 120000, 475000],
  ["NJ", 12760, 117000, 465000, 19985, 140000, 535000],
  ["NM", 3590, 83000, 325000, 5122, 94000, 325000],
  ["NV", 6407, 97000, 435000, 10095, 110000, 445000],
  ["NY", 21985, 109000, 375000, 30569, 123000, 435000],
  ["OH", 24596, 72000, 235000, 39745, 80000, 255000],
  ["OK", 7170, 70000, 235000, 12347, 81000, 245000],
  ["OR", 7193, 103000, 455000, 9300, 110000, 465000],
  ["PA", 22212, 78000, 265000, 33526, 86000, 285000],
  ["RI", 1889, 104000, 445000, 2525, 113000, 465000],
  ["SC", 15758, 78000, 295000, 22922, 91000, 330000],
  ["SD", 1391, 72000, 285000, 2470, 80000, 295000],
  ["TN", 14223, 80000, 335000, 23488, 94000, 355000],
  ["TX", 55366, 90000, 315000, 101905, 107000, 335000],
  ["UT", 4945, 94000, 465000, 11369, 114000, 495000],
  ["VA", 18345, 95000, 375000, 28754, 109000, 405000],
  ["VT", 889, 92000, 355000, 1066, 100000, 365000],
  ["WA", 11832, 115000, 515000, 19149, 133000, 565000],
  ["WI", 9683, 76000, 275000, 15494, 82000, 285000],
  ["WV", 2967, 67000, 225000, 4998, 80500, 245000],
  ["WY", 840, 77000, 325000, 1941, 92000, 325000],
];
