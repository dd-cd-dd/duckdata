# HMDA clean tables: how they are derived

Status: built as designed on 2026-12-08 (`incubator/V22__data_ffiec_hmda.sql`, four comments restated by `V23`, `packages/dd_clean/src/dd_clean/ffiec/hmda/`,
`dd-clean ffiec build`); [Deviations from the design](#deviations-from-the-design) lists where the build differs. A figure
is marked "measured on raw" when it was measured that day on the snapshot partitions of `duckdata.raw.ffiec.hmda` with
the rule stated here, and "measured on a build" when every table and year was built from the live lake into a
scratch DuckLake that day and the figure read back. The tables were then built on the live lake the same day (all
eight tables and eight years, exit 0: [Build](#build)), and the figures of this file that the clean tables can show
were read again from them: where one differed, the built tables won.

`duckdata.data.ffiec.hmda` models the 99-column public Loan/Application Register as eight narrower tables: a
central `loans` table with one row per record, five tables that hang off it on one key, and two small tables at
their own grain (the filer, the census tract). The schema is the raw path `duckdata.raw.ffiec.hmda` under `data`,
as every clean schema is. What the columns mean, and every limit a rule below rests on, is in
[limitations.md](limitations.md); every column with its presence, labels and measured counts is in
[hmda_clean_data_dictionary.md](hmda_clean_data_dictionary.md). Tables are written `hmda.<table>` for
`duckdata.data.ffiec.hmda.<table>`.

| Table | Question | Grain | Key | Rows, 2018-2025 (measured on raw and on the built tables) |
|---|---|---|---|---:|
| `loans` | What is this record, who filed it, how did it end, for how much | One LAR record | `(loan_id)` | 137,678,531 |
| `applicants` | Who applied: ethnicity, race, sex, age band, score model | Applicant, plus first co-applicant if any | `(loan_id, applicant_role)` | 202,206,485 |
| `underwriting` | What the decision rested on: income, DTI, CLTV, AUS, denial reasons | One LAR record | `(loan_id)` | 137,678,531 |
| `repayment_terms` | The contract: rate, spread, term, rate-change date, penalties, features | One LAR record | `(loan_id)` | 137,678,531 |
| `origination_fees` | What closing cost | One originated or purchased loan | `(loan_id)` | 89,050,188 |
| `subject_properties` | Where and what the dwelling is | One LAR record | `(loan_id)` | 137,678,531 |
| `census_tracts` | The tract context the CFPB appends | One tract and year | `(activity_year, census_tract)` | 627,934 |
| `filers` | Who the lender behind an `lei` is | One filer and year | `(activity_year, lei)` | 39,262 |

Every table carries `activity_year` (2018-2025) and ends with the three lineage columns. `loans` alone holds
137.7 million rows: filter on `activity_year`.

```sql
-- Originations and their median rate by loan type, 2024
select l.loan_type, count(*) as originations, median(t.interest_rate) filter (where t.interest_rate <= 20) as rate
from duckdata.data.ffiec.hmda.loans l
join duckdata.data.ffiec.hmda.repayment_terms t using (activity_year, loan_id)
where l.activity_year = 2024 and l.action_taken = 'originated'
group by all;
```

## Decisions

| Question | Decision | Why |
|---|---|---|
| Shape | Wide tables split by subject, joined on `loan_id`; nothing is long by measure | A LAR record is one line of the source and reads best wide ([clean-table-patterns.md](../../../dev/clean-table-patterns.md#shape)). Each table answers one question, so a query reads two or three narrow tables instead of 99 columns |
| Tables beyond the five the owner named (`loans`, `applicants`, `repayment_terms`, `subject_properties`, `origination_fees`) | `underwriting`, `census_tracts`, `filers` | Without `underwriting`, `loans` would carry 12 more raw columns (income, two ratios, five AUS slots, four denial slots) and be the dumping ground. The six `tract_` columns are constants per tract and year (measured: one value per tract in every snapshot partition), repeated on 11 to 26 million rows where any sum over records is wrong; at their own grain they are 73,000 to 84,000 rows a year. The Transmittal Sheet is a different file at filer grain |
| Geography | In `subject_properties`, not a table of its own | State, county and tract are the location of the subject property, and the CFPB's MSA/MD code and area income are looked up from them, by tract or else by county, so they exist on records that have no tract row |
| AUS systems and denial reasons | List columns of `underwriting`, each with a status | The slots are unranked repeats (up to 5 and 4). A child table per list would add two tables of about one row per record; five wide columns keep the raw shape that makes "any slot is X" five comparisons |
| Product | The snapshot only, one capture per activity year | See [Snapshot and dynamic](#snapshot-and-dynamic) |
| Loan key | `loan_id` = the DuckLake `rowid` of the raw row | See [The loan key](#the-loan-key) |
| Codes | A text label for every coded value; no parallel `_code` column | HMDA codes are bare digits that mean nothing alone (`action_taken` = `1`), the case the patterns reserve labels for; some 30 coded columns would otherwise double. The FIG code of every label is in the rule tables below. The CFPB's derived labels are already words and stay verbatim |
| Yes/no codes | `boolean`; null only where the one other code is `1111` (exempt) | A null then has exactly one meaning |
| Free-value numbers | A nullable number plus `<name>_status` (`reported`, `not_applicable`, `exempt`) | `NA` and `Exempt` are different facts and a bare null merges them. One status per exemptable data point: the two fee totals share one. No status where only one reason exists (`income_dollars`, `loan_amount_midpoint`, `msa_md_median_family_income`) |
| Coded non-values | Labels of the column itself (`not_applicable`, `exempt`, `not_provided`, `no_co_applicant`) | The source codes them as members of the code list (`3`, `1111`, `8888`), so the column stays `not null` and needs no status |
| Bands | The published band verbatim as text; an exact integer beside it only where the file gives one (`total_units` 1-4, `debt_to_income_percent` 36-49); `_midpoint` in the name of the two amounts | Nothing is presented as more precise than the public file is |
| Outliers and typed sentinels | Kept as published; no flag columns | The FIG's quality edits only ask the filer to confirm, their thresholds moved between years (income: $3 million to 2019, $10 million after; CLTV 150 only from 2025), and a flag would freeze one choice. [Using the tables](#using-the-tables) lists the predicates |
| Unknown values | The build fails on any value outside the code lists and the known strays listed here | A code the FIG adds, or a new malformed value, must reach a person, not a label |
| Derived conveniences | None: no record kind, no co-applicant flag on `loans`, no rolled-up race, no channel label, no income band | Each is a choice among several defensible ones; the recipes are below |

Patterns shared with the other clean tables are in [clean-table-patterns.md](../../../dev/clean-table-patterns.md).

## Snapshot and dynamic

The clean tables are built from the snapshot partitions only (`hmda.snapshot_<year>_lar`, `hmda.snapshot_<year>_ts`).
The dynamic product stays in `duckdata.raw.ffiec.hmda`.

| Considered | Verdict | Why |
|---|---|---|
| Snapshot only | Used | A query with no filter cannot double count. The snapshot is the one capture that does not drift, so figures reproduce (the CFPB's own summaries count it: 16.1 million records and 4,460 filers for 2022) and `loan_id` changes only when the CFPB re-posts a file. It holds no placeholder rows, no test filer and no doubled filing |
| Both, under a `product` key column | Rejected | Every unfiltered count doubles (137,678,531 snapshot + 138,222,467 dynamic rows), and so do the build and the storage. A resubmission replaces a filer's whole LAR, so rows of the two products cannot be matched: the union has no row-level use |
| Dynamic only | Rejected | The open years (2023-2025 today) are rebuilt weekly by the CFPB: no figure reproduces, and every key of three years would change each week. It holds the 1,982 placeholder rows, the doubled Landings Credit Union filing and the `Bank0` test filer |
| The most final capture per year (dynamic once a year's resubmission window has closed) | Rejected | A year's product, and with it every key and count of that year, would switch on a calendar date. That closed-year dynamic files are final is the CFPB's timeline, not something the files state |

Costs of the choice: late filers and resubmissions after the freeze are absent (the dynamic file has 18,040 to 147,175
more rows a year, and one large filer's 2020 resubmission changed almost 20% of its loans); a new activity year
appears only when its snapshot is posted (the 2025 snapshot on 2026-06-23), after its first dynamic file. Compare
the products in raw, by `lei`, never by row.

## The loan key

The public LAR has no loan identifier, and once dates and identifiers are removed distinct filed rows become
identical: 26,180 surplus exact duplicates in the 2023 snapshot. They are kept, so no natural key exists.

`loan_id` is the DuckLake `rowid` of the raw row in `duckdata.raw.ffiec.hmda.lar`, a `bigint` that DuckLake assigns
when the row is written and keeps for as long as the row is stored. Each table is built from its own read of raw, and
each read of one stored row returns the same `rowid`, at any snapshot of the lake. So every table computes the same key
with no shared state, and a rebuild from the same raw load reproduces it.

Measured on the 2023 snapshot partition (11,483,889 rows, 4 DuckDB threads):

| Candidate | Cost | Verdict |
|---|---|---|
| DuckLake `rowid` | 0.2 s, 0.2 GB to read it for the partition; a range filter is pushed into the scan (2 million rows in 0.3 s) | Used |
| `hash()` of the 99 columns plus `row_number()` among equal hashes | 1.7 s, 1.3 GB | Rejected: reproducible from content, but the 64-bit hash is DuckDB's own and not documented as stable across versions, two different rows that collide get their ordinals in no fixed order, the pair needs two columns, and it gives no way back to the raw row |
| `md5` of the row plus the ordinal | 31 s, 1.5 GB | Rejected: as above without the collision, at 150 times the cost, on every build of every table |
| `row_number()` over a sort of the whole row | 59 s, 12.1 GB (the memory limit) | Rejected |
| File order | Not available | The raw sink writes on two threads, so the order of the source file is not kept |

What `loan_id` is:

- Unique over all of `loans` (a raw `rowid` is unique in its table), and the only join key between the loan-grain
  tables. `activity_year` is carried beside it for pruning and for the per-year replace, not as part of the key.
- A way back to raw: `from duckdata.raw.ffiec.hmda.lar where rowid = <loan_id>` returns the 99 columns as published,
  which is how a column left out below is recovered.

What it is not:

- Not a loan number. It says nothing about the loan, and two rows of one loan (an origination and its purchase) share
  nothing.
- Not stable across a reload of raw. A partition that is fetched again (a re-posted snapshot, a forced refetch, a
  lake rebuilt from nothing, a rewrite of the partition) gets new row ids, even for byte-identical content; the
  earlier upload's rows stay in raw under their old ids, but builds read only the current upload. All tables of
  that year must then be rebuilt. Row ids are never reused within a lake, so a table left stale joins to
  nothing rather than to the wrong loan, and its build check (`keys_in_loans`) refuses to pass.
- Not comparable across years or products, and never the same between the local lake before and after such a reload.
  Do not store it outside the lake.

Measured on a scratch DuckLake: `rowid` survives `ducklake_merge_adjacent_files` and an `update`, a deleted and
re-inserted partition gets new ids above every earlier one, and a read `at (version => n)` returns the ids of that
snapshot. In the live lake each of the 16 LAR partitions is one contiguous id range (snapshot 2018: 0 to 15,119,650).

## Which raw row lands in which table

| Raw rows | Table | Rule |
|---|---|---|
| `lar`, `filename` = `hmda.snapshot_<year>_lar` | `loans`, `underwriting`, `repayment_terms`, `subject_properties` | Every row, one row each |
| same | `applicants` | Every row as `applicant`; a second row `co_applicant` unless ethnicity, race and sex all carry their "no co-applicant" code (`5`, `8`, `5`) |
| same | `origination_fees` | Rows with `action_taken` `1` or `6` |
| same | `census_tracts` | One row per distinct valid `census_tract` with a census record |
| `ts`, `filename` = `hmda.snapshot_<year>_ts` | `filers` | Every row |
| `lar` and `ts`, `filename` = `hmda.dynamic_*` | none | Left in raw ([Snapshot and dynamic](#snapshot-and-dynamic)) |

No snapshot row is dropped. Placeholder rows (`lei` = `''`, `action_taken` = `-1`), the doubled filing and the test
filer exist in dynamic files only; a snapshot partition that ever held a placeholder row fails the build.

The co-applicant rule is one of several that could be defended; no source prescribes one
([limitations.md](limitations.md#unit-of-observation)). It was chosen because the FIG itself names only this
combination, it never drops a row that describes a person, and it never creates one where all three fields say there
is none. Measured on raw, it gives a co-applicant on 44.9% (2022) to 48.6% (2020) of records. Where the three fields
disagree (50,379 records in 2018, 23,375 in 2024) the row exists and the dissenting field reads `no_co_applicant`.
Age is not part of the rule: 34,896 records of 2018 pair "no co-applicant" in all three fields with the age band
`>74`, most likely a mistyped sentinel.

## Which raw column lands in which table

Each of the 99 LAR columns and 10 TS columns is in exactly one row of this table.

| Destination | Raw columns |
|---|---|
| `loans` (19) | `activity_year`, `lei`, `action_taken`, `purchaser_type`, `preapproval`, `loan_type`, `loan_purpose`, `lien_status`, `reverse_mortgage`, `open_end_line_of_credit`, `business_or_commercial_purpose`, `loan_amount`, `hoepa_status`, `conforming_loan_limit`, `submission_of_application`, `initially_payable_to_institution`, `derived_ethnicity`, `derived_race`, `derived_sex` |
| `applicants` (34) | `applicant_` and `co_applicant_` each with `ethnicity_1`-`5`, `ethnicity_observed`, `race_1`-`5`, `race_observed`, `sex`, `sex_observed`, `age`, `age_above_62`, `credit_score_type` |
| `underwriting` (12) | `income`, `debt_to_income_ratio`, `combined_loan_to_value_ratio`, `aus_1`-`5`, `denial_reason_1`-`4` |
| `repayment_terms` (9) | `interest_rate`, `rate_spread`, `loan_term`, `intro_rate_period`, `prepayment_penalty_term`, `negative_amortization`, `interest_only_payment`, `balloon_payment`, `other_nonamortizing_features` |
| `origination_fees` (5) | `total_loan_costs`, `total_points_and_fees`, `origination_charges`, `discount_points`, `lender_credits` |
| `subject_properties` (12) | `state_code`, `county_code`, `census_tract`, `derived_msa_md`, `ffiec_msa_md_median_family_income`, `property_value`, `construction_method`, `occupancy_type`, `manufactured_home_secured_property_type`, `manufactured_home_land_property_interest`, `total_units`, `multifamily_affordable_units` |
| `census_tracts` (6) | `tract_population`, `tract_minority_population_percent`, `tract_to_msa_income_percentage`, `tract_owner_occupied_units`, `tract_one_to_four_family_homes`, `tract_median_age_of_housing_units` |
| Recomputable, dropped (2) | `derived_loan_product_type`, `derived_dwelling_category` |
| `filers` (9 of the TS) | `activity_year`, `lei`, `tax_id`, `agency_code`, `respondent_name`, `respondent_state`, `respondent_city`, `respondent_zip_code`, `lar_count` |
| Left in raw (1 of the TS) | `calendar_quarter` |

Placement rules that are not obvious:

- `interest_rate` and `rate_spread` are in `repayment_terms`, not with the fees: the rate is the first repayment term,
  `intro_rate_period` only has meaning beside it, and both exist on approved-but-not-accepted records, which have no fees.
- `hoepa_status` and `conforming_loan_limit` are classifications of the loan and stay in `loans`.
- The credit score model is filed per person and is in `applicants`; `income` and the debt-to-income ratio are one
  figure per record that may cover several people, and are in `underwriting`.
- The CFPB's three `derived_` demographic labels describe the record, not a person, and are in `loans`.
- `property_value`, `total_units` and `multifamily_affordable_units` cover all the collateral of a loan with several
  properties while the other property columns describe one dwelling; the public file has no multi-property flag, so
  they stay together in `subject_properties`.
- `derived_msa_md` and `ffiec_msa_md_median_family_income` are looked up by tract or else by county, so they sit with
  the location in `subject_properties`. The six `tract_` columns exist only with a tract and go to `census_tracts`.

## How values are typed

`number(x)` below is the build's own parse of the raw text as a float: it accepts a `.0` suffix (`275000.0`), leading
zeros (`0002.875`) and scientific notation (`1.4E8`), all of which occur. The check `values_numeric` refuses a
partition in which any value that is not a documented token fails to parse or is not finite, so a new form cannot
silently become a null. In the eight snapshot partitions the only tokens are `NA` and `Exempt`, plus `''` in
`discount_points` and `lender_credits` (measured on raw).

| Kind of raw column | Clean form | Null means |
|---|---|---|
| Code list | `varchar not null`, a label; the list's own non-value codes are labels too | never null |
| Yes/no code with `1111` | `boolean` | the filer was exempt from the data point |
| Yes/no code without `1111` (`preapproval`) | `boolean not null` | never null |
| Free value with `NA` and `Exempt` | number + `<name>_status` | see the status: `not_applicable` or `exempt` (`top_coded` for `property_value_midpoint`) |
| Free value with `NA` only (`income`) | number | not applicable (`NA`) |
| Band | the band verbatim, `varchar not null`; an exact `bigint` beside it where the file gives one | (exact column) the file gives a band, or a non-value the band column names |
| Repeat slots | `varchar[] not null` of labels + `<name>_status` | never null; empty list explained by the status |
| Location code | `varchar`, kept only when well formed | no valid code was published |
| Appended census value | number | no usable value: see each rule |

Exemption is per data point, not per row: in 2024 the exempt count runs from 245,570 records (`denial_reason_1`,
which OCC- and FDIC-supervised lenders report even when partially exempt) through 284,611 (`loan_term`, the least of
the other columns) to 289,301 (`aus_1`), measured on the built tables. The four non-amortizing flags are exempt
together on every row of every snapshot, as are the two fee totals and the two channel columns (measured on raw); the
two credit score types differ on 4 rows of 2019.

Known stray values, each mapped to the label `invalid` in any year (measured on raw; any other out-of-list value fails the
build):

| Column | Value | Rows |
|---|---|---|
| `applicant_ethnicity_1` | `5` | 1 in 2018, 1 in 2019 |
| `applicant_ethnicity_1` | `24` | 1 in 2020 |
| `co_applicant_ethnicity_1` | `8` | 8 in 2023 |
| `applicant_race_1` | `-1` | 1 in 2018 |
| `applicant_age` | `9999` | 82 (2018), 916 (2019), 42 (2020), 57 (2021) |
| `total_units` | `0` | 1 in 2019 |

## Decode rules

One section per table: its grain, key and row rule, then one row per column in table order. The last column of each
table is the text of the column's `comment on column` (at most 80 characters, checked): why the column is in that
table and what a reader must know to use it. DuckDB types map to polars as `bigint` `Int64`, `smallint` `Int16`,
`double` `Float64`, `varchar` `String`, `boolean` `Boolean`, `varchar[]` `List(String)`, `date` `Date`,
`timestamptz` `Datetime("us", "UTC")`.

### `filers`

Who filed in a year: the name, federal supervisor and contact office behind an `lei`, and the record count the filer declared.

- Grain: One row per filing institution and activity year (the snapshot Transmittal Sheet).
- Key (unique, never null): `(activity_year, lei)`
- Rows: Every row of the current upload of the partition `hmda.snapshot_<year>_ts` of `duckdata.raw.ffiec.hmda.ts`. None is dropped: the 5 filers of 2018 that have no LAR row keep their row.

| Column | Type | Null | Raw source | Rule | Column comment (why it is in this table) |
|---|---|---|---|---|---|
| `activity_year` | `smallint` | no | `ts.activity_year` | Unchanged (`smallint`). Equals the year in `filename`. | Half of the filer key: a filer has one row per year, and its attributes change |
| `lei` | `varchar` | no | `ts.lei` | `upper(lei)`; must match `^[A-Z0-9]{20}$`. 84 rows of 2018 and 25 of 2020 are lowercase in raw. | Filer key, uppercased: 109 snapshot rows are lowercase in raw and would not join |
| `respondent_name` | `varchar` | no | `ts.respondent_name` | Verbatim; must be neither blank nor padded with spaces. 23 rows of 2018-2020 hold only digits (`13017`, `93`, `1`, `00000099241`), before edit V719 refused them from 2021, and 2 rows of 2021-2022 the LEI itself, before V719 was extended to them from 2023; 1 row of 2021 holds the filer's tax id (`33-0777764`) (measured on raw); they are kept as filed. | Filer-typed name for this year; 26 are not a name at all; group filers by lei |
| `agency` | `varchar` | no | `ts.agency_code` | `1` `occ`, `2` `frb`, `3` `fdic`, `5` `ncua`, `7` `hud`, `9` `cfpb`; any other code fails the build. | Federal supervisor, not lender type: cfpb mixes large banks with nonbanks |
| `tax_id` | `varchar` | yes | `ts.tax_id` | Null when `99-9999999` (the FIG's format example, used by one 2025 filer); else verbatim, which must match `^[0-9]{2}-[0-9]{7}$`. | Attribute, never a key: affiliates share one, it can change; null = placeholder |
| `respondent_state` | `varchar` | no | `ts.respondent_state` | Verbatim; must match `^[A-Z]{2}$`. | State of the filer's contact office, not of its lending: see subject_properties |
| `respondent_city` | `varchar` | no | `ts.respondent_city` | Verbatim; must be neither blank nor padded with spaces. | Contact office city as typed; free text, not a geography to join on |
| `respondent_zip_code` | `varchar` | yes | `ts.respondent_zip_code` | Null when `00000` (a placeholder, one 2025 filer whose ZIP is `25414` in every other year, as the `tax_id` placeholder); else the first five digits of `NNNNN` or `NNNNN-NNNN`; a value of 3 or 4 digits is left-padded with `0` to five (537 rows of the 2018 snapshot lost their leading zeros); any other form fails the build. | Contact office ZIP as 5 digits; 2018 zeros restored; null = 00000 placeholder |
| `lar_count` | `bigint` | no | `ts.lar_count` | Unchanged; must be above 0 (edit V606). | The filer's own record total, a control for loans; 23 filers of 2018 differ |
| `dd_effective_date` | `date` | no | `ts.dd_effective_date` | Carried unchanged from the raw row. Always March 1 of `activity_year` + 1 (the filing deadline); `effective_matches_period` asserts it. | March 1 after the activity year, the filing deadline; same rule as loans |
| `dd_as_at_date` | `timestamptz` | no | `ts.dd_as_at_date` | Carried unchanged from the raw row. The `Last-Modified` of the snapshot zip. | Last-Modified of the snapshot TS file, within 10 seconds of the LAR file's |
| `dd_sourced_at` | `timestamptz` | no | `ts.dd_sourced_at` | Carried unchanged from the raw row. The start of the dd-scrape run that downloaded the row; never the build's clock. | Run that fetched the TS row; traces a filer row to its download |

Table comment:

```
Name the lender behind an lei and say who supervises it

One row per filer and year, from the snapshot Transmittal Sheet
Joins loans on (activity_year, lei); every loans row has its filer here
agency is the federal supervisor, not bank, credit union or nonbank
Names are typed by the filer each year: group by lei, never by name
lar_count is the filer's own total; in 2018 it can differ from loans
```

### `loans`

The hub: one row per LAR record with who filed it, what kind of record it is, how it ended, what product it was and for how much.

- Grain: One row per record of the snapshot LAR: an application, an originated loan, a purchased loan or a preapproval request.
- Key (unique, never null): `(loan_id)`
- Rows: Every row of the current upload of the partition `hmda.snapshot_<year>_lar` of `duckdata.raw.ffiec.hmda.lar`, exact duplicates included. No snapshot row is dropped; a placeholder row (`lei` = `''` or `action_taken` = `-1`), which only the 2018 and 2019 dynamic files hold, fails the build (`codes_formed` on the `lei`, `labels_found` on `-1`).

| Column | Type | Null | Raw source | Rule | Column comment (why it is in this table) |
|---|---|---|---|---|---|
| `loan_id` | `bigint` | no | `lar rowid` | DuckLake `rowid` of the raw row in `duckdata.raw.ffiec.hmda.lar`, read at the build's pinned snapshot. Unique over the whole table. | The one join key: the raw row's DuckLake rowid; not a loan number, see table |
| `activity_year` | `smallint` | no | `lar.activity_year` | Unchanged (`smallint`). Equals the year in `filename`. | Year of final action, not of application; on every table to prune and replace |
| `lei` | `varchar` | no | `lar.lei` | Verbatim; must match `^[A-Z0-9]{20}$` (uppercase in every LAR partition). | The filer, not the loan; joins filers on (activity_year, lei) for name, agency |
| `action_taken` | `varchar` | no | `lar.action_taken` | `1` `originated`, `2` `approved_not_accepted`, `3` `denied`, `4` `withdrawn`, `5` `closed_incomplete`, `6` `purchased`, `7` `preapproval_denied`, `8` `preapproval_approved_not_accepted`. | First filter of every query: what kind of record this is and how it ended |
| `purchaser_type` | `varchar` | no | `lar.purchaser_type, lar.action_taken` | `1` `fannie_mae`, `2` `ginnie_mae`, `3` `freddie_mac`, `4` `farmer_mac`, `5` `private_securitizer`, `6` `commercial_or_savings_bank`, `71` `credit_union_mortgage_or_finance_company`, `72` `life_insurance_company`, `8` `affiliate`, `9` `other`; `0` is `not_sold_in_year` when `action_taken` is `1` or `6`, else `not_applicable`. | Who bought the loan that same year; not_sold_in_year does not mean portfolio |
| `preapproval_requested` | `boolean` | no | `lar.preapproval` | `1` true, `2` false. | A fact about the request; preapproval records are the two preapproval_ actions |
| `loan_type` | `varchar` | no | `lar.loan_type` | `1` `conventional`, `2` `fha`, `3` `va`, `4` `rhs_or_fsa`. | Product class: segment by it before comparing prices; conventional = residual |
| `loan_purpose` | `varchar` | no | `lar.loan_purpose` | `1` `home_purchase`, `2` `home_improvement`, `31` `refinancing`, `32` `cash_out_refinancing`, `4` `other_purpose`, `5` `not_applicable`. | Product class; the cash-out split follows each lender's own rules |
| `lien_status` | `varchar` | no | `lar.lien_status` | `1` `first_lien`, `2` `subordinate_lien`. | Product class: lien position sets pricing and limits; reported, not verified |
| `reverse_mortgage` | `boolean` | yes | `lar.reverse_mortgage` | `1` true, `2` false, `1111` null. | Decides what loan_amount_midpoint measures; null = exempt filer, product unknown |
| `open_end_line_of_credit` | `boolean` | yes | `lar.open_end_line_of_credit` | `1` true, `2` false, `1111` null. | True makes the amount a credit limit, not a balance; null = exempt, unknown |
| `business_or_commercial_purpose` | `boolean` | yes | `lar.business_or_commercial_purpose` | `1` true, `2` false, `1111` null. | True puts the loan outside Regulation Z: no fees, rarely a spread; null = exempt |
| `loan_amount_midpoint` | `bigint` | yes | `lar.loan_amount` | `n = number(loan_amount)`; `n` when `n > 0` and `n mod 10000 = 5000`, else null. Null on 5 snapshot rows: 3 negative amounts in 2019, 1 in 2020 and one `2147483647` in 2018, all 32-bit overflow in the publisher, which fixed it in May 2021: from activity year 2021 such an amount fails the build (`midpoints_formed`). | Center of a $10,000 band, not the amount; what it measures depends on the record |
| `conforming_loan_limit` | `varchar` | no | `lar.conforming_loan_limit` | `C` `conforming`, `NC` `nonconforming`, `U` `undetermined`, `NA` `not_applicable`. | Beside the amount it qualifies: CFPB set it from the exact amount; do not redo |
| `hoepa_status` | `varchar` | no | `lar.hoepa_status` | `1` `high_cost`, `2` `not_high_cost`, `3` `not_applicable`; `not_applicable` on every record whose `action_taken` is not `1` or `6` (`hoepa_only_on_loans`). | A legal class of the loan, not a term; not_applicable on every non-loan |
| `submission_of_application` | `varchar` | no | `lar.submission_of_application` | `1` `direct`, `2` `not_direct`, `3` `not_applicable`, `1111` `exempt`. | How the record reached the filer: with the next column, the channel |
| `initially_payable_to_institution` | `varchar` | no | `lar.initially_payable_to_institution` | `1` `yes`, `2` `no`, `3` `not_applicable`, `1111` `exempt`; `exempt` on the same rows as `submission_of_application` (`channel_exempt_together`). | Other half of the channel data point; exempt on the same rows as submission |
| `derived_ethnicity` | `varchar` | no | `lar.derived_ethnicity` | Verbatim (`Hispanic or Latino`, `Not Hispanic or Latino`, `Joint`, `Ethnicity Not Available`, `Free Form Text Only`). | CFPB's label for the record, not a person: here, while people are in applicants |
| `derived_race` | `varchar` | no | `lar.derived_race` | Verbatim (nine labels, from `White` to `Race Not Available`). | CFPB's record label, applicant-led; to match CFPB tables, not to count people |
| `derived_sex` | `varchar` | no | `lar.derived_sex` | Verbatim (`Male`, `Female`, `Joint`, `Sex Not Available`). | CFPB's record label; Joint also arises from one applicant selecting both |
| `dd_effective_date` | `date` | no | `lar.dd_effective_date` | Carried unchanged from the raw row. Always March 1 of `activity_year` + 1 (the filing deadline); `effective_matches_period` asserts it. | March 1 after the activity year, the filing deadline; never moves |
| `dd_as_at_date` | `timestamptz` | no | `lar.dd_as_at_date` | Carried unchanged from the raw row. The `Last-Modified` of the snapshot zip. | Last-Modified of the snapshot file; moves only if the CFPB re-posts the snapshot |
| `dd_sourced_at` | `timestamptz` | no | `lar.dd_sourced_at` | Carried unchanged from the raw row. The start of the dd-scrape run that downloaded the row; never the build's clock. | Run that loaded the raw row; loan_id is valid for that load only |

Table comment:

```
Every HMDA record once: filer, kind, outcome and amount

The hub: five tables join here on loan_id, filers on (activity_year, lei)
A row is an application, loan, purchase or preapproval: filter action_taken
Snapshot filings of 2018-2025; late and corrected filings stay in raw
loan_id is the raw row's id, not a loan number: it changes if raw reloads
Never add originated and purchased rows: one loan can be filed as both
```

### `applicants`

The people on a record as the filer described them: ethnicity, race, sex, age band and credit score model of the applicant and of the first co-applicant.

- Grain: One row per described person of a record: always the applicant, plus the first co-applicant when the record has one. At most two rows per `loan_id`.
- Key (unique, never null): `(loan_id, applicant_role)`
- Rows: Row `applicant`: every snapshot LAR row. Row `co_applicant`: the rows where not (`co_applicant_ethnicity_1` = `5` and `co_applicant_race_1` = `8` and `co_applicant_sex` = `5`), the only combination the FIG itself calls "no co-applicant" (edits V680, V705). Age, the observed flags and the credit score type take no part in the rule.

| Column | Type | Null | Raw source | Rule | Column comment (why it is in this table) |
|---|---|---|---|---|---|
| `loan_id` | `bigint` | no | `lar rowid` | DuckLake `rowid` of the raw row in `duckdata.raw.ffiec.hmda.lar`, read at the build's pinned snapshot. | Join key to loans; with applicant_role it is this table's key |
| `activity_year` | `smallint` | no | `lar.activity_year` | Unchanged (`smallint`). Equals the year in `filename`. | On both rows of a record, so a year of people is filtered and replaced alone |
| `applicant_role` | `varchar` | no | `(row rule)` | `applicant` or `co_applicant`. | Which person the row describes; filter to applicant for one row per loan |
| `ethnicities` | `varchar[]` | no | `lar.applicant_ethnicity_1..5, lar.co_applicant_ethnicity_1..5` | From `applicant_ethnicity_1..5` on the `applicant` row, `co_applicant_ethnicity_1..5` on the `co_applicant` row. The labels of the slots that hold a selection code, in slot order: `1` `hispanic_or_latino`, `11` `mexican`, `12` `puerto_rican`, `13` `cuban`, `14` `other_hispanic_or_latino`, `2` `not_hispanic_or_latino`. Every other slot value adds nothing. No null element. | The five unordered slots as one list: test membership; subgroups do not roll up |
| `ethnicity_status` | `varchar` | no | `lar.applicant_ethnicity_1, lar.co_applicant_ethnicity_1` | `reported` when `ethnicities` is not empty; else by slot 1: `''` `free_form_only`, `3` `not_provided`, `4` `not_applicable`, `5` `no_co_applicant` (co-applicant row only); a known stray (applicant `5` in 2018 and 2019, `24` in 2020; co-applicant `8` in 2023) `invalid`; any other value fails the build. | Why ethnicities is empty: not provided, not applicable and free-form differ |
| `ethnicity_observed` | `boolean` | yes | `lar.applicant_ethnicity_observed, lar.co_applicant_ethnicity_observed` | `1` true, `2` false; `3` (not applicable) null; on the co-applicant row `4` null (it occurs exactly when slot 1 is `5`). | True = lender recorded ethnicity by sight or surname; null = not applicable |
| `races` | `varchar[]` | no | `lar.applicant_race_1..5, lar.co_applicant_race_1..5` | From `applicant_race_1..5` on the `applicant` row, `co_applicant_race_1..5` on the `co_applicant` row. As `ethnicities`, with `1` `american_indian_or_alaska_native`, `2` `asian`, `21` `asian_indian`, `22` `chinese`, `23` `filipino`, `24` `japanese`, `25` `korean`, `26` `vietnamese`, `27` `other_asian`, `3` `black_or_african_american`, `4` `native_hawaiian_or_other_pacific_islander`, `41` `native_hawaiian`, `42` `guamanian_or_chamorro`, `43` `samoan`, `44` `other_pacific_islander`, `5` `white`. | The five unordered slots as one list; a subgroup can appear without its parent |
| `race_status` | `varchar` | no | `lar.applicant_race_1, lar.co_applicant_race_1` | `reported` when `races` is not empty; else by slot 1: `''` `free_form_only`, `6` `not_provided`, `7` `not_applicable`, `8` `no_co_applicant` (co-applicant row only); the known stray (applicant `-1`, one row of 2018) `invalid`; any other value fails the build. | Why races is empty; no_co_applicant here means the row's own fields disagree |
| `race_observed` | `boolean` | yes | `lar.applicant_race_observed, lar.co_applicant_race_observed` | As `ethnicity_observed`; on the co-applicant row `4` occurs exactly when slot 1 is `8`. | True = lender recorded race by sight or surname; null = not applicable |
| `sex` | `varchar` | no | `lar.applicant_sex, lar.co_applicant_sex` | `1` `male`, `2` `female`, `6` `both`, `3` `not_provided`, `4` `not_applicable`; on the co-applicant row `5` `no_co_applicant`. | One code per person, so one column; both is the person's answer, not Joint |
| `sex_observed` | `boolean` | yes | `lar.applicant_sex_observed, lar.co_applicant_sex_observed` | As `ethnicity_observed`; on the co-applicant row `4` occurs exactly when sex is `5`. | True = lender recorded sex by sight or surname; null = not applicable |
| `age_band` | `varchar` | no | `lar.applicant_age, lar.co_applicant_age` | The band verbatim (`<25`, `25-34`, `35-44`, `45-54`, `55-64`, `65-74`, `>74`); `8888` `not_applicable`; `9999` `no_co_applicant` on the co-applicant row and `invalid` on the applicant row (1,097 rows of 2018-2021). | Age at application as the public band, never a number; bands are unequal |
| `age_62_or_older` | `boolean` | yes | `lar.applicant_age_above_62, lar.co_applicant_age_above_62` | `Yes` true, `No` false, `NA` null. Null exactly when `age_band` is not a band. | Splits the 55-64 band at 62 (true from 62, despite the raw name); null = no age |
| `credit_score_model` | `varchar` | no | `lar.applicant_credit_score_type, lar.co_applicant_credit_score_type` | `1` `equifax_beacon_5`, `2` `experian_fair_isaac_v2`, `3` `transunion_fico_classic_04`, `4` `transunion_fico_classic_98`, `5` `vantagescore_2`, `6` `vantagescore_3`, `7` `more_than_one`, `8` `other`, `11` `fico_9` (from 2022), `12` `fico_8`, `13` `fico_10`, `14` `fico_10t`, `15` `vantagescore_4` (from 2024), `9` `not_applicable`, `1111` `exempt`; on the co-applicant row `10` `no_co_applicant`. A code before its first year fails the build. | Filed per person, so here: which scoring model, never the score itself |
| `dd_effective_date` | `date` | no | `lar.dd_effective_date` | Carried unchanged from the raw row. Always March 1 of `activity_year` + 1 (the filing deadline); `effective_matches_period` asserts it. | March 1 after the activity year, as on the record both people belong to |
| `dd_as_at_date` | `timestamptz` | no | `lar.dd_as_at_date` | Carried unchanged from the raw row. The `Last-Modified` of the snapshot zip. | Snapshot file's Last-Modified; unequal to loans' only if built from stale raw |
| `dd_sourced_at` | `timestamptz` | no | `lar.dd_sourced_at` | Carried unchanged from the raw row. The start of the dd-scrape run that downloaded the row; never the build's clock. | dd-scrape run that loaded the raw row; equal to loans', else rebuild the year |

Table comment:

```
Ethnicity, race, sex, age band, score model of each person

One row for the applicant, a second if there is a first co-applicant
Filter applicant_role = 'applicant' to keep one row per loan
Selections are lists: test membership, and read *_status when a list is empty
Not provided is common and not random; purchased loans are mostly not_applicable
Income is not here: it is one figure per record, in underwriting
```

### `underwriting`

What the credit decision rested on: the income and ratios the lender relied on, the automated underwriting systems used, and the reasons given for a denial.

- Grain: One row per record of the snapshot LAR.
- Key (unique, never null): `(loan_id)`
- Rows: Every snapshot LAR row (1:1 with `loans`): income can be reported on any record kind, purchased loans included.

| Column | Type | Null | Raw source | Rule | Column comment (why it is in this table) |
|---|---|---|---|---|---|
| `loan_id` | `bigint` | no | `lar rowid` | DuckLake `rowid` of the raw row in `duckdata.raw.ffiec.hmda.lar`, read at the build's pinned snapshot. | Join key to loans, one row each: split off so loans stays narrow |
| `activity_year` | `smallint` | no | `lar.activity_year` | Unchanged (`smallint`). Equals the year in `filename`. | Copied from loans so a year of underwriting prunes and replaces with no join |
| `income_dollars` | `bigint` | yes | `lar.income` | Null when `income` is `NA`; else `number(income)` x 1,000 (filed in thousands, whole). Negative values, zeros and `1111` are kept. | One figure per record, maybe several people's, so not on applicants; null = NA |
| `debt_to_income_band` | `varchar` | no | `lar.debt_to_income_ratio` | The published value verbatim (`<20%`, `20%-<30%`, `30%-<36%`, `36` to `49`, `50%-60%`, `>60%`); `NA` `not_applicable`; `Exempt` `exempt`. | The public file's DTI, a band; 50%-60% includes 60, and 36-49 are whole points |
| `debt_to_income_percent` | `bigint` | yes | `lar.debt_to_income_ratio` | The integer when the value is `36` to `49`; else null. | The truncated percent where the file gives one, 36-49 only; else read the band |
| `combined_loan_to_value_ratio` | `double` | yes | `lar.combined_loan_to_value_ratio` | Null when `combined_loan_to_value_ratio` is `NA` or `Exempt`; else `number(combined_loan_to_value_ratio)`. Percent (80 = 80%). Kept as published, whatever its size. | The lender's ratio over all collateral, in percent (80 = 80%), kept as filed |
| `combined_loan_to_value_status` | `varchar` | no | `lar.combined_loan_to_value_ratio` | `not_applicable` when `combined_loan_to_value_ratio` is `NA`; `exempt` when `Exempt`; else `reported`. | Why the ratio is null: not applicable to the record, or an exempt filer |
| `aus_systems` | `varchar[]` | no | `lar.aus_1..5` | The labels of the non-empty slots, in slot order, duplicates kept: `1` `desktop_underwriter`, `2` `loan_prospector_or_product_advisor`, `3` `total_scorecard`, `4` `guaranteed_underwriting_system`, `5` `other`, `7` `internal_proprietary_system` (from 2021). Empty when `aus_1` is `6` or `1111`. No null element. | The five unranked AUS slots as one list; a system may repeat; no result public |
| `aus_status` | `varchar` | no | `lar.aus_1` | `6` `not_applicable`, `1111` `exempt`, else `reported`. | Why aus_systems is empty: no AUS applied, or an exempt filer |
| `denial_reasons` | `varchar[]` | no | `lar.denial_reason_1..4` | The labels of the non-empty slots, in slot order: `1` `debt_to_income_ratio`, `2` `employment_history`, `3` `credit_history`, `4` `collateral`, `5` `insufficient_cash`, `6` `unverifiable_information`, `7` `credit_application_incomplete`, `8` `mortgage_insurance_denied`, `9` `other`. Empty when `denial_reason_1` is `10` or `1111`. No null element. | Up to four stated reasons as one list; filled on denied records only |
| `denial_reasons_status` | `varchar` | no | `lar.denial_reason_1` | `10` `not_applicable`, `1111` `exempt`, else `reported`. | Why denial_reasons is empty; exempt on a non-denial does not mean denied |
| `dd_effective_date` | `date` | no | `lar.dd_effective_date` | Carried unchanged from the raw row. Always March 1 of `activity_year` + 1 (the filing deadline); `effective_matches_period` asserts it. | March 1 after the activity year: the filing deadline of the record's LAR |
| `dd_as_at_date` | `timestamptz` | no | `lar.dd_as_at_date` | Carried unchanged from the raw row. The `Last-Modified` of the snapshot zip. | Last-Modified of the snapshot LAR zip; keys_in_loans holds it equal to loans' |
| `dd_sourced_at` | `timestamptz` | no | `lar.dd_sourced_at` | Carried unchanged from the raw row. The start of the dd-scrape run that downloaded the row; never the build's clock. | Run that fetched the raw row, never the build's clock; equal to loans' |

Table comment:

```
Income, DTI, CLTV, underwriting systems and denial reasons

One row per record, joined to loans on loan_id
Income and both ratios are what the lender relied on, not verified facts
DTI is a band; debt_to_income_percent is filled only for 36 to 49
Purchased, withdrawn and incomplete records have no DTI or CLTV by rule
No credit score and no AUS result: the public file removes both
```

### `repayment_terms`

The contract: the interest rate and its spread over the prime benchmark, the term, when the rate may first change, the prepayment penalty window and the non-amortizing features.

- Grain: One row per record of the snapshot LAR.
- Key (unique, never null): `(loan_id)`
- Rows: Every snapshot LAR row (1:1 with `loans`): the term and the four features are reported on every record kind, applications included.

| Column | Type | Null | Raw source | Rule | Column comment (why it is in this table) |
|---|---|---|---|---|---|
| `loan_id` | `bigint` | no | `lar rowid` | DuckLake `rowid` of the raw row in `duckdata.raw.ffiec.hmda.lar`, read at the build's pinned snapshot. | Join key to loans, one row each: the contract's terms split off the hub |
| `activity_year` | `smallint` | no | `lar.activity_year` | Unchanged (`smallint`). Equals the year in `filename`. | Copied from loans: fix it on both sides of a join so files are pruned |
| `interest_rate` | `double` | yes | `lar.interest_rate` | Null when `interest_rate` is `NA` or `Exempt`; else `number(interest_rate)`. Percent. 0 is a real rate from 2019. Kept as published, whatever its size. | The headline repayment term; 0 is real from 2019, above 20 is usually an error |
| `interest_rate_status` | `varchar` | no | `lar.interest_rate` | `not_applicable` when `interest_rate` is `NA`; `exempt` when `Exempt`; else `reported`. | Why the rate is null: no rate on a denied or withdrawn file, or an exempt filer |
| `rate_spread` | `double` | yes | `lar.rate_spread` | Null when `rate_spread` is `NA` or `Exempt`; else `number(rate_spread)`. Percentage points, signed. Kept as published. | Next to the rate: APR (not published) minus the prime benchmark; can be below 0 |
| `rate_spread_status` | `varchar` | no | `lar.rate_spread` | `not_applicable` when `rate_spread` is `NA`; `exempt` when `Exempt`; else `reported`. | Why the spread is null; never reported on purchased loans or reverse mortgages |
| `loan_term_months` | `bigint` | yes | `lar.loan_term` | Null when `loan_term` is `NA` or `Exempt`; else `number(loan_term)`. The parsed value must be whole. Typed sentinels (`1111`, `8888`, `999`) are kept as numbers. | Months to maturity, not amortization; above 600 is an error or a typed code |
| `loan_term_status` | `varchar` | no | `lar.loan_term` | `not_applicable` when `loan_term` is `NA`; `exempt` when `Exempt`; else `reported`. | Why the term is null: no definite term (not only reverse mortgages), or exempt |
| `intro_rate_period_months` | `bigint` | yes | `lar.intro_rate_period` | Null when `intro_rate_period` is `NA` or `Exempt`; else `number(intro_rate_period)`. The parsed value must be whole. Typed codes are kept as numbers (`1111` and `8888` in 2018-2020, values above 600 in every year but 2021). | Months until the rate may first change (adjustable); above 600 is a typed code |
| `intro_rate_period_status` | `varchar` | no | `lar.intro_rate_period` | `not_applicable` when `intro_rate_period` is `NA`; `exempt` when `Exempt`; else `reported`. | not_applicable is a fixed rate; exempt is unknown, so never count it as fixed |
| `prepayment_penalty_term_months` | `bigint` | yes | `lar.prepayment_penalty_term` | Null when `prepayment_penalty_term` is `NA` or `Exempt`; else `number(prepayment_penalty_term)`. The parsed value must be whole. 0 is kept (1,062 to 8,733 rows a year), although the FIG asks for a number above 0: it is not a penalty term, so `is not null` overstates penalties (by 18% of closed-end ones in 2018). | Months a prepayment penalty may apply, mostly on lines; 0 is filed, not a term |
| `prepayment_penalty_term_status` | `varchar` | no | `lar.prepayment_penalty_term` | `not_applicable` when `prepayment_penalty_term` is `NA`; `exempt` when `Exempt`; else `reported`. | not_applicable mixes no penalty with not covered; the two cannot be split |
| `negative_amortization` | `boolean` | yes | `lar.negative_amortization` | `1` true, `2` false, `1111` null. | Contract allows the balance to grow; null = exempt, on all four flags at once |
| `interest_only_payment` | `boolean` | yes | `lar.interest_only_payment` | `1` true, `2` false, `1111` null. | Contract allows interest-only payments; common on lines, so split by product |
| `balloon_payment` | `boolean` | yes | `lar.balloon_payment` | `1` true, `2` false, `1111` null. | Contract allows a balloon; long terms beside a balloon are common, read both |
| `other_nonamortizing_features` | `boolean` | yes | `lar.other_nonamortizing_features` | `1` true, `2` false, `1111` null. | Residual flag for any other non-amortizing term; null = exempt filer |
| `dd_effective_date` | `date` | no | `lar.dd_effective_date` | Carried unchanged from the raw row. Always March 1 of `activity_year` + 1 (the filing deadline); `effective_matches_period` asserts it. | March 1 after the activity year; not the closing or rate-lock date |
| `dd_as_at_date` | `timestamptz` | no | `lar.dd_as_at_date` | Carried unchanged from the raw row. The `Last-Modified` of the snapshot zip. | Last-Modified of the snapshot LAR zip the terms were read from, as on loans |
| `dd_sourced_at` | `timestamptz` | no | `lar.dd_sourced_at` | Carried unchanged from the raw row. The start of the dd-scrape run that downloaded the row; never the build's clock. | Run that fetched the raw row; loan_id joins only rows of that same load |

Table comment:

```
Rate, spread, term and payment features of each record

One row per record, joined to loans on loan_id
Each number has a _status: null is either not_applicable or exempt
Rates exist on loans and approved offers; spreads not on purchased loans
Outliers and typed sentinels are kept: bound rate and term before averaging
The four payment flags are contract terms; null means an exempt filer
```

### `origination_fees`

What closing cost the borrower: total loan costs or total points and fees, origination charges, discount points and lender credits.

- Grain: One row per originated or purchased loan of the snapshot LAR.
- Key (unique, never null): `(loan_id)`
- Rows: The snapshot LAR rows whose `action_taken` is `1` (originated) or `6` (purchased). FIG edits V672 to V676 force `NA` or `Exempt` in all five fee columns on every other record; the build asserts it (`fees_only_on_loans`).

| Column | Type | Null | Raw source | Rule | Column comment (why it is in this table) |
|---|---|---|---|---|---|
| `loan_id` | `bigint` | no | `lar rowid` | DuckLake `rowid` of the raw row in `duckdata.raw.ffiec.hmda.lar`, read at the build's pinned snapshot. | Join key to loans; present only for originated and purchased loans |
| `activity_year` | `smallint` | no | `lar.activity_year` | Unchanged (`smallint`). Equals the year in `filename`. | Copied from loans so a year of fees is filtered and replaced with no join |
| `total_loan_costs` | `double` | yes | `lar.total_loan_costs` | Null when `total_loan_costs` is `NA` or `Exempt`; else `number(total_loan_costs)`. Dollars. 0 is a reported zero. | Borrower-paid costs from the Closing Disclosure; the usual fee total |
| `total_points_and_fees` | `double` | yes | `lar.total_points_and_fees` | Null when `total_points_and_fees` is `NA` or `Exempt`; else `number(total_points_and_fees)`. Dollars. Never non-null together with `total_loan_costs`. | The total for loans without a Closing Disclosure; another law, never add the two |
| `fee_total_status` | `varchar` | no | `lar.total_loan_costs, lar.total_points_and_fees` | `exempt` when both are `Exempt`; `not_applicable` when both are `NA`; `reported` when exactly one is a number. Any other combination fails the build. | One status for the two totals: they are one data point, exempt together |
| `origination_charges` | `double` | yes | `lar.origination_charges` | Null when `origination_charges` is `NA` or `Exempt`; else `number(origination_charges)`. Dollars. 0 is a reported zero. | Borrower-paid part of the total, box A; 0 is real on piggy-back seconds |
| `origination_charges_status` | `varchar` | no | `lar.origination_charges` | `not_applicable` when `origination_charges` is `NA`; `exempt` when `Exempt`; else `reported`. | Why the charge is null; its own data point, so it can differ from the total's |
| `discount_points` | `double` | yes | `lar.discount_points` | Null when `NA` or `Exempt`; 0 when `''` (the FIG says to leave the field blank when no points were paid) on every loan; else `number(discount_points)`. Dollars. No filed 0 exists in any year, so a 0 is always a blank. A blank also sits beside a null `total_loan_costs` on 62,856 (2023) to 216,558 (2021) loans a year (2024: 67,247, of which 51,717 with origination charges reported and no total, 9,137 on the `total_points_and_fees` basis, where no Closing Disclosure exists, 6,124 with neither and 269 exempt; 77,268 loans of 2024 have such a blank in `discount_points` or `lender_credits`), where it may be a missing value rather than a zero (measured on the built tables); `total_loan_costs is not null` keeps the CFPB's own reading. | Points paid by anyone, in dollars; 0 = the blank the FIG asks for when none |
| `discount_points_status` | `varchar` | no | `lar.discount_points` | `not_applicable` when `discount_points` is `NA`; `exempt` when `Exempt`; else `reported`. `''` is `reported`. | Why points are null; a blank is a reported zero, not missing |
| `lender_credits` | `double` | yes | `lar.lender_credits` | As `discount_points`, from `lender_credits`. | General lender credits only, a lower bound; 0 = the blank filed when none |
| `lender_credits_status` | `varchar` | no | `lar.lender_credits` | `not_applicable` when `lender_credits` is `NA`; `exempt` when `Exempt`; else `reported`. `''` is `reported`. | Why credits are null; a blank is a reported zero, not missing |
| `dd_effective_date` | `date` | no | `lar.dd_effective_date` | Carried unchanged from the raw row. Always March 1 of `activity_year` + 1 (the filing deadline); `effective_matches_period` asserts it. | March 1 after the activity year; the public file removes the action date |
| `dd_as_at_date` | `timestamptz` | no | `lar.dd_as_at_date` | Carried unchanged from the raw row. The `Last-Modified` of the snapshot zip. | Last-Modified of the snapshot LAR zip; a re-posted file moves it and loan_id |
| `dd_sourced_at` | `timestamptz` | no | `lar.dd_sourced_at` | Carried unchanged from the raw row. The start of the dd-scrape run that downloaded the row; never the build's clock. | Run that fetched the raw row; a refetch renumbers loan_id, so rebuild all |

Table comment:

```
Closing costs, points and lender credits of each loan

One row per originated or purchased loan: other records cannot have fees
total_loan_costs and total_points_and_fees are alternatives: never add them
The two totals share fee_total_status: when reported, one of them is null
Amounts are as filed, unbounded: one 2025 total is $110 billion; use medians
A blank is 0 with status reported; trust it where total_loan_costs is set
```

### `subject_properties`

The dwelling a record is about: where it is, what kind of building, how it is occupied, how many units and what it was valued at.

- Grain: One row per record of the snapshot LAR: the one property the record identifies, not a register of dwellings.
- Key (unique, never null): `(loan_id)`
- Rows: Every snapshot LAR row (1:1 with `loans`): construction method, occupancy and total units are reported on every record.

| Column | Type | Null | Raw source | Rule | Column comment (why it is in this table) |
|---|---|---|---|---|---|
| `loan_id` | `bigint` | no | `lar rowid` | DuckLake `rowid` of the raw row in `duckdata.raw.ffiec.hmda.lar`, read at the build's pinned snapshot. | Join key to loans, one row each: the property the record identifies |
| `activity_year` | `smallint` | no | `lar.activity_year` | Unchanged (`smallint`). Equals the year in `filename`. | Repeated from loans; also half of the join to census_tracts |
| `state_code` | `varchar` | yes | `lar.state_code` | Null when `NA`; else verbatim (two letters). | Property state as reported; null is not rural: location is optional on some |
| `county_code` | `varchar` | yes | `lar.county_code` | Verbatim when it matches `^[0-9]{5}$`; null for `NA`, `na`, `''`, `N/AN/`; any other form fails the build (`codes_formed`). | 5-digit FIPS of the property; codes follow the year (CT 2024, AK 2022) |
| `census_tract` | `varchar` | yes | `lar.census_tract` | Verbatim when it matches `^[0-9]{11}$`; null for `NA` in any case and `''`; any other form fails the build (`codes_formed`). | 11-digit tract as reported; joins census_tracts, within one tract_vintage only |
| `tract_vintage` | `smallint` | no | `lar.activity_year` | `2010` for activity years 2018-2021, `2020` for 2022-2025. A year outside the hand-kept map fails the build. | Census whose boundaries the tract code uses; the same code differs across them |
| `msa_md_code` | `varchar` | yes | `lar.derived_msa_md, lar.ffiec_msa_md_median_family_income` | Null when `derived_msa_md` is `0` or `number(ffiec_msa_md_median_family_income)` is 0 (the publisher found no census record); else verbatim, `99999` (outside any MSA/MD) included. | CFPB lookup from tract, else county; 99999 = outside any metro, null = unknown |
| `msa_md_median_family_income` | `bigint` | yes | `lar.ffiec_msa_md_median_family_income` | Null when the parsed value is 0; else `number(...)`, whole dollars; a negative value fails the build. | Area income of the year, same lookup as msa_md_code; never sum over loans |
| `construction_method` | `varchar` | no | `lar.construction_method` | `1` `site_built`, `2` `manufactured`. | Site-built or manufactured home; modular homes count as site-built |
| `occupancy_type` | `varchar` | no | `lar.occupancy_type` | `1` `principal_residence`, `2` `second_residence`, `3` `investment_property`. | Declared use of this property, not verified; investors are understated |
| `total_units_band` | `varchar` | no | `lar.total_units` | Verbatim (`1`, `2`, `3`, `4`, `5-24`, `25-49`, `50-99`, `100-149`, `>149`); the known stray `0` (one row of 2019) `invalid`. | Units securing the loan as published: exact to 4, bands from 5 (multifamily) |
| `total_units` | `bigint` | yes | `lar.total_units` | The integer when the value is `1` to `4`; else null. | The exact count where the file gives one, 1-4 only; else read the band |
| `property_value_midpoint` | `bigint` | yes | `lar.property_value` | Null when `NA` or `Exempt`, and when `number(property_value)` = 2147483647; else the number, which must be above 0 and end in 5000. | Center of a $10,000 band of the value relied on; use CLTV, not amount/value |
| `property_value_status` | `varchar` | no | `lar.property_value` | `NA` `not_applicable`, `Exempt` `exempt`, `2147483647` `top_coded` (2 to 9 rows a year), else `reported`. | Why the value is null; top_coded = about $2.1 billion or more |
| `manufactured_home_secured_property_type` | `varchar` | no | `lar.manufactured_home_secured_property_type` | `1` `home_and_land`, `2` `home_only`, `3` `not_applicable`, `1111` `exempt`. | Whether land secures a manufactured home; site-built is not_applicable or exempt |
| `manufactured_home_land_property_interest` | `varchar` | no | `lar.manufactured_home_land_property_interest` | `1` `direct_ownership`, `2` `indirect_ownership`, `3` `paid_leasehold`, `4` `unpaid_leasehold`, `5` `not_applicable`, `1111` `exempt`. | How the borrower holds the land under a manufactured home; pairs with the above |
| `multifamily_affordable_units_percent` | `bigint` | yes | `lar.multifamily_affordable_units` | Null when `multifamily_affordable_units` is `NA` or `Exempt`; else `number(multifamily_affordable_units)`. The parsed value must be whole. Must lie in 0 to 100. | Income-restricted share of units, a percent, not a count; 5+ unit dwellings only |
| `multifamily_affordable_units_status` | `varchar` | no | `lar.multifamily_affordable_units` | `not_applicable` when `multifamily_affordable_units` is `NA`; `exempt` when `Exempt`; else `reported`. | Why the share is null: not_applicable (under 5 units, some 5+) or exempt filer |
| `dd_effective_date` | `date` | no | `lar.dd_effective_date` | Carried unchanged from the raw row. Always March 1 of `activity_year` + 1 (the filing deadline); `effective_matches_period` asserts it. | March 1 after the activity year; not the date the property was valued |
| `dd_as_at_date` | `timestamptz` | no | `lar.dd_as_at_date` | Carried unchanged from the raw row. The `Last-Modified` of the snapshot zip. | Last-Modified of the snapshot LAR zip; one value on every row of the year |
| `dd_sourced_at` | `timestamptz` | no | `lar.dd_sourced_at` | Carried unchanged from the raw row. The start of the dd-scrape run that downloaded the row; never the build's clock. | Run that fetched the raw row; traces the property row to its download |

Table comment:

```
Where the property is and what kind of dwelling it is

One row per record, joined to loans on loan_id: not one row per house
Location is as the lender reported it; msa_md_ columns are the CFPB's lookup
Tract codes are 2010 tracts to 2021, 2020 tracts after: see tract_vintage
Join census_tracts on (activity_year, census_tract) for tract context
Value and unit counts cover all collateral when a loan has several properties
```

### `census_tracts`

The census context the CFPB appends to every record, once per tract and year instead of once per record: population, minority share, relative income, housing stock.

- Grain: One row per census tract and activity year, for the tracts that at least one record of the year names.
- Key (unique, never null): `(activity_year, census_tract)`
- Rows: The distinct `census_tract` values of the year's snapshot LAR rows that match `^[0-9]{11}$` and have a census record (`ffiec_msa_md_median_family_income` not 0). The six `tract_` columns hold one value per tract and file (`one_value_per_tract` asserts it), so the row is that value.

| Column | Type | Null | Raw source | Rule | Column comment (why it is in this table) |
|---|---|---|---|---|---|
| `activity_year` | `smallint` | no | `lar.activity_year` | Unchanged (`smallint`). Equals the year in `filename`. | Half of the key: the appended values are those of this year's FFIEC census file |
| `census_tract` | `varchar` | no | `lar.census_tract` | Verbatim; matches `^[0-9]{11}$`. | Half of the key and the join to subject_properties; 11-digit GEOID |
| `tract_vintage` | `smallint` | no | `lar.activity_year` | `2010` for activity years 2018-2021, `2020` for 2022-2025; a year outside the hand-kept map fails the build. | Census whose boundaries the code uses; never compare a code across vintages |
| `acs_vintage` | `varchar` | no | `lar.activity_year` | `2011-2015` for activity years 2018-2021, `2016-2020` for 2022-2025; a year outside the hand-kept map fails the build (the FFIEC refreshes its census data in 2027). From 2022 the population, and the minority share computed from it, are the 2020 Census count on 2020 tracts, not ACS estimates. | ACS behind income and housing; from 2022, population and minority: 2020 Census |
| `population` | `bigint` | yes | `lar.tract_population` | `number(tract_population)`, whole. Null when 0 on an island-area tract (state FIPS `60`, `66`, `69`, `78`), where the publisher zero-fills fields its source leaves empty. | Tract total, a constant per tract and year: here once so it is never summed |
| `minority_population_percent` | `double` | yes | `lar.tract_minority_population_percent` | `round(number(...), 2)`. Null when `tract_population` is 0 (0 / 0), and when 0 on an island-area tract (state FIPS `60`, `66`, `69`, `78`). | Share not non-Hispanic White alone; rounded to 2 places, raw has float noise |
| `tract_to_msa_income_percent` | `double` | yes | `lar.tract_to_msa_income_percentage` | `number(...)`; null when 0 (never a real 0%: the tract's median income is unavailable). | Tract income relative to its area; whole percent in most years, 2 places in 2023 |
| `owner_occupied_units` | `bigint` | yes | `lar.tract_owner_occupied_units` | `number(...)`, whole. Null when 0 on an island-area tract (state FIPS `60`, `66`, `69`, `78`). | Owner-occupied housing units, an ACS estimate; a per-tract constant |
| `one_to_four_family_homes` | `bigint` | yes | `lar.tract_one_to_four_family_homes` | `number(...)`, whole. Null when 0 on an island-area tract (state FIPS `60`, `66`, `69`, `78`). | Housing units in 1-4 family structures, an ACS estimate; units, not buildings |
| `median_housing_age_years` | `bigint` | yes | `lar.tract_median_age_of_housing_units` | The number when `median_housing_age_status` is `reported`; else null. | Median age at the ACS end year (2015 or 2020), not at the activity year |
| `median_housing_age_status` | `varchar` | no | `lar.tract_median_age_of_housing_units, lar.tract_population, lar.activity_year` | With `a` the parsed value. Both vintages: `a` = -1 `unavailable`. `acs_vintage` `2011-2015`: `a` = 0 `unavailable`; `a` = 76 `top_coded` (76 or more); else `reported`. `acs_vintage` `2016-2020`: `a` = 0 with `tract_population` 0 `unavailable`; `a` = 0 otherwise `oldest_or_unavailable` (built 1939 or earlier for most such tracts, not computable for the rest); `a` = 6 `bottom_coded` (6 or less); else `reported`. | Why the age is null: the censoring codes differ between the two ACS vintages |
| `dd_effective_date` | `date` | no | `lar.dd_effective_date` | The max over the year's LAR rows that name the tract (one value per partition). Always March 1 of `activity_year` + 1 (the filing deadline); `effective_matches_period` asserts it. | March 1 after the activity year, as on the records that name the tract |
| `dd_as_at_date` | `timestamptz` | no | `lar.dd_as_at_date` | The max over the year's LAR rows that name the tract (one value per partition). The `Last-Modified` of the snapshot zip. | Last-Modified of the snapshot file whose records name the tract |
| `dd_sourced_at` | `timestamptz` | no | `lar.dd_sourced_at` | The max over the year's LAR rows that name the tract (one value per partition). The start of the dd-scrape run that downloaded the row; never the build's clock. | Run that loaded those records; equal to loans for the same year |

Table comment:

```
Population, income and housing context of a property's tract

One row per tract and year, not per loan: join, never sum over loans
Join subject_properties on (activity_year, census_tract)
Only tracts with at least one HMDA record that year are listed
FFIEC census file: ACS 2011-2015 to 2021, then ACS 2016-2020 and Census 2020
Median housing age is censored: read median_housing_age_status first
```

## What is not carried, and how to get it

| Raw rows, columns or values | Why left out | How to get it |
|---|---|---|
| The dynamic product (`hmda.dynamic_*`) | Two captures of the same filings must not share a table | `duckdata.raw.ffiec.hmda`, one `filename` at a time, compared by `lei` |
| `derived_loan_product_type` | Equal to `loan_type` and `lien_status` on every snapshot row (0 mismatches, measured on raw) | `loan_type \|\| ':' \|\| lien_status` in the labels of `loans` |
| `derived_dwelling_category` | Equal to `total_units` (1-4 or more) and `construction_method` on every snapshot row but the one whose `total_units` is the stray `0` | `total_units is not null` (1-4) with `construction_method` |
| `co_applicant_age`, `co_applicant_age_above_62` and `co_applicant_credit_score_type` on records with no co-applicant row | The row they would sit on does not exist. On such records the age is `9999` or `8888` except on 580 (2024) to 39,149 (2018) records, and the score type is `10`, `9` or `1111` except on 212 (2024) to 7,732 (2020). The other co-applicant columns hold only their "no co-applicant" code or `''` there | Raw row `rowid = loan_id` |
| `calendar_quarter` (TS) | A constant `4`; 16 rows of the 2022 snapshot hold other values, cause unknown | `duckdata.raw.ffiec.hmda.ts` |
| The `+4` of `respondent_zip_code` | A ZIP is kept as the 5-digit code | Raw TS |
| Overflow artefacts: `loan_amount` negative or `2147483647` (5 rows), `property_value` `2147483647` (2 to 9 rows a year) | Not amounts; the clean value is null (`property_value_status` = `top_coded`) | Raw row `rowid = loan_id` |
| The raw code of a value labelled `invalid` | Outside the column's code list | Raw row `rowid = loan_id` |
| The slot position of an ethnicity, race, AUS or denial code | Slots carry no rank; list order is slot order, with empty slots closed up | Raw row |
| `filename` | Constant per year once the product is fixed | `'hmda.snapshot_' \|\| activity_year \|\| '_lar'` |

Deliberately not derived, because each is analysis with more than one defensible rule: a record kind, a co-applicant
flag on `loans`, a single race or ethnicity per person or per record beyond the CFPB's, a retail or wholesale channel,
a rate-type flag (fixed or adjustable), a higher-priced flag, an income band or a tract income level, a state
back-filled from the county, a filer type, an MSA series on one delineation, and any outlier flag. Nothing is
clipped, rescaled, imputed or deduplicated.

## Null policy

- A null always has one stated meaning, and where a column has two reasons for having no value the reason is a
  value of the status column beside it. `value_matches_status` asserts that a number is null exactly when its
  status is not `reported`.
- Keys, labels, statuses, lists and lineage are `not null` in the DDL. Nullable: the numbers, the yes/no flags that
  have an exempt code, the three location codes, `msa_md_code`, `tax_id`, `respondent_zip_code`, the three `_observed` flags,
  `age_62_or_older`, `total_units`, `debt_to_income_percent`.
- A list is never null and holds no null element; an empty list is explained by its status.
- A published 0 stays 0: `interest_rate` (a real rate from 2019), `income_dollars`, the fee totals,
  `prepayment_penalty_term_months`, `multifamily_affordable_units_percent`, and the tract counts outside the island
  areas. A blank `discount_points` or `lender_credits` is the 0 the FIG asks for.
- A 0 becomes null only where the publisher writes it for "no value": `tract_to_msa_income_percent`,
  `msa_md_median_family_income`, the minority share of a tract without population, and the counts of island-area
  tracts, whose source fields are empty in some years (measured on raw: every island tract has 0 in
  `tract_minority_population_percent` and `tract_one_to_four_family_homes` in every year, and every one has 0
  population in 2022). The island rule cannot tell an empty field from a real 0 in a year whose source fills the
  field: joined to the CFPB's census file of each year, at most 3 island tracts a year hold a real 0 that the table
  shows as null (population 2 tracts in 2018, 3 in 2020, 2 in 2021, 2 in 2025; owner-occupied units 2 in 2021, 1 in
  2023, 2 in 2025), for example Guam `66010950100` in 2025, 0 owner-occupied units. No null stands where the file
  has a positive number.

## What a build guarantees

`dd-clean ffiec build` builds each table for each year raw holds a snapshot of (or the `--year`s named), one
transaction per table and year that replaces that year only. A year that fails a check keeps its previous rows and
the run exits 1. Every read of one build is pinned to one lake snapshot.

| Check | Invariant |
|---|---|
| `unique_key` | One row per key |
| `labels_found` | Every raw value of a coded column is in its code list, the known strays included (checked on the raw rows of each band, so the column and value are named); only the nullable columns are null; no list holds a null |
| `value_matches_status` | A number is null exactly when its status is not `reported` (the parse held to its tokens); `age_62_or_older` is null exactly when `age_band` is not a band. A list and its status, `debt_to_income_percent` and `total_units` are computed from the column they would be checked against and hold by construction |
| `effective_matches_period` | `dd_effective_date` = March 1 of `activity_year` + 1 |
| `rows_reconcile` | The year's keys are exactly raw's under the table's row rule, restated as a DuckDB predicate on raw: the row count and, on the loan-grain tables, the min, max and sum of `loan_id` |
| `keys_in_loans` (every table but `loans` and `filers`) | `loans` holds exactly the row ids of the raw partition's current upload for the year, with the same `dd_as_at_date` and `dd_sourced_at`: a `loans` built from an earlier load of raw fails the child and names the fix |
| `filer_found` (`loans`) | Every (`activity_year`, `lei`) has its row in the snapshot TS |
| `values_numeric` | Every free value that is not a documented token parses as a finite number; integer columns are whole and below 2^53 (a float holds them exactly); `multifamily_affordable_units` lies in 0 to 100; the area income is not negative; a tract's housing age is -1, 0, or 0 to 76 (2011-2015 ACS) or 6 to 80 (2016-2020 ACS), its minority share 0 to 100, its counts and income ratio not negative |
| `codes_formed` | The identifiers kept verbatim have their form: `lei` 20 capitals or digits (the TS's after `upper()`), `state_code` two capitals or `NA`, `derived_msa_md` 5 digits or `0`, `county_code` 5 digits and `census_tract` 11 or a form of `NA` or blank, `respondent_state` two capitals, `tax_id` `NN-NNNNNNN`, `respondent_zip_code` `NNNNN`, `NNNNN-NNNN` or 3-4 digits; `respondent_name` and `respondent_city` neither blank nor padded; `lar_count` above 0 |
| `one_load` | The partition's current upload holds one `dd_as_at_date` and one `dd_sourced_at` |
| `fees_only_on_loans` | A record that is not originated or purchased has `NA` or `Exempt` in all five fee columns |
| `fee_total_one_basis` | The two fee totals are never both numbers, and are `Exempt` together |
| `fees_not_negative` | No fee amount is below 0 (edits V672-V676) |
| `channel_exempt_together` (`loans`) | `submission_of_application` and `initially_payable_to_institution` are `1111` together |
| `hoepa_only_on_loans` (`loans`) | `hoepa_status` is `3` on every record whose `action_taken` is not `1` or `6` |
| `flags_exempt_together` | The four non-amortizing flags are `1111` together |
| `states_alone` | A non-value code in slot 1 (every code of the field's status list, its strays included: ethnicity `3`, `4`, `5`, and `24` on the applicant, `8` on the co-applicant; race `6`, `7`, and `-1` on the applicant, `8` on the co-applicant; AUS `6`, `1111`; denial `10`, `1111`) leaves the other slots empty |
| `denials_have_reasons` | Reasons `1`-`9` occur only on `action_taken` `3` and `7`, and `10` never does |
| `observed_follows_code` | A co-applicant `_observed` flag is `4` exactly when its field is the "no co-applicant" code (the applicant's flags have no `4`: `labels_found`) |
| `midpoints_formed` | Every `property_value` number but `2147483647` is above 0 and ends in 5000; so is every `loan_amount` but the overflows (negative, or `2147483647`) of activity years to 2020, so `loan_amount_midpoint` is null only on them |
| `one_value_per_tract` | A tract has one value of each `tract_` column in the partition |
| `census_record_consistent` | `derived_msa_md` = `0` only where the area income is 0 |
| `derived_recompute` | The two dropped `derived_` columns equal their recomputation on every row with a valid `total_units` |
| `codes_in_force` | Credit score codes `11` not before 2022 and `12`-`15` not before 2024; AUS code `7` not before 2021 |

The checks from `values_numeric` down are assumptions about raw that the schema bakes in; each holds on the eight
snapshot partitions (every table's `raw_checks` run on every year of the live lake, 2026-12-08). They run as DuckDB
predicates on raw, so only offending rows cross. `unique_key`, `labels_found`, `value_matches_status` and
`effective_matches_period` run on each built band (on the whole frame for `census_tracts` and `filers`).
`rows_reconcile` and `keys_in_loans` run inside the write's transaction, after the insert, for a loan-grain table;
for `census_tracts` and `filers` they run on the built frame just before the `replace`, which then checks the
count it wrote (so for them `keys_in_loans` is not atomic with the write).

## Build

`dd-clean ffiec build [hmda.<table> ...] [--year YYYY ...]`, wired as `dd-clean fred build` is: a cyclopts
sub-app `hmda` of `dd_clean.cli`, the package `dd_clean.ffiec.hmda`, the literal
`HmdaTable = Literal["hmda.filers", "hmda.loans", "hmda.applicants", "hmda.underwriting", "hmda.repayment_terms", "hmda.origination_fees", "hmda.subject_properties", "hmda.census_tracts"]`,
and `"ffiec.hmda"` added to `duckdata.DataSet`. With no table named it builds all eight in that order (`filers`
and `loans` first: the others check against `loans`). `just refresh hmda` runs it after the fetch.

A year does not fit in memory the way the other builds work. Measured on `applicants`, the widest table (34 raw
columns in, 1.46 rows out per record), writing to a scratch DuckLake from the live lake read-only:

| Approach | Measured | Verdict |
|---|---|---|
| The default: read the year, collect one frame, check it, `replace` | 2023, the smallest year (11,483,889 records): 15.6 GB peak RSS, 31 s. 2021 has 2.3 times the rows | Rejected |
| Bands of 2 million records, one `insert` per band, all in one transaction | 2023: 6.6 GB peak. RSS grows 0.6 to 0.9 GB per band until the commit, also with a plain DuckDB file as the target and with the reads on a second connection | Rejected: about 15 GB for 2021 (extrapolated) |
| The same with a commit per band | 2023: 3.7 GB, flat, 18 s | Rejected: a year would be replaced band by band, and a failure would leave it half rebuilt with nothing to show it |
| Each band copied into a `temp` table and inserted from it, one transaction | 2023: 9.3 GB peak: a dropped `temp` table is also kept until the commit | Rejected |
| One `insert` per year, fed by a stream of bands | 2021, the largest year (26,124,552 records, 38,246,487 rows out), bands of 1 million: 3.0 GB peak RSS in 79 s with 4 threads and a 4 GB `memory_limit` on both connections; 4.3 GB in 37 s at `open_lake`'s defaults (16 threads, no limit). Bands of 2 million: 5.0 GB, 76 s. `loans` 2021, bands of 2 million: 4.6 GB, 31 s. The build as written, measured on a build: 4.6 GB, 40 s | Used |

The build of one table and year:

1. Pin the lake snapshot. Run the assumption checks on the raw partition (`raw_checks`).
2. Split the `rowid` range of the partition's current upload into bands of 1,000,000 ids (27 bands for 2021).
3. A polars IO source (`polars.io.plugins.register_io_source`) yields one frame per band: the band is read on a
   second, read-only connection with the projection and `filename = ? and rowid between ? and ?` pushed into the
   DuckLake scan, built with polars expressions (every rule above is per row, so no join or group is needed), checked
   (`band_checks`), sorted by the key and yielded. Both connections run at `open_lake`'s defaults.
4. On the write connection, in one transaction: delete the year, one `insert ... by name` from
   `collect_batches(engine="streaming", lazy=True)` of that source (which refuses a pushed-down filter, projection
   or limit: the insert takes the whole year), then `rows_reconcile` against raw and `keys_in_loans`
   (`written_checks`), then commit. A check that fails inside a band
   raises through the stream as a DuckDB error and rolls the year back; the build re-raises the check's own
   `AssertionError`.

polars marks the IO-source API unstable (2.2). If it changes, the fallback is the commit per band, with the band's id
range in the delete, at the cost named in the table.

`census_tracts` reads its columns in the same bands, keeps the distinct tracts of each band and then of the year
(at most 84,136 rows), and is written with the default `replace`; `filers` is a few thousand rows a year and uses the
default read and `replace`.

`_polars.read(..., rowid="loan_id")` selects the virtual `rowid` (the relation is built from
`select rowid as loan_id, * from <table> at (version => n)`, through which the filter on `loan_id` is still pushed
into the scan). The migration switches data inlining off for the schema before the creates, as V19 does, because
`applicants` and `underwriting` hold list columns.

Measured on a build of every table and year from the live lake read-only into a scratch DuckLake with a DuckDB-file
catalog (2026-12-08, bands of 1,000,000, `open_lake`'s defaults), peak RSS of the process and wall time:

| Table | Peak RSS, any year | 2021 (largest) | All 8 years |
|---|---:|---:|---:|
| `filers` | 0.3 GB | 0.4 s | 3 s |
| `loans` | 4.6 GB | 16 s | 90 s |
| `applicants` | 4.6 GB | 40 s | 220 s |
| `underwriting` | 3.4 GB | 21 s | 115 s |
| `repayment_terms` | 3.3 GB | 10 s | 55 s |
| `origination_fees` | 2.9 GB | 8 s | 45 s |
| `subject_properties` | 4.2 GB | 13 s | 70 s |
| `census_tracts` | 2.1 GB | 8 s | 45 s |

All eight tables of the eight years: about 11 minutes, 8.1 GB on disk in 549 files (877 MB for 2018 to 1,568 MB for
2021), the largest file 17.6 MB (under the 25 MiB Pages limit). Every rebuild adds a full copy until snapshots are
expired.

The build on the live lake (2026-12-08, `dd-clean ffiec build` with no argument, Postgres catalog, commits included):
all eight tables and eight years, exit 0, 15 min 27 s wall, 4.47 GB peak RSS. The tables it wrote, measured on the
lake afterwards: 550 files, 8.14 GB (`subject_properties` 2.26 GB in 144 files, `origination_fees` 1.38 GB, `underwriting`
1.30 GB, `applicants` 1.17 GB, `loans` 1.05 GB, `repayment_terms` 0.97 GB, `census_tracts` 9.9 MB, `filers` 2.2 MB), the
largest file 17.5 MB. Rows per table and year are those of the [reference table](#reference-figures-a-correct-build-reproduces).

### Layout

`incubator/V24` sorts each table, and the build's one insert per year writes it in that order: zstd, Parquet V2
(which delta-encodes `loan_id`), files of about 20 MB. Rewritten on 2026-12-11: the eight tables went from 549 files
and 8.14 GB to 192 files and 3.33 GB, the largest 21.5 MiB.

| Table | Sorted by | What it prunes |
|---|---|---|
| `loans` | `action_taken, loan_id` | One action is a few files of each year (`denied` 2023: 6.1 MB against 86.7 MB) |
| `applicants` | `applicant_role, loan_id` | One role (`co_applicant`: 41.8 MB against 226.8 MB on 2021) |
| `underwriting` | `loan_id >> 20, denial_reasons_status, debt_to_income_band, loan_id` | Buckets of about a million `loan_id`s keep the join from `loans` pruning; status and DTI cluster inside each |
| `repayment_terms`, `origination_fees` | `loan_id` | One loan is in one file: a join from a filtered `loans` reads few row groups |
| `subject_properties` | `state_code, county_code, census_tract, loan_id` | One state or county (California 2023: 4.3 MB against 187 MB); a `loan_id` range costs about 3 times what it did |
| `census_tracts` | `activity_year, census_tract` | Already in this order: one file a year |
| `filers` | `lei, activity_year` | Merged into one file out of band, as the QCEW [layout](../../bls/qcew/clean_tables.md#layout) shows (the build writes a file a year): a lender's history is one row group |

The sorted insert holds the whole year, and the build sets no `memory_limit`: `applicants` 2021 peaks at
14.5 GB RSS in 51 s (7.8 GB in 56 s under 4 GB, 5.8 GB in 63 s under 2 GB, if one is set). The figures in the table above
predate the sort.

## Deviations from the design

Where the build differs from the design committed in `8b58f98`, and why:

| Design | Build | Why |
|---|---|---|
| The column comments of `activity_year` and the three lineage columns repeated word for word across the child tables | A comment of its own per table (the rule tables above) | Every column comment says why the column is in that table; a repeated one says nothing about the table |
| `labels_found`: a code without a label leaves a null that the check refuses | The raw value of every coded column is checked against its code list in each band, before the build's nulls | A nullable flag's null cannot tell `1111` from an unknown code; checking the raw value names the column and the value |
| `midpoints_formed` on `property_value` only | Also on `loan_amount`: every number but the overflows (negative, `2147483647`) ends in 5000 | The rule nulls any amount that is not a midpoint, so without it a new malformed amount would become a null silently |
| No format check on the identifiers kept verbatim | `codes_formed` (`lei`, `state_code`, `derived_msa_md`, the TS's `lei`, `respondent_state`, `tax_id`) | The rules say they "must match" a form; `values_numeric` also bounds `multifamily_affordable_units` to 0-100 as its rule says |
| The known strays listed with their years | Tolerated in any year, as `invalid` | A stray recurring in another year is the same defect; a new value still fails |

Nothing else differs: every table, column, type, row rule and reference figure above was reproduced by the build.

## Using the tables

- **Fix `activity_year` and filter `action_taken` first.** Files are laid out for it (see [Layout](#layout)). A
  row of `loans` is a record, not a loan. Originations are
  `action_taken = 'originated'`; applications are every action but `purchased` and the two `preapproval_` ones.
  Never add `originated` and `purchased`: a purchased loan can be another filer's origination.
- **Join on `loan_id`**, with `activity_year` on both sides so files are pruned:
  `join hmda.<table> using (activity_year, loan_id)`. `underwriting`, `repayment_terms` and
  `subject_properties` have exactly one row per `loans` row. An inner join to `origination_fees` keeps originated and
  purchased loans only. A join to `applicants` doubles joint applications unless `applicant_role` is fixed.
- **Never add rows of `census_tracts` over loans.** Join it to `subject_properties` on
  `(activity_year, census_tract)` to describe a loan's tract; count tracts from `census_tracts` itself. The same
  holds for `msa_md_median_family_income`: one value per area and year, repeated.
- **`loan_amount_midpoint` is the center of a $10,000 band** (true amount within -5,000 and +4,999; `5000` means
  under $10,000), and it is a note amount, a credit limit, a principal limit, a balance or a requested amount
  depending on `action_taken`, `open_end_line_of_credit` and `reverse_mortgage`. Sums are approximate and only
  meaningful within one kind. Do not compute loan-to-value from the two midpoints: use
  `combined_loan_to_value_ratio`.
- **`income_dollars` is the raw figure times 1,000**: rounded to $1,000 by the filer, relied-on income of possibly
  several people, negative on 4,959 to 14,358 rows a year and 0 on 82,693 to 366,835.
- **Bound the free values yourself.** Published extremes are real rows: rates up to 795,000, terms up to 715,180
  months, CLTV up to 100 billion. The FIG's own warning thresholds: `interest_rate <= 20` (and not between 0 and 0.5),
  `loan_term_months <= 600`, `combined_loan_to_value_ratio between 1.5 and 150`, `income_dollars < 10000000`.
  Sentinels typed as numbers survive (`1111`, `8888`, `999` in the term columns of 2018-2021, `1111` as a rate in
  2018-2020: 364, 321 and 209 rows); the same bounds remove them. The fee amounts have no bound either: one 2025
  `total_loan_costs` of $110,377,000,000 is 70.6% of the year's sum, and one 2019 `lender_credits` 47.3% of that
  year's; 137 loans of 2025 (146 of 2024) have `total_loan_costs` above `loan_amount_midpoint` and hold 70.8% of the
  2025 sum. Prefer medians, or bound with `total_loan_costs < loan_amount_midpoint`.
- **Exempt is unknown, not "no".** A null yes/no flag outside `applicants` (whose null `_observed` flags and
  `age_62_or_older` mean not applicable), or a status of `exempt`, comes only from small banks and credit unions,
  so statistics on exemptable columns over-represent large lenders. Do not count
  `intro_rate_period_status = 'exempt'` as fixed rate or a null `open_end_line_of_credit` as closed-end.
- **Bands sort by a list, not as text.** Debt-to-income: `<20%`, `20%-<30%`, `30%-<36%`, `36` ... `49`, `50%-60%`,
  `>60%`. Age: `<25`, `25-34`, `35-44`, `45-54`, `55-64`, `65-74`, `>74`. Units: `1`-`4`, `5-24`, `25-49`, `50-99`,
  `100-149`, `>149`.
- **Subgroups do not imply their parent.** An applicant may select `mexican` without `hispanic_or_latino`, or
  `chinese` without `asian`: test the whole family with `list_has_any`.
- **Tract codes are 2010 tracts through 2021 and 2020 tracts from 2022**; `msa_md_code` is comparable as a code only
  within 2018, 2019-2023 and 2024-2025; `median_housing_age_years` is rebased by five years at 2022
  ([geography_and_comparability.md](geography_and_comparability.md)).
- **Fee columns are not one measure.** `total_loan_costs` and `total_points_and_fees` follow different regulations and
  are alternatives; `discount_points` includes points paid by anyone; `lender_credits` is a lower bound. Do not add
  or net them. A 0 in `discount_points` or `lender_credits` is always a filed blank: on loans with a
  `total_loan_costs` it is the zero the FIG asks for; restrict to `total_loan_costs is not null` where a blank
  beside no Closing Disclosure total (62,856 to 216,558 loans a year) should not count as a zero.

```sql
-- Denial rate by the applicant's race selections, CFPB denominator, 2024
select a.race_status, list_sort(a.races) as races,
       count(*) filter (where l.action_taken = 'denied') / count(*) as denial_rate, count(*) as decided
from duckdata.data.ffiec.hmda.loans l
join duckdata.data.ffiec.hmda.applicants a using (activity_year, loan_id)
where l.activity_year = 2024 and a.applicant_role = 'applicant'
  and l.action_taken in ('originated', 'approved_not_accepted', 'denied')
group by all order by decided desc;

-- Joint or solo: count the people on each record
select n_people, count(*) from (
    select loan_id, count(*) as n_people
    from duckdata.data.ffiec.hmda.applicants where activity_year = 2024 group by loan_id
) group by all;

-- Loans by tract income level: the level is derived here, not stored
select case when t.tract_to_msa_income_percent < 50 then 'low' when t.tract_to_msa_income_percent < 80 then 'moderate'
            when t.tract_to_msa_income_percent < 120 then 'middle' else 'upper' end as tract_income_level,
       count(*) as originations
from duckdata.data.ffiec.hmda.loans l
join duckdata.data.ffiec.hmda.subject_properties p using (activity_year, loan_id)
join duckdata.data.ffiec.hmda.census_tracts t using (activity_year, census_tract)
where l.activity_year = 2024 and l.action_taken = 'originated' and t.tract_to_msa_income_percent is not null
group by all;

-- A column that was left in raw, for a handful of loans
select r.co_applicant_age, r.derived_dwelling_category
from duckdata.raw.ffiec.hmda.lar r
where r.filename = 'hmda.snapshot_2024_lar' and r.rowid in (select loan_id from my_sample);
```

**Joins** to the rest of the lake are by geography and year only: `subject_properties.county_code` is the 5-digit
county FIPS of `duckdata.data.bls.qcew.county_annual.area_code`, and `msa_md_code` is a CBSA or Metropolitan Division
code ([relationships_and_crosswalks.md](relationships_and_crosswalks.md)).

## Reference figures a correct build reproduces

Rows per table and year, measured on raw 2026-12-08 with the row rules above and reproduced exactly by a build the same
day and by the build on the live lake, whose tables hold these counts (snapshot partitions as loaded on 2026-12-06;
the 2025 snapshot was posted 2026-06-23, the others 2025-11-21):

| Year | `filers` | `loans`, `underwriting`, `repayment_terms`, `subject_properties` | `applicants` | `origination_fees` | `census_tracts` |
|---|---:|---:|---:|---:|---:|
| 2018 | 5,683 | 15,119,651 | 22,250,944 | 9,724,003 | 72,976 |
| 2019 | 5,508 | 17,545,457 | 25,991,976 | 11,590,934 | 72,949 |
| 2020 | 4,475 | 25,551,868 | 37,960,825 | 17,297,284 | 73,047 |
| 2021 | 4,333 | 26,124,552 | 38,246,487 | 17,676,178 | 73,053 |
| 2022 | 4,460 | 16,080,210 | 23,294,930 | 9,951,826 | 84,136 |
| 2023 | 5,113 | 11,483,889 | 16,799,162 | 6,954,643 | 83,966 |
| 2024 | 4,908 | 12,229,298 | 17,820,590 | 7,449,365 | 83,890 |
| 2025 | 4,782 | 13,543,606 | 19,841,571 | 8,405,955 | 83,917 |

A build of every table and year also reproduced every figure below but 7, which is a property of raw; each of the
others was read again from the tables of the live lake after its build.

| # | Source | Query | Value |
|---|---|---|---|
| 1 | [CFPB summary of 2022 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending/): 16.1 million records from 4,460 filers | `count(*)` of `loans` and of `filers`, `activity_year = 2022` | 16,080,210; 4,460 (measured on raw) |
| 2 | Same: 8.4 million originations, 1.6 million purchased loans, about 201,000 preapproval requests, 14.3 million applications | `count(*)` of `loans` 2022 by `action_taken`: `originated`; `purchased`; the two `preapproval_`; all others with `originated` | 8,394,278; 1,557,548; 200,569; 14,322,093 (measured on raw) |
| 3 | CFPB filer counts of the snapshots ([summaries](https://www.consumerfinance.gov/data-research/hmda/summary-of-2023-data-on-mortgage-lending/)): 5,683; 5,508; 4,475; 4,338; 4,460; 5,113; 4,908 | `count(*)` of `filers` by `activity_year`, 2018-2024 | as the table above; 2021 is 4,333 in the lake's posting of the snapshot |
| 4 | Records by action, 2024 | `count(*)` of `loans` 2024 by `action_taken`, in code order 1 to 8 | 6,176,052; 360,560; 2,099,966; 1,536,699; 581,629; 1,273,313; 47,427; 153,652 (measured on raw) |
| 5 | Loans not sold in the year, 2024 | `count(*)` of `loans` 2024, `purchaser_type = 'not_sold_in_year'` | 2,652,597 (measured on raw) |
| 6 | Co-applicant rows | `count(*)` of `applicants`, `applicant_role = 'co_applicant'`, 2018 and 2024 | 7,131,293; 5,591,292 (measured on raw) |
| 7 | Exact duplicates are kept | `count(*)` of `loans` 2023 minus the distinct raw rows | 26,180 (measured on raw) |
| 8 | Null amounts | `count(*)` of `loans` where `loan_amount_midpoint is null`, by year | 1 (2018), 3 (2019), 1 (2020), 0 after (measured on raw) |
| 9 | Top-coded property values | `count(*)` of `subject_properties` where `property_value_status = 'top_coded'`, 2018-2025 | 6, 2, 9, 6, 8, 4, 7, 6 (measured on raw) |
| 10 | Records without a census record | `count(*)` of `subject_properties` where `msa_md_code is null`, 2018-2025 | 394,741; 386,599; 305,936; 281,171; 297,051; 330,859; 295,674; 299,188 (measured on raw) |
| 11 | Records outside any MSA/MD, 2024 | `count(*)` of `subject_properties` 2024, `msa_md_code = '99999'` | 1,484,993 (measured on raw) |
| 12 | Income, 2024 | `count(income_dollars), sum(income_dollars)` of `underwriting` 2024 | 10,453,014; 3,358,256,632,000 (measured on raw) |
| 13 | Zero rates | `count(*)` of `repayment_terms` where `interest_rate = 0`, 2018-2025 | 0; 47,180; 67,813; 74,124; 57,865; 78,967; 82,473; 79,023 (measured on raw) |
| 14 | Fee totals, 2024 | `count(total_loan_costs), count(total_points_and_fees)` of `origination_fees` 2024 | 5,503,315; 106,869 (measured on raw) |
| 15 | Statuses of each number and label counts of each coded column, with the years they move in | Per column, the Presence cell of [hmda_clean_data_dictionary.md](hmda_clean_data_dictionary.md) | measured on the built tables; size on disk, build time and peak memory are under [Build](#build) |

The dynamic counts in [limitations.md](limitations.md#snapshot-and-dynamic) are not reference figures: they drift.
