# BLS: Bureau of Labor Statistics

The Bureau of Labor Statistics (<https://www.bls.gov/>) is the statistical agency of the U.S. Department of Labor, founded in 1884, and the principal federal agency measuring labor market activity, working conditions and price changes. It produces employment and unemployment figures (the monthly Employment Situation), wages and compensation, consumer and producer price indexes, productivity, and workplace injury statistics. Its numbers come from sample surveys of households and establishments and from administrative records, chiefly the unemployment insurance tax reports that employers file with the states; several programs are run jointly with the state workforce agencies. Estimates are published on a fixed release calendar, and many are later revised or benchmarked to fuller counts. This lake holds four of its establishment-based employment and wage datasets: CES, OEWS, QCEW and SAE. Their clean tables are `duckdata.data.bls.<dataset>.<table>`.

To inspect a table, use `describe duckdata.<layer>.bls.<dataset>.<table>`: `information_schema` and `duckdb_tables()` report only the last schema segment, so the raw and data tables of a dataset look like one table (`oews.series` shows both). `duckdb_schemas()` keeps the full path in its `parent_schema` column.

- [CES](#ces-current-employment-statistics-national): monthly national payroll jobs, hours and earnings by industry
- [OEWS](#oews-occupational-employment-and-wage-statistics): annual employment and wages by occupation, area and industry
- [QCEW](#qcew-quarterly-census-of-employment-and-wages): quarterly establishments, employment and wages from UI records, down to county
- [SAE](#sae-state-and-metro-area-employment-hours-and-earnings): monthly payroll jobs, hours and earnings for states and metro areas

## CES: Current Employment Statistics (national)

The monthly BLS payroll survey behind the "nonfarm payrolls" figure: jobs, hours and earnings by industry, United States only (states and metros are [SAE](sae/README.md)). Overview and quirks: [ces/README.md](ces/README.md); derivation rules: [ces/clean_tables.md](ces/clean_tables.md).

### Clean Data: `monthly`
One row per (`date`, `industry_code`, `seasonally_adjusted`): employment in jobs, women and production-employee counts, weekly hours, hourly and weekly earnings (nominal and real), aggregate hours and payrolls. 808,868 rows, 850 industries, 1939-01 to 2026-10; most industries start in 1990, all-employee hours and earnings in March 2006.

[Knowledge Base](ces/ces_clean_data_dictionary.md#duckdatadatablscesmonthly)

### Clean Data: `annual`
One row per (`year`, `industry_code`): BLS's own annual averages of the same measures, not seasonally adjusted, complete years only. 33,152 rows, 1939 to 2025. Hours and earnings are weighted averages, so they cannot be rebuilt by averaging `monthly`.

[Knowledge Base](ces/ces_clean_data_dictionary.md#duckdatadatablscesannual)

### Clean Data: `diffusion`
One row per (`date`, `industry_code`) for total private and manufacturing only: the percent of industries with rising employment (plus half of those unchanged) over 1, 3, 6 and 12 months. Above 50 means more industries adding jobs than cutting. 860 rows, 1991-01 to 2026-10.

[Knowledge Base](ces/ces_clean_data_dictionary.md#duckdatadatablscesdiffusion)

### Clean Data: `collection_rates`
One row per month: the percent of the survey sample collected by the first, second and third closing, and the total private response rate (from 2009-04). Describes the survey, not the economy. 550 rows, 1981-01 to 2026-10.

[Knowledge Base](ces/ces_clean_data_dictionary.md#duckdatadatablscescollection_rates)

### Key details
- **Sample survey, not a count.** About 119,000 businesses and agencies, benchmarked every year to QCEW. The 90% confidence interval on the monthly change in total nonfarm is about +/-122,000 ([reliability](ces/methodology_and_comparability.md#estimation-seasonal-adjustment-and-reliability)).
- **Jobs, not people.** Nonfarm payroll jobs in the pay period including the 12th; a multiple jobholder is counted once per employer; self-employed, farm and household workers are out. Hours and earnings are private sector only.
- **Lag and updates.** First published about 3 weeks after the reference month; two uploads a month (Employment Situation, then Real Earnings).
- **One vintage, revised in place.** Each build replaces every table. `preliminary` marks the two latest months, which the next two releases revise; each February's benchmark rewrites 21 months unadjusted and 5 years adjusted, with no marker. `dd_as_at_date` is the vintage (2026-11-10 in the lake now) ([revisions](ces/methodology_and_comparability.md#revisions)).
- **The latest month is partial.** 2026-10 has 175 industries per adjustment against 850 for 2026-09: detailed industries arrive a month late. An absent row means not yet published.
- **No suppression.** Nulls mean the measure is not published for that industry or period. Real earnings for October 2025 are permanently null (2025 lapse in appropriations), and 2025 annual real earnings are 11-month averages (`real_earnings_omit_october`).
- **Trap: double counting.** Industries overlap. Only `display_level = 2` (the 11 supersectors) sums to total nonfarm (`industry_code = '00000000'`); an unfiltered sum is over 13x too high.
- **Trap: adjustment.** Always filter `seasonally_adjusted`; the two are estimates of the same jobs. `annual` is unadjusted only.
- **Trap: averages.** Only job counts add across industries. Read hours and earnings from the aggregate's own row; all-employee and `production_` real earnings use different deflators (CPI-U, CPI-W) and are not comparable in level.
- `industry_code` is CES's 8-digit code, not NAICS. Joins to QCEW and OEWS go through `naics_code` / `naics_text` ([joins](ces/clean_tables.md#joins)).

### Usage
How many jobs did the economy add each month over the past year, and how broad-based was it?

```sql
attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only);

select m.date,
       m.employment,
       m.employment - lag(m.employment) over (order by m.date) as change_1m,
       d.diffusion_index_1_month as private_diffusion_1m,
       m.preliminary
from duckdata.data.bls.ces.monthly m
left join duckdata.data.bls.ces.diffusion d
  on d.date = m.date and d.industry_code = '05000000'
where m.industry_code = '00000000' and m.seasonally_adjusted
qualify m.date >= (select max(date) from duckdata.data.bls.ces.monthly) - interval 12 month
order by m.date;
```

Which supersectors gained or lost jobs over the last 12 months, and how fast did their hourly earnings grow?

```sql
select industry_name,
       employment,
       employment - lag(employment, 12) over w as change_12m,
       round(100.0 * (employment - lag(employment, 12) over w) / lag(employment, 12) over w, 2) as pct_12m,
       round(100.0 * avg_hourly_earnings / lag(avg_hourly_earnings, 12) over w - 100, 2) as hourly_earnings_pct_12m
from duckdata.data.bls.ces.monthly
where display_level = 2 and seasonally_adjusted
window w as (partition by industry_code order by date)
qualify date = (select max(date) from duckdata.data.bls.ces.monthly)
order by change_12m desc;
```

The 11 rows sum to total nonfarm. Government has no earnings (null).

Where did hourly pay beat inflation between 2019 and 2025?

```sql
select industry_name,
       max(avg_hourly_earnings) filter (year = 2025) as hourly_2025,
       round(100 * (max(avg_hourly_earnings) filter (year = 2025)
                  / max(avg_hourly_earnings) filter (year = 2019) - 1), 1) as nominal_pct,
       round(100 * (max(real_avg_hourly_earnings) filter (year = 2025)
                  / max(real_avg_hourly_earnings) filter (year = 2019) - 1), 1) as real_pct,
       bool_or(real_earnings_omit_october) as real_2025_is_11_months
from duckdata.data.bls.ces.annual
where display_level = 2 and year in (2019, 2025) and avg_hourly_earnings is not null
group by industry_name
order by real_pct desc;
```

## OEWS: Occupational Employment and Wage Statistics

Annual employment and wage estimates by occupation (SOC), for the nation, industries, owners, states and metro/nonmetro areas. Overview and quirks: [oews/README.md](oews/README.md); derivation rules: [oews/clean_tables.md](oews/clean_tables.md).

### Clean Data: `national_occupation`
One row per (`year`, `occupation_code`): the nation, all industries, all owners. Measures are `employment`, its RSE, and hourly and annual wages (mean, p10, p25, median, p75, p90) with top-coding flags. May 2011 to May 2025, 20,149 rows.

[Knowledge Base](oews/oews_clean_data_dictionary.md#duckdatadatablsoewsnational_occupation)

### Clean Data: `national_industry`
One row per (`year`, `naics_code`, `occupation_code`): the national staffing pattern of each industry, with the same measures plus `pct_of_industry_employment`. Industries nest (`industry_level`: sector to naics6). May 2011 to May 2025, 2,229,923 rows.

[Knowledge Base](oews/oews_clean_data_dictionary.md#duckdatadatablsoewsnational_industry)

### Clean Data: `national_ownership`
One row per (`year`, `naics_code`, `ownership`, `occupation_code`): national employment and wages by owner (private, government, federal, state, local) for all industries (`000000`), and by private, state and local owner for 12 education and hospital industries. May 2011 to May 2025, 285,014 rows.

[Knowledge Base](oews/oews_clean_data_dictionary.md#duckdatadatablsoewsnational_ownership)

### Clean Data: `state` / `metro` / `metro_division` / `nonmetro`
One row per (`year`, area, `occupation_code`), all industries. The shared measures plus `employment_per_1000_jobs` and `location_quotient`. `state` has 54 areas (states, DC, three territories). May 2011 to May 2025; `metro_division` ends at May 2017. 559,114 / 2,175,496 / 136,948 / 757,298 rows.

[Knowledge Base](oews/oews_clean_data_dictionary.md#duckdatadatablsoewsstate) ([area columns](oews/oews_clean_data_dictionary.md#duckdatadatablsoewsmetro-metro_division-nonmetro))

### Clean Data: `series`
The current BLS `time.series` release in long form: one row per (`series_id`, `year`), with `measure`, `value` and `value_status`. Holds May 2025 only (6,023,970 rows), across every area type, industry and owner. It is the only table that says why a value is missing.

[Knowledge Base](oews/oews_clean_data_dictionary.md#duckdatadatablsoewsseries)

### Key details
- **Modeled survey estimate, not a count.** Each May estimate pools six semiannual panels over three years, benchmarked to QCEW employment; consecutive years share four panels. Sampling error is in the `*_rse_pct` columns (mean wage only, none for percentiles).
- **Scope.** Wage-and-salary jobs, not persons; excludes the self-employed, the military and NAICS 111, 112 and 814. Wages are straight-time pay; annual wages are hourly x 2,080.
- **Annual, about a year behind.** `year` is the May reference year. May 2025 was published 2026-05-15. BLS re-posts every year's file at each release.
- **Missing data is null, never 0.** A null measure means suppressed, not applicable (paid in the other unit) or top-coded. In `metro` for 2025, `employment` is null on 2,939 of 150,023 rows. Only `series.value_status` tells suppressed from not applicable.
- **Top-coding.** Through 2024 a wage at or above the year's ceiling is null with `hourly_wages_top_coded` / `annual_wages_top_coded` true, so the best-paid occupations sort last unless you order by the flag. In 2025 the flags are rare (none in `national_occupation`).
- **Trap: comparing years.** BLS does not encourage time-series use. Only compare years that share a `methodology_code` (for example `M22`, 2022-2024), and for metro and nonmetro areas an `area_vintage`. See [comparability](oews/methodology_and_comparability.md).
- **Trap: double counting.** A total is a row, not a sum. Filter `occupation_group` and `industry_level` before adding; under `naics_code = '000000'`, `government` already contains `federal`, `state` and `local`; `metro_division` rows lie inside `metro` rows. `employment = 99999` (31 rows, 2011-2013) is a BLS placeholder. See [what adds up](oews/clean_tables.md#using-the-tables).

### Usage
How did median pay move from 2022 to 2024 in the ten largest occupations (one methodology panel)?

```sql
attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only);

select occupation_code, occupation_name,
       max(employment) filter (year = 2024) as employment_2024,
       max(annual_median_wage) filter (year = 2022) as median_2022,
       max(annual_median_wage) filter (year = 2024) as median_2024,
       round(100 * (median_2024 / median_2022 - 1), 1) as pct_change
from duckdata.data.bls.oews.national_occupation
where methodology_code = 'M22' and occupation_group = 'detailed'
group by all
order by employment_2024 desc
limit 10;
```

Which metros are most specialised in software developers, and what do they pay?

```sql
select metro_name, employment, location_quotient, annual_median_wage
from duckdata.data.bls.oews.metro
where year = 2025 and occupation_code = '15-1252' and employment >= 5000
order by location_quotient desc
limit 10;
```

How does registered nurse pay differ between private and public employers?

```sql
select ownership, employment, hourly_median_wage, annual_median_wage
from duckdata.data.bls.oews.national_ownership
where year = 2025 and naics_code = '000000' and occupation_code = '29-1141'
  and ownership in ('private', 'federal', 'state', 'local')  -- 'government' is the sum of the last three
order by employment desc;
```

## QCEW: Quarterly Census of Employment and Wages

Twelve clean tables, one per geography and grain, so that areas within a table never overlap. Overview and quirks: [qcew/README.md](qcew/README.md); derivation and safe-query rules: [qcew/clean_tables.md](qcew/clean_tables.md).

### Clean Data: `national_quarterly` / `state_quarterly` / `county_quarterly` / `msa_quarterly`
One row per quarter, area, ownership (federal, state, local, private, or all) and industry (total down to 6-digit NAICS). Measures: establishments, employment in each of the quarter's three months, total wages, UI-taxable wages, UI contributions, average weekly wage. 1990 Q1 to 2026 Q1; about 624 thousand, 18 million, 315 million and 62 million rows.

[Knowledge Base](qcew/qcew_clean_data_dictionary.md#tables)

### Clean Data: `microsa_quarterly` / `csa_quarterly`
One row per quarter and micropolitan area or combined statistical area: the area's all-ownership, all-industry total only, with the same eight measures. BLS publishes no ownership or industry detail for these area types. 1990 Q1 to 2026 Q1; 542 MicroSAs and 184 CSAs in the latest quarter.

[Knowledge Base](qcew/qcew_clean_data_dictionary.md#tables)

### Clean Data: `national_annual` / `state_annual` / `county_annual` / `msa_annual` / `microsa_annual` / `csa_annual`
Annual averages on the same keys without the quarter: average establishments, average employment, total wages, UI-taxable wages, UI contributions, average weekly wage and average annual pay. 1990 to 2025. BLS publishes these separately, with their own stricter suppression; they are not the four quarters summed.

[Knowledge Base](qcew/qcew_clean_data_dictionary.md#columns)

### Key details
- **Administrative count, not a sample.** Tabulated from employers' unemployment-insurance tax reports, covering about 95% of wage and salary civilian jobs. No sampling error or standard errors. Late reports are imputed without a marker. Excludes the self-employed, railroad workers and the armed forces ([coverage](qcew/methodology_and_comparability.md#source-and-coverage)).
- **Lag and updates.** Released quarterly, about five months after the quarter. The lake holds the 2026-08 release: latest quarter 2026 Q1, latest annual year 2025.
- **Revisions.** A year is revised until the next year's Q1 release. `preliminary` is true on those rows (all of 2026 today). Establishment counts fall 1-2% between first and final publication.
- **Suppression.** A withheld cell keeps its row with every measure null except the establishment count (also null before 2004). 1,708,712 of 2,908,274 county rows are suppressed in 2026 Q1. Before 2001 most suppressed cells are simply absent. A 0 is a real 0.
- **Trap: every level is a row.** `aggregation_level` nests (`total` > `ownership_total` > `domain` > `supersector` > `sector` > `naics3`-`naics6`): always fix it. Read a total from its row, never from a sum of detail, since suppressed children make sums fall short. Never filter `industry_code = '10'` alone.
- **Trap: geography.** National totals exclude Puerto Rico and the Virgin Islands: use `in_us_total` to match. `SS999` "unknown county" rows are real jobs but not counties: drop them with `area_code not like '__999'` before ranking.
- **Trap: comparing years.** NAICS versions change in 2007, 2011, 2017 and 2022. MSA, MicroSA and CSA codes mean different counties across 2012/2013 and 2023/2024. Connecticut's counties become planning regions in 2024. MSA industry detail ends with 2025 Q2 (totals only after). See [comparability](qcew/methodology_and_comparability.md#comparability-over-time).
- **Not seasonally adjusted**, and wages are nominal: compare a quarter with the same quarter a year earlier.
- **Government is an ownership** (`federal`, `state`, `local`), not industry `92`.

### Usage
Which private sectors are adding or losing jobs, latest quarter against a year earlier?

```sql
attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only);

select c.industry_name,
       c.employment_month3 as jobs,
       round(100.0 * (c.employment_month3 - p.employment_month3) / p.employment_month3, 1) as jobs_pct_chg,
       c.avg_weekly_wage,
       c.preliminary
from duckdata.data.bls.qcew.national_quarterly c
join duckdata.data.bls.qcew.national_quarterly p
  on p.date = c.date - interval 1 year
  and p.ownership_code = c.ownership_code
  and p.industry_code = c.industry_code
where c.date = (select max(date) from duckdata.data.bls.qcew.national_quarterly)
  and c.ownership = 'private'
  and c.aggregation_level = 'sector'
order by jobs desc;
```

Which large counties pay the most per job?

```sql
select area_name, avg_employment, avg_annual_pay
from duckdata.data.bls.qcew.county_annual
where year = 2025
  and aggregation_level = 'total'
  and in_us_total
  and area_code not like '__999'
  and avg_employment >= 75000
order by avg_annual_pay desc
limit 10;
```

Where has manufacturing employment grown or shrunk since 2019? A null result means BLS suppressed the state's 2025 cell.

```sql
select area_name,
       max(avg_employment) filter (year = 2019) as jobs_2019,
       max(avg_employment) filter (year = 2025) as jobs_2025,
       round(100.0 * (jobs_2025 - jobs_2019) / jobs_2019, 1) as pct_chg
from duckdata.data.bls.qcew.state_annual
where year in (2019, 2025)
  and ownership = 'private'
  and industry_code = '31-33'
  and in_us_total
group by area_code, area_name
order by pct_chg desc nulls last;
```

## SAE: State and Metro Area Employment, Hours and Earnings

The state and metro half of the BLS payroll survey (CES). Nine clean tables, one per geography and grain so that no table holds overlapping areas. Overview and quirks: [sae/README.md](sae/README.md); derivation rules: [sae/clean_tables.md](sae/clean_tables.md).

### Clean Data: `state_monthly` / `state_annual`
One row per state, industry and month (or year) for the 50 states, DC, Puerto Rico and the Virgin Islands. Jobs unadjusted and seasonally adjusted (monthly only), production-worker jobs, and average weekly hours, hourly and weekly earnings. 1939-01 to 2026-09; annual averages to 2025. 1,829,094 and 149,303 rows.

[Knowledge Base](sae/sae_clean_data_dictionary.md#tables)

### Clean Data: `metro_monthly` / `metro_annual` / `metro_division_monthly` / `metro_division_annual` / `new_york_city_monthly` / `new_york_city_annual`
The same measures for 393 metropolitan statistical areas (387 U.S., 6 Puerto Rico), the 37 metropolitan divisions inside 13 large MSAs, and New York City. All history is on the July 2023 CBSA delineations. From 1949-01 (NYC 1950-01) to 2026-09; `metro_monthly` has 4,353,969 rows.

[Knowledge Base](sae/sae_clean_data_dictionary.md#tables)

### Clean Data: `diffusion_index`
One row per month, `universe` (`states`: 50 states + DC; `msas`: 387 U.S. MSAs) and `span_months` (1, 3, 6, 12). The index is 0 to 100; above 50 means adjusted total nonfarm employment rose in more areas than it fell. Unweighted. 1991-01 to 2026-09, 3,432 rows.

[Knowledge Base](sae/sae_clean_data_dictionary.md#duckdatadatablssaediffusion_index)

### Key details
- **Sample-based estimates, not counts.** About 46% of state and area series come from a small-area model; nothing in the data marks which. No standard errors are in the tables. See [methodology](sae/methodology_and_comparability.md#how-the-estimates-are-made).
- **Reference period and lag.** The pay period including the 12th of the month; first published about 5 weeks later. The lake holds the BLS vintage of 2026-10-20 (`dd_as_at_date`), data through September 2026.
- **Revised in place.** The latest month is `preliminary` and revised a month later; the annual benchmark (with January data) replaces about 21 months of unadjusted and 5 years of adjusted data. Every release restates history, so the lake is one vintage, not first-published values. See [revisions](sae/methodology_and_comparability.md#revisions).
- **Missing means not published, never zero.** There are no suppression flags. `employment_not_seasonally_adjusted` is on every row; every other measure is nullable. Only total nonfarm exists before 1990; adjusted employment starts in 1990 and, for metros, divisions and NYC, covers total nonfarm only; hours and earnings start in 2007, production-worker series in 2001, and none exist for government.
- **Trap: industry rows nest.** Filter `industry_level` before summing. For 2026-09 an unfiltered sum of `state_monthly` is 1,056,555,400 jobs against 160,096,000 for `'total'` (and for the ten `'supersector'` rows). See [what adds up](sae/clean_tables.md#using-the-tables).
- **Trap: geographies do not add.** Metros do not sum to states (47 are multi-state, non-metro territory has no series), and states do not sum to national CES, which is estimated independently. A division's MSA is not a column: use [the map](sae/identifiers_and_crosswalks.md#metropolitan-divisions-and-their-msa).
- **Trap: jobs are not people, earnings are nominal.** A person is counted once per employer, by place of work. Hours and earnings are averages: read the aggregate industry's own row, never average across rows. Annual tables hold BLS's own annual averages, which a mean of the months does not reproduce for hours and earnings.

### Usage
Which states grew jobs fastest over the last 12 months (seasonally adjusted total nonfarm)?

```sql
attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only);

select state_name,
       employment_seasonally_adjusted as jobs,
       jobs - lag(jobs, 12) over w as change_12m,
       round(100.0 * change_12m / lag(jobs, 12) over w, 2) as pct_12m
from duckdata.data.bls.sae.state_monthly
where industry_level = 'total' and date >= date '2025-09-01'
window w as (partition by state_fips order by date)
qualify preliminary
order by pct_12m desc
limit 10;
```

How does the industry mix of two metros compare (2025 annual averages, the ten supersectors)?

```sql
select metro_name, supersector_name,
       employment_not_seasonally_adjusted as jobs,
       round(100.0 * jobs / sum(jobs) over (partition by metro_code), 1) as pct_of_metro
from duckdata.data.bls.sae.metro_annual
where year = 2025 and industry_level = 'supersector'
  and metro_code in ('12420', '38300')  -- Austin, Pittsburgh
order by metro_name, jobs desc;
```

Where are private-sector hourly earnings highest, and how much have they risen since 2019 (nominal)?

```sql
select s.state_name,
       s.avg_hourly_earnings as hourly_2025,
       round(100.0 * (s.avg_hourly_earnings / p.avg_hourly_earnings - 1), 1) as pct_since_2019,
       s.avg_weekly_hours as weekly_hours_2025
from duckdata.data.bls.sae.state_annual s
join duckdata.data.bls.sae.state_annual p using (state_fips, industry_code)
where s.industry_code = '05000000'  -- total private
  and s.year = 2025 and p.year = 2019
order by hourly_2025 desc
limit 10;
```

---

The lake as of 2026-12-04: latest `dd_as_at_date` (the source file's `Last-Modified`) and latest period per dataset:

- OEWS: 2026-05-15 (May 2025 estimates)
- CES: 2026-11-10 (data to 2026-10)
- SAE: 2026-11-20 (data to 2026-10)
- QCEW: quarterly 2026-11-18 (through 2026 Q2); annual 2026-08-21 (through 2025)
