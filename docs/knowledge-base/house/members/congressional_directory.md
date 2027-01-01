# The Congressional Directory

The official directory of Congress, prepared by the Joint Committee on Printing: early in a Congress's first session, with a supplement or new edition in the second ([44 U.S.C. 721](https://www.govinfo.gov/link/uscode/44/721)). GPO has the editions [from the 41st Congress on](https://www.govinfo.gov/help/cdir). 239 are here, from 1869 to 2026, at least one for every Congress from the 41st to the 119th.

| Editions | Number | In the tables | In `documents` |
|---|---:|---|---|
| 1869 to 1995 | 215 | One row in `directory_editions` | GPO's text of the scan |
| 1997 to 2022 | 22 | Also sections (`directory_granules`) and Members (`directory_members`) | PDF |
| 2024 and 2026 | 2 | One row, as for the scans | Text |

Editions by decade: 1 from the 1860s, 10, 15, 29, 28, 29, 25, 22, 18, 10, 11, 9, 5 and 5 to the 1990s, 13 from the 2000s, 5 and 4. Some Congresses had eight (the 53rd).

## The 22 editions with Members

| `package_id` | Congress | House entries | Senate entries | Text closed |
|---|---:|---:|---:|---|
| `CDIR-1997-06-04` | 105 | 427 | 98 | 1997-06-04 |
| `CDIR-1999-06-15` | 106 | 395 | 96 | 1999-06-15 |
| `CDIR-2000-02-01`, interim | 106 | 395 | 96 | 1999-06-15 |
| `CDIR-2000-10-01`, interim | 106 | 396 | 96 | 1999-06-15 |
| `CDIR-2001-12-07` | 107 | 432 | 100 | 2001-12-07 |
| `CDIR-2002-10-01`, interim | 107 | 433 | 100 | 2001-12-07 |
| `CDIR-2003-07-11` | 108 | 436 | 100 | 2003-07-11 |
| `CDIR-2003-11-01`, interim | 108 | 436 | 100 | 2003-07-11 |
| `CDIR-2004-01-01`, interim | 108 | 436 | 100 | 2003-07-11 |
| `CDIR-2004-08-01`, interim | 108 | 436 | 100 | 2003-07-11 |
| `CDIR-2005-07-11` | 109 | 433 | 100 | 2005-07-11 |
| `CDIR-2006-09-01`, interim | 109 | 433 | 100 | 2005-07-11 |
| `CDIR-2007-08-09` | 110 | 438 | 100 | 2007-08-09 |
| `CDIR-2008-08-01`, interim | 110 | 438 | 100 | 2007-08-09 |
| `CDIR-2009-12-01` | 111 | 439 | 100 | 2009-10-02 |
| `CDIR-2011-12-01` | 112 | 441 | 100 | 2011-09-15 |
| `CDIR-2014-02-18` | 113 | 437 | 100 | 2014-02-18 |
| `CDIR-2016-02-12` | 114 | 438 | 100 | 2016-02-12 |
| `CDIR-2018-07-27` | 115 | 435 | 100 | 2018-07-27 |
| `CDIR-2018-10-01`, interim | 115 | 436 | 100 | 2018-07-27 |
| `CDIR-2020-07-22` | 116 | 437 | 100 | 2020-07-22 |
| `CDIR-2022-10-26` | 117 | 435 | 98 | 2022-10-26 |

11,646 entries for 1,428 people: 9,344 of Representatives, 2,184 of Senators (244 people), 96 of Delegates (9) and 22 of Resident Commissioners (5). 55 people appear in both chambers. Entries include vacant seats, so they are not Members seated.

## Two dates

`date_issued` is the date of the edition, `close_date` the day its text was closed ([govinfo](https://www.govinfo.gov/help/cdir)). An interim edition (`is_interim` `true`, nine of the 22) was updated later but keeps the closing date of the edition it updates. The members it adds or drops are of the later date; its biographies may be of the earlier. `CDIR-2018-10-01` was issued on 2018-10-29, and its sections have that date in their IDs.

## Gaps

Four editions leave Members out: that of 1997 and the three of the 106th Congress. Their printed volumes have them. In the later ones too a seat may be missing or vacant, so absence is weak evidence. Check a [roll call](roll_call_rosters.md) or the Record of the time.

A Member who came and went between two editions is in none. Since 2009 editions are 21 to 29 months apart, and after 2022-10 none has Members.

## Party

| `party` | Entries | Is |
|---|---:|---|
| `R` | 5,916 | Republican |
| `D` | 5,670 | Democrat |
| `I` | 54 | Independent: Sanders, King, Jeffords, Goode, Mitchell; **or an entry that GPO did not match** (14) |
| `ID` | 4 | Joseph Lieberman, Independent Democrat |
| `L` | 1 | Justin Amash, Libertarian, 2020 |
| null | 1 | Donald M. Payne, 2011, not matched |

Filter on `bioguide_id is not null` before counting parties. The 15 entries without an ID are:

- six vacant seats, named `VACANT` and counties (Ohio 2nd twice, Oregon 1st, New Jersey 1st, Oklahoma 1st twice);
- six headings of a state's first Senator with no name (Colorado 1997, 2016 and 2018, Tennessee 1999 and twice in 2000): the section holds only the state's name;
- three Members GPO did not match: Cathy McMorris of Washington's 5th in 2005 and 2006, and Donald M. Payne of New Jersey's 10th in 2011.

`party` is GPO's, and can be ahead of the text. Interim editions of 2000 and 2004 give Matthew Martinez as `R` beside a biography that says Democrat, and Ralph Hall as `D` beside one that says Republican.

## Biographies

`biography` is the Directory's text, on 11,640 entries. It is free prose in a set order: name, party and home; born; education; career; family; committees; election. 11,433 have "born" and 8,006 "committees:". Members' offices write and revise it, so it holds what the Member wants said, and line breaks as printed.

What can be read from it with care: date and place of birth, schools, military service, family, committees, date of first election. Dates of birth are omitted by some.

```sql
with edition as (
    select package_id, max(dd_sourced_at) as dd_sourced_at
    from duckdata.raw.house.members.directory_editions
    where package_id = 'CDIR-2022-10-26'
    group by package_id
)
select
    m.bioguide_id,
    m.name_first_last,
    m.state,
    regexp_extract(
        regexp_replace(m.biography, '\s+', ' ', 'g'), 'born[^;]*?([A-Z][a-z]+ \d{1,2}, \d{4})', 1
    ) as born
from duckdata.raw.house.members.directory_members as m
join edition using (package_id, dd_sourced_at)
where m.chamber = 'S'
order by m.state, m.name_last_first;
```

An empty `born` means that the pattern found none.

## Districts and population

- `district` is a number without a leading zero. `0` is at large. It is null for Senators, Delegates and the Resident Commissioner. `CDIR-2020-07-22` gives Gregory Murphy of North Carolina `-1`; he sat for the 3rd.
- `zipcodes` are the ZIP codes of the district, five digits apart by spaces.
- `constituents` is the district's population and `constituents_year` the year it is of: 1990 (2,327 entries), 2000 (4,292), 2010 (2,242), a few other years, null on 2,453. It is the figure the volume prints, mostly a census, so 2022 still has 2010.

## Sections

`granule_class` tells what a section of the volume is:

| `granule_class` | Sections | Holds |
|---|---:|---|
| `CONGRESSMEMBERSTATE` | 12,887 | A Member, or a state's delegation |
| `STATEMAP` | 818 | Maps of districts |
| `DEPARTMENTS`, `INDEPENDENTAGENCIES`, `DIPLOMATICOFFICES`, `INTERNATIONALORGANIZATIONS`, `BOARDSANDCOMMISSIONS` | 489 | Officials of the executive and others |
| `STATISTICALINFORMATION` | 154 | Sessions, votes, leaders of past Congresses |
| `PRESSGALLERIES` | 127 | Accredited press |
| `STATEDELEGATIONS`, `TERMSOFSERVICE` | 126 | Members by state; by number of terms |
| `HOUSECOMMITTEES`, `SENATECOMMITTEES`, `COMMITTEEASSIGNMENTS` | 201 | Committees with staff; each Member's committees |
| `JUDICIARY`, `CAPITOL`, `DISTRICTOFCOLUMBIA` | 126 | Courts, buildings and officers, the city |
| `FRONTMATTER`, `INDEX` | 96 | Foreword, contents, names |

Only titles and links are landed of each; the text is in the volume. `html_url` has one section as text.

## The volumes

Every edition is in `documents`, as `directory/<package_id>.txt` or `.pdf`. The text of editions to 1995 is read from scans, with errors in names and figures ([govinfo says so](https://www.govinfo.gov/help/cdir)). Older volumes print in two columns, so a line can mix two entries.

An old Directory answers what the tables do not: who sat on a committee in 1925, where a Member lodged, who was a clerk to what.

```sql
with edition as (
    select document_id, max(dd_sourced_at) as dd_sourced_at
    from duckdata.raw.house.members.documents
    where document_id = 'directory/CDIR-1893-08-07.txt'
    group by document_id
)
select d.document_id, d.parts, octet_length(d.content) as bytes, d.url
from duckdata.raw.house.members.documents as d
join edition using (document_id, dd_sourced_at)
order by d.part_no;
```
