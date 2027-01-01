# Congresses, terms and contested seats

How a Congress is numbered and dated, when a Member's term begins, and how a seat can be lost other than by an election. Counts are of 2027-01-01.

## Number and days

A Congress lasts two years, from one election of the House to the next, and is numbered from 1789.

| Congresses | Began | Why |
|---|---|---|
| 1st to 73rd | 4 March of an odd year | The day the government under the Constitution began, 1789-03-04 |
| 74th on | 3 January of an odd year, the first in 1935 | The [Twentieth Amendment](https://www.govinfo.gov/app/details/GPO-CONAN-2022), ratified in 1933 |

- **The number of a day:** `(year - 1787) // 2`, less one if the day is in an odd year before the 4 March or 3 January that opened a Congress. The 73rd was the short one, from 1933-03-04 to 1935-01-03.
- **Before 1935 lists print 3 March as the last day,** though the next Congress began on the 4th; since then 3 January is both. The tables that hold a source keep what it prints; `terms` ends every full term on the day the next Congress began.
- **A Congress begins before it meets.** Until 1933 the first session mostly opened in December, 13 months after the election. A Member-elect could die or resign in between and is counted here if a source gives days of service.
- **A session is a year's sitting.** `session` in the tables of GPO and the Clerk is 1 or 2; some early Congresses had three.
- `congress_start_date` and `congress_end_date` in [`terms`](clean_tables.md#terms) have these days.

## Terms

| | House | Senate |
|---|---|---|
| Length | Two years, [2 U.S.C. 7](https://www.govinfo.gov/link/uscode/2/7) | Six years, a third of the seats every two, [2 U.S.C. 1](https://www.govinfo.gov/link/uscode/2/1) |
| Resident Commissioner | Four years, [48 U.S.C. 891](https://www.govinfo.gov/link/uscode/48/891) | |
| A vacancy is filled | By election only, [2 U.S.C. 8](https://www.govinfo.gov/link/uscode/2/8) | By election, or until then [by appointment](../../senate/members/classes_terms_and_seats.md#vacancies-and-appointments) |
| A new State | At large or by district from the day of admission | Two Senators, drawn by lot into classes |

- **Service in a seat won at a special election counts from the election,** not the oath, in the Clerk's terms of service and the Biographical Directory alike. Adelita Grijalva was elected on 2025-09-23 and sworn on 2025-11-12, the longest wait of this Congress. `current_members` has both days. Nobody votes before the oath.
- **Service can end early:** by death, resignation, expulsion, a contest lost, or a move to the other chamber. Somebody can be in both `house` and `senate` for one Congress; where the two sources' days overlap it is by weeks.

## Contested, excluded, expelled

Each chamber is the judge of the elections and qualifications of its own Members, and may expel one by two thirds ([Constitution](https://www.govinfo.gov/app/details/GPO-CONAN-2022), Article I, section 5).

- **Contested.** The loser of an election can claim the seat; the House decides under [2 U.S.C. 381 to 396](https://www.govinfo.gov/link/uscode/2/381). Two people can then have sat in turn for one district in one Congress, each with days of their own. 130 biographies tell of a contest.
- **Excluded.** Elected but never seated: William Vare, whom the Senate refused in 1929 after his election of 1926. The chronological list of Senators has him, the page of his State does not.
- **Expelled.** Eight Senators while serving, by the pages of the States: William Blount in 1797, the others in 1861 and 1862 for siding with the Confederacy. Six more withdrew in 1861, and the Biographical Directory has some expelled after they had left. Of the House it names five to 2004: John Clark, John Reid and Henry Burnett in 1861, Michael Myers in 1980, James Traficant in 2002.

Who was expelled from the Senate or withdrew:

```sql
select state, senator_name, bioguide_id, party, end_date, comments
from duckdata.data.senate.members.state_senators
where comments ilike '%expelled%' or comments ilike '%withdrew%'
order by end_date;
```

Contests, expulsions and censures in the words of the Biographical Directory:

```sql
select name_as_printed, states, regexp_extract(biography, '[^;]*(contested the election|expelled|censured)[^;]*') as told
from duckdata.data.house.members.biographies
where regexp_matches(biography, 'contested the election|expelled|censured')
order by biography_no;
```
