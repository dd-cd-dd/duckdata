# Reading the fields

What the text in the columns looks like and how to turn it into values. Raw keeps it as sent. Counts are of the crawl of 2026-12-31, years 2002 to 2026.

## Null and blank

- **Null: the element is not in the file.** That period's or that filer's files lack it.
- **Blank (`''`): it is there and empty.** The line of the form was not filled in.
- **Lists have blank items.** The XML carries every line of the printed form, used or not: nine lobbyists for each issue, nine issue areas on an LD-1, two foreign entities. On an LD-203 of up to the end of 2018 the first contribution and the first PAC are blank ones. 73% of the lobbyist items are blank. Filter on the name or code before counting.

```sql
with archives as (
    from duckdata.raw.house.lobbying_disclosures.archives
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filename)
),
issues as (
    select member_name, unnest(alis, max_depth := 2)
    from duckdata.raw.house.lobbying_disclosures.reports
    join archives using (filename, dd_sourced_at)
    where filename = 'LD/2026_4thQuarter_XML.zip'
),
people as (
    select member_name, issue_area_code, unnest(lobbyists, max_depth := 2) from issues
)
select issue_area_code, count(distinct (lobbyist_first_name, lobbyist_last_name)) as lobbyists
from people
where lobbyist_last_name <> ''
group by all
order by lobbyists desc;
```

**Unnest in the `select` list, as here.** `from reports, unnest(alis)` joins each report to its list, and over all years took minutes and more than 2 GB where this takes seconds.

## Contact details are withheld

The forms ask for a contact's name, telephone and e-mail, and the files mostly do not have them: the element is left out **where the filer filled it in** and is there, blank, where not. So `contact_phone` null means a US telephone was given, and blank that none was (inference: for 2016 on, `contact_intl_phone` is null on the reports whose `contact_phone` is blank, and on one other).

- **In the clean tables** both are null, and `absent_fields` names the fields whose element is not in the file: `list_contains(absent_fields, 'contact_phone')` is a telephone withheld.
- **Files of to early 2015** lack both telephones on 118,946 reports: there the missing element says nothing.
- **LD-203 likewise:** the filer's address, filled on 62 reports only, and `lobbyist_id`, null on lobbyists' reports. The name of a registrant's contact is there, in `contact_name`.
- **A few files keep them:** 1,015 reports and 357 registrations have a name, telephone or e-mail. The House seems to mean to leave these out, so take care with republishing them.

## Dates

| Column | Looks like | Note |
|---|---|---|
| `signed_date` | `1/20/2026 3:54:39 PM`; to early 2015 also `01/21/2014` | New York time. 118,987 reports and 5,782 registrations have the day alone, one report nothing. `dd_effective_date` is the day as a date |
| `effective_date`, `termination_date` | `1/1/2025`, `09-15-2025`, `4.25.25` | Typed. Two-digit years, dashes and full stops occur |
| `contributions[].date` | `07/15/2026`, `7/25/25`, `7.16.26`, `7-15-25` | Typed: month, day, year. 4,217 have a year other than the report's |
| `convictions[].conviction_date` | As typed | |

`report_year` is the year in `filename`, but for three LD-203 reports for 2009 in the ZIP of the first half of 2008; on the forms with dates typed by hand, trust the period and not the date.

## Amounts of reports

`20000.00`: no sign, comma or currency. A cast works on all but one (`10,000.00`) once blanks are null. [What a blank means](amounts.md#a-blank-amount).

## Contribution amounts

Typed. 657,783 of 3,126,024 do not cast to a number as they are: they have commas, mostly in reports for the years to 2016, or spaces or a `$` (`1,000.00`, `455 .00`, `$250.00`). Take out all three, and every one but one casts.

## `federal_agencies`

One text per issue, the names parted by commas: `U.S. SENATE, U.S. HOUSE OF REPRESENTATIVES, Agriculture - Dept of (USDA)`.

- **Split at the comma:** the names on the list have none, and only a handful typed otherwise do (`Defense, Dept of (DOD)`). Collapse double spaces after: `Agriculture - Dept of  (USDA)` occurs beside the same with one, on 114,640 issues. A department is `Agriculture - Dept of (USDA)` here and `Agriculture, Dept of (USDA)` at LDA.gov.
- **278 different names** in all years, spaces aside, chosen from a list. The two houses of Congress lead by far: [the most named](codes.md#houses-and-agencies).
- **Blank on an issue with a code** means no contact was made on it: work in the background only.
- **It is per issue.** LDA.gov has agencies per filing only for what was posted before [2021-02-14](https://lda.gov/api/redoc/v1/); the House's files keep them per issue for all years: 56% of the reports of before then with several issues name different agencies on different issues.
- **In files of before 2008** three parts may stand in its place: `federal_agencies_house` and `federal_agencies_senate` (`Y`, `N`) and `federal_agencies_other`, names parted by commas or line breaks. 68 issues have them.

## Specific issues

`alis[].specific_issues` holds one text per issue area, more on 26,397 of them, of a median 102 characters and at most 24,998. Bills must be named where there are any, but as text: `H.R. 1`, `HR1`, `S. 1234, the ... Act`. A pattern for such numbers finds one in 29% of them.

- **Bill numbers start again with each Congress.** `H.R. 1` of a 2024 report is not that of 2025. Take the Congress from `report_year`; a report for early in an odd year can still name the old one.
- **One code, one page.** An issue code is seldom twice on a report; longer texts are run together.

## Covered positions

`covered_position` is asked for on a lobbyist's first listing for a client. Later reports may repeat it or say so.

- **A blank is no evidence** that there was no such post. The GAO estimates that 22% of reports leave one out ([law and forms](law_and_forms.md#checks-and-penalties)).
- **Noise:** `See prior filing` (18,264 rows), `N/A` (14,970), and present job titles in the firm (`Senior Associate`, `Partner`).
- **For the posts themselves** read rows with `lobbyist_new = 'Y'`: 48% of them give one. LD-1 rows have them too.
- **Free text,** several posts in one, with house abbreviations: `LD` legislative director, `LA` legislative assistant, `COS` chief of staff, `SD` staff director, `GC` general counsel (our reading).

## Names of people

- **Titles in the suffix.** `lobbyist_suffix` is mostly `Jr.` and `III`, and also `Mr.`, `Ms.`, `Esq.`
- **A person as registrant** has a blank `organization_name` and a name in `first_name` and `last_name`: 16,146 reports.
- **`printed_name`** is who signed, often a compliance officer or an outside agent and not a lobbyist.

## Who gave to whom

| Column | Is |
|---|---|
| `contributor_name` | `Self` for the filer (905,452 of 3,126,024), else a PAC the filer controls. On an organisation's report `Self` is the organisation |
| `payee_name` | Who got the money: a campaign committee, `ActBlue`, a foundation |
| `recipient_name` | The honouree: the official or candidate meant. `N/A`, `None`, the committee again, or a Member in many spellings |

## Indicators

| Column | Values |
|---|---|
| `no_lobbying` | blank 962,199, `Y` 158,240, `N` 10,434 |
| `client_govt_entity` | `N` 1,049,838, `Y` 80,998, null 36, blank 1 |
| `registrant_different_address` | `N` 1,022,243, `Y` 97,687, `off` 9,956, `No` 977, blank 9, `on` 1 |
| `imported` on `reports` | `Y` 890,442, `N` 240,395, null 36 |
| `no_contributions` | `true` 453,992, `false` 203,992, blank 6,670 |

**`imported` cannot be compared over the years.** On LD-2 it is `Y` on at most 4% of the reports for each year to 2014, on 84% for 2015 and on 91% to 95% for each since. On LD-1 it never passes 2%. The jump is in the year the downloaded form was withdrawn. What it means is unverified.

`no_contributions` is not reliable alone: 506 reports say `false` and list nothing, 6 say `true` and list some, and 6,670 leave it blank with contributions listed. Count the items of `contributions` that have a `type`.

## Convictions

Asked since 2019 of lobbyists convicted of bribery, extortion, embezzlement, an illegal kickback, tax evasion, fraud, a conflict of interest, a false statement, perjury or money laundering ([Public Law 115-418](https://www.govinfo.gov/content/pkg/PLAW-115publ418/html/PLAW-115publ418.htm)). `conviction_disclosure_indicator` is `Y` on 1,108 reports and 110 registrations, null where the file is of before the question, and blank on 86,223 reports of no activity, which need not answer. Take a rate from the `Y` and `N` alone. The same conviction stands on every report that lists the lobbyist, so rows are not people. The details are the filer's words, unchecked.

## Misnamed elements

`error_elements` lists items that the XML names `error`, or whose text stands outside its element. Raw has put them in their place, so nothing need be done; the column is there to trace them. 335 LD-2 reports and one LD-203 have some.

## Files that are not valid XML

20 files. 19 are LD-2 reports with a control character in a text, written as `&#x2;` or the like, which XML 1.0 forbids; without it they read as any other. The last, an LD-203 for the second half of 2014, is 1,018 zero bytes: its content is lost, here at least.

```sql
with archives as (
    from duckdata.raw.house.lobbying_disclosures.archives
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filename)
),
cleaned as (
    select
        filename,
        member_name,
        regexp_replace(decode(content), '&#x(0?[0-8BCEF]|1[0-9A-F])' || chr(59), '', 'gi') as xml
    from duckdata.raw.house.lobbying_disclosures.unreadable
    join archives using (filename, dd_sourced_at)
    where filename like 'LD/%'
)
select
    filename,
    regexp_extract(xml, '<organizationName>([^<]*)', 1) as organization_name,
    regexp_extract(xml, '<clientName>([^<]*)', 1) as client_name,
    regexp_extract(xml, '<reportType>([^<]*)', 1) as report_type,
    trim(regexp_extract(xml, '<income>([^<]*)', 1), chr(13) || chr(10) || ' ') as income
from cleaned
order by filename, member_name;
```
