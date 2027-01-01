# House gift travel: names and identifiers

What each name and number stands for, how far it can be trusted, and how filings join to other datasets. Counts are of `search_results` and of `yearly_index` from the 2020 file on, landed 2026-12-31.

The only identifier is the filing's. Travellers, Members, sponsors and places are text that people typed.

## `DocID`

Nine digits, `doc_id` in the lists and `document_id` in `documents`. It is unique, and an amendment has its own.

- **It rises with the filing year,** without exception among the 10,004 listed filings: 2020 is `500022692` to `500023066`, 2026 `500033353` to `600010195`.
- **It jumps.** In July 2026 it went from `500034363` to `600008986`, and twice in 2025 by about 1,000. So a number skipped is not a filing missing: 2,874 are, without the jump of July 2026.
- **Lower numbers than the year's first** are only on [withdrawn filings](coverage_and_comparability.md#withdrawn-filings).
- **It is the Clerk's number for this dataset.** Whether another Clerk dataset has the same number for something else is unverified, so never join them by it.

## The folders `ST` and `MT`

`pdf_path` has `ST` for staff and `MT` for Members. The Clerk does not explain the letters; the meaning is read from the filings.

| Folder | Filings | Distinct filers | Exceptions |
|---|---:|---:|---|
| `MT` | 1,841 | 584 | In 35 the filer's name lacks the Member's surname. About 25 are staff, such as `500022809` and `500026708`; the rest are spellings |
| `ST` | 8,163 | 3,752 | In 40 the filer has the Member's surname. Most are Members' own trips, such as `600010110`; some are namesakes, such as William Johnson of Mike Johnson's staff (`500031836`) |

For "the Member travelled" compare the surnames and read the exceptions.

## `filer_name`

- **First name first,** as on the form: `Ami Bera`, where `member_name` is `Bera, Ami`. The two can differ in the first name (`Jimmy Panetta`, `Panetta, James`).
- **Spaces:** 121 have a double one, 6 one at the end.
- **Accents are dropped or break the name:** `Nanette Barragn` (`500024971`).
- **No job title and no office.** The title is in the PDF, question 8 of the Traveler Form.
- **Two people can share a name,** and one person can work for several Members over the years: Jesse Von Stein is listed under three. The name with the Member is safer than the name alone.

## `member_name`

For staff it is the "supervising Member" who signed, and the [regulations](https://ethics.house.gov/wp-content/uploads/2023/12/TRAVEL-REGULATIONS-eff-4-1-21_0.pdf) (402) say who signs:

| Traveller works for | Signs |
|---|---|
| A Member's own office | The Member |
| A committee's majority | The chair of the full committee |
| A committee's minority | The chair or the ranking member |
| A joint committee | Its highest-ranking House Member |
| Another office of the House | The officer in charge, or the most senior employee |

- **Leaders and chairs therefore lead any count by Member:** Scalise 152, Mike Johnson 141, Emmer 102, Stefanik 89, McCarthy 88, Jordan 87. It is a count of staff, not of the Member's own travel.
- **It can be no Member:** `600009238` has the director of the Congressional Budget Office, without a state.
- **Rows blank in `filer_name`** still have it.
- **Capitals vary** from the Member list's: `Delauro, Rosa`. Compare without regard to case.
- **It is today's form of the name.** The Clerk [rewrites old rows](coverage_and_comparability.md#the-index-is-rewritten).

## State and district

Only `yearly_index` has them.

- **The district is the Member's latest.** No Member has two in the files of 2020 to 2026, though most states drew new lines for 2023. Ami Bera's filings of 2021 say `06`; he [then sat for the 7th](https://www.govinfo.gov/content/pkg/CDIR-2022-10-26/html/CDIR-2022-10-26-CA-H-7.htm). Do not map a filing of before 2023 by this district.
- **`00`** is at large, a Delegate or the Resident Commissioner: 165 filings.
- **`AQ` is American Samoa,** whose postal code is `AS`. The Clerk's [Member list](https://clerk.house.gov/xml/lists/MemberData.xml) writes `AQ00` too.
- **Blank** on 57 rows, 52 of them in the 2020 file. These are mostly former Members; the 2019 file has the seat of ten of them.

## Sponsors

`sponsor` and `travel_sponsor` are one cell of free text, the same in both lists. 959 different texts, 737 if case and punctuation are ignored.

- **Several sponsors share the cell,** parted by a comma, `and`, `&`, `;` or a line feed. Names also contain commas and `and`, and a line feed can break one long name in two (`500026708`). So it cannot be split reliably.
- **Search by pattern.** `%aspen institute%` finds 363 filings under 64 texts; the Ripon Society has 10, Global Women's Innovation Network 10.
- **The primary sponsor is not marked.** Who gave what is in the PDF, as is whether a sponsor [employs a lobbyist](what_a_filing_contains.md#what-each-form-asks).
- **No identifier:** no tax number, address or kind of body. Match names to other registers by hand.

The most frequent, as typed:

| Sponsor | Filings |
|---|---:|
| Congressional Institute | 2,000 |
| Center Forward | 623 |
| American Israel Education Foundation | 354 |
| Conservative Partnership Institute, Inc. (and 127 without "Inc.") | 317 |
| Consumer Technology Association | 223 |
| Stanford University | 215 |
| Republican Main Street Partnership | 164 |
| Global Women's Innovation Network (GlobalWIN) (and 99 without "(GlobalWIN)") | 161 |
| Conservative Climate Foundation | 144 |
| Ripon Society and the Franklin Center for Global Policy Exchange | 139 |

## Destinations

562 different texts on 11,274 places; 970 filings name more than one, at most four.

- **At home** mostly `City, ST`: 8,015 places. Cambridge, MD 1,303; Williamsburg, VA 591; New York, Las Vegas, Virginia Beach.
- **Abroad** the country alone or city and country: `Israel` 569, `Tel Aviv, Israel` 79, `Jerusalem, Israel` 14. Search by country, and expect a city alone at times.
- **`Cambridge`** is three places: in Maryland, 115 times in Massachusetts, and once without a state.
- **Spelling:** `White Sulpher Springs, WV` 100 times, the right `White Sulphur Springs, WV` 11.
- **Errors:** a date (`500031308`), `AL` for Alaska (`500028710`), `n/a`, several places in one (`500033733`), an offshore platform described with commas (`500033613`).
- **Use the list of the search.** `yearly_index` joins places by the same commas that stand inside them, in alphabetical order.
- **The order says nothing** of the route.

## Joins

| To | By | How well |
|---|---|---|
| [Everybody who sat in Congress](../members/README.md) | `member_bioguide_id` of the clean `filings` to `persons`, `terms` | 10,008 of 10,038 filings. By the date of the trip, so former Members too |
| [Member list](https://clerk.house.gov/xml/lists/MemberData.xml), with Bioguide ID, party, committees | `state` and `district` to `statedistrict`, and the surname of `member_name` | Current Members only. 2,038 of 2,057 filings of 2026 match, 1,684 of 1,709 of 2025, 1,780 of 2,114 of 2024, 195 of 362 of 2020. The misses are mostly former Members |
| [congress-legislators](https://github.com/unitedstates/congress-legislators), past Members too | Surname, state and dates | Not by the district of that time: see [above](#state-and-district). Not tried |
| [Financial disclosure reports](../../../sourcing/house/FD_financial_disclosure_reports.md), Schedule H | Name, sponsor, dates | The [same trips](rules_and_deadlines.md#trips-that-are-filed-elsewhere) of Members and of the senior staff who file, without cost. Its `StateDst` is state and district. Staff reports are not online. Not tried |
| [Statement of Disbursements](../disbursements/README.md) | Name of the employee, office of the Member | Gives a traveller's job title and pay. Names only, no identifier, and an office code with state and district. Not tried |
| [Lobbying disclosures](../lobbying_disclosures/README.md) | Name of the sponsor to that of a registrant or client | Shows whether a sponsor lobbies, to check the sponsor's own statement in the PDF. Free text on both sides. Not tried |
| [Foreign Travel Reports](https://disclosures-clerk.house.gov/ForeignTravel) | Nothing: other trips | Delegations paid from public funds. Add the two for all foreign travel |
| [Senate travel](https://www.senate.gov/legislative/Public_Disclosure/gift-rule-travel.htm) | Sponsor and dates, in the PDFs | The Senate's index names no sponsor or destination. Due after 30 days, kept up to four years |

Members' seats with the Clerk's own key, ready to join on `statedistrict`:

```sql
select doc_id, member_name, split_part(member_name, ', ', 1) as surname, state || district as statedistrict
from duckdata.raw.house.gift_travel.yearly_index
where filename >= '2020Travel.zip' and state <> ''
qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
order by doc_id desc
limit 10;
```
