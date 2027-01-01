# Names and offices

The Senate's reports identify nobody: a name in three parts and an office. Measured 2027-01-01 on the 4,283 distinct separations unless said otherwise.

## Names

- **Three fields,** `first`, `middle`, `last`. `middle` is mostly an initial, a null on 575 of the 5,072 rows and a blank on 102. Null and blank mean the same: the blanks are all in the archives of 2008 to 2013, which have 8 nulls, and no later report has one.
- **A suffix is in `last`:** `Holstein Jr.`, `MYERS III`, the only two.
- **Capitals changed in 2013.** All names are in capitals in the archives of 2008 to 2012 and most in that of 2013, and in mixed case after. Compare without case.
- **Outer spaces** occur. `trim` before comparing.

## Offices

`office_name` has 480 spellings, 444 once outer spaces and double spaces are gone: 396 rows end in a space. None is longer than 30 characters.

| Kind | Separations | Looks like |
|---|---:|---|
| A Senator's office | 2,278, under 279 names | `SENATOR COLLINS` |
| Committees, leadership, others | 1,979 | `JUDICIARY`, `MAJORITY LEADER (R)` |
| The Vice President's Senate office | 26 | `VICE PRESIDENT`; `VICE PRESIDENT BIDEN` and `VICE PRESIDENT PENCE` are themselves |

Largest: Appropriations 147, `DISPLACED COMMITTEE` [109](reports_and_coverage.md#displaced-staff), Joint Economic Committee 67.

### Parentheses

| After | Means | Examples |
|---|---|---|
| A Senator | State, two letters | `SENATOR NELSON (FL)`, `SENATOR NELSON(NE)` |
| A Senator | First initial, one letter | `SENATOR JONES (D)` Doug, `SENATOR SMITH (T)` Tina, `SENATOR WARNER (M)` Mark, `SENATOR UDALL (M)` and `(T)`, `SENATOR KENNEDY (J)`, `SENATOR MURKOWSKI (L)` |
| A committee or a leadership office | Party, `D` or `R` | `FOREIGN RELATIONS (D)` |
| A committee | `N`: staff of neither side (unverified) | `SELECT COMM ON INTELLIGENCE(N)`, `ENVIRONMENT & PUBLIC WORKS (N)` |

- **Never read a Senator's letter as the party.** Doug Jones was a Democrat by chance; Mark Warner is not an `M`.
- **One Senator has several spellings.** Senators' own rows often have the state where their staff's do not: `SENATOR REID (NV)` and `SENATOR REID`. Cut at the parenthesis, 279 names are 214. Then the state or initial is what parts two Nelsons, Udalls, Browns, Johnsons, Kennedys, Smiths or Scotts.
- **`SENATOR GRAHAM (D)`,** first on 2026-11-03, is not Lindsey Graham, `SENATOR GRAHAM (SC)`, who died in July 2026, but his appointed successor Darline Graham Nordone (press reports; not checked at a first-party source).

### Committees: two eras

The last old name is of 2019-04-27 and the first new one of 2019-05-02. In between nearly every committee was renamed.

| | Until April 2019 | From May 2019 |
|---|---|---|
| Form | Short, seldom with a side | Longer, with `(D)`, `(R)` or `(N)` |
| Foreign Relations | `FOREIGN RELATIONS` | `FOREIGN RELATIONS (D)`, `(R)` |
| Banking | `BANKING,HOUSING&URB AFFS`, `BANKING,HOUSING&URBAFFS` | `BANKING, HOUSING & URB AFF (D)`, `(R)`, `(N)` |
| Commerce | `COMMERCE,SCIENCE&TRAN`, `COMMERCE,SCIENCE&TRANS` | `COMMERCE, SCIENCE & TRANS (D)`, `(R)`, `(N)` |
| Health, Education, Labor and Pensions | `HEALTH,EDUCATN,LBR&PEN`, with ` D` or ` R` from 2009, `HELP - ...` for subcommittees | `HEALTH, EDUC, LABOR & PENS (D)`, `(R)` |
| Homeland Security | `HS & GA`, `HS & GA GEN INV` | `HSGA - GENERAL INVEST (D)`, `(R)`, `HSGA - PERMANENT INVEST (D)`, `(R)` |
| Intelligence | `SEL COMM ON INTELL` | `SELECT COMM ON INTELLIGENCE(N)` |
| Judiciary | `JUDIC`, `JUDICIARY` | `COMMITTEE ON THE JUDICIARY (D)`, `(R)`, `(N)`, subcommittees as `JUD SUB-...`, members' funds as `JUDICIARY-MEMBER FUNDS-LEAHY`, `JUDDURBIN` |
| Unchanged | `COMMITTEE ON APPROPRIATIONS`, `JOINT ECONOMIC COMMITTEE`, `SELECT COMMITTEE ON ETHICS` | The same |

- **Party by committee is a fact from 2019 on,** not before, but for Health, Small Business, Aging, Indian Affairs and Veterans' Affairs, which had it from 2009 to 2015 on.
- **`D` and `R` are the side that employed the person,** not the majority: that changes with the Congress.
- **`81B`, `81D` and `050,14C`** in old names look like account codes (unverified).
- **The clean table** gives committee code, name and party for each: [clean_tables.md](clean_tables.md).

### Leadership and support

- **Leaders are roles:** `MAJORITY LEADER (R)`, `MINORITY WHIP (D)`, `CONFERENCE OF THE MAJORITY`, `PRESIDENT PRO TEMPORE`. The date says whose. `... CONSULTANTS(D)` are people a leader hires as consultants (by the name).
- **Support offices** are nearly absent: `EXECUTIVE OFFICE`, `OPERATIONS ADMINISTRATION`, `OPSAC ADMINISTRATION`, `CAPITOL OPERATIONS OFC OF DIR`, `APPOINTMENTS DESK`, 10 separations, 8 of them in June and July 2021.
- **`PRIOR FED AGENCY`,** two separations, is unexplained.

## Joining the House list

The [House list](../../house/post_employment/README.md) has names as `LAST,FIRST, M`. Last name, first name and middle initial give 268 pairs of rows and 241 people who are in both, in either order. They are candidates: two people can share all three. This finds them by last and first name alone, and so finds more:

```sql
with senate as (
    select distinct lower(trim(first)) as first, lower(trim(last)) as last, office_name, begin_date
    from duckdata.raw.senate.post_employment.separations
    qualify dd_sourced_at = max(dd_sourced_at) over (partition by filename)
),
house as (
    select
        lower(trim(split_part(employee_name, ',', 1))) as last,
        lower(split_part(replace(trim(split_part(employee_name, ',', 2)), 'The Honorable ', ''), ' ', 1)) as first,
        office_name, termination_date
    from duckdata.raw.house.post_employment.notifications_txt
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.post_employment.notifications_txt)
)
select last, first, house.office_name as house_office, termination_date, senate.office_name as senate_office, begin_date
from house
join senate using (last, first)
order by last, first, strptime(termination_date, '%m/%d/%Y');
```

## Joining other datasets

By name and office only. None but the House's list was tried.

| Dataset | Joins on | What it adds |
|---|---|---|
| `senate.members` | A Senator's name, from two-year rows; the Senator of an office by last name and date | Bioguide id, state, party |
| `senate.disbursements` | Name and office in the last half-years before leaving | Title and pay: whether the threshold was passed |
| `senate.financial_disclosures` | Name | Termination reports of Senators and senior staff |
| [`senate.lobbying_disclosures`](../../../sourcing/senate/LDA_lobbying_disclosure.md) | Lobbyist's name, and the office in the text of the covered position | Who went on to lobby, for whom and when. Registrations name covered posts of the [last 20 years](https://www.govinfo.gov/content/pkg/USCODE-2023-title2/html/USCODE-2023-title2-chap26-sec1603.htm) |

A registration during the period is no violation in itself: a former Senate employee may lobby the House or the executive branch meanwhile.
