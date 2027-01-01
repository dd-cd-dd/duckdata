# Rules and deadlines

What must be filed, by whom and when, what is filed elsewhere or nowhere, and how the rules changed. What the forms ask is in [what_a_filing_contains.md](what_a_filing_contains.md). `www.ethics.senate.gov` and `www.senate.gov` open from the United States only ([US proxy](../../../../infra/README.md)).

## Who files what

Senate Rule 35 bars gifts. [Paragraph 2](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf) makes an exception: a private source may pay a Senator, officer or employee "necessary transportation, lodging and related expenses" for a trip in connection with their duties. The payment then counts as made to the Senate, on conditions:

| Step | When | Who | To whom | Public |
|---|---|---|---|---|
| Certification by the sponsor, invitation, itinerary | 30 days before departure | Traveller, with the sponsor's papers | [Select Committee on Ethics](https://www.ethics.senate.gov/ethicsrules/travel/) | Only as part of the filing after the trip |
| Leave from the supervising Senator or officer (form RE-1) | The same | Employees only | The same | The same |
| Approval, a letter for each traveller | Before departure | Ethics Committee | Traveller | Not a document the filing must hold |
| **Disclosure** (form RE-2 for employees, RE-3 for Senators and officers) with copies of the papers above | **30 days after the last day of travel** | Traveller; the supervising Senator signs too | [Office of Public Records](https://www.senate.gov/legislative/opr.htm), under the Secretary of the Senate | **Yes: this dataset** |

- **Who:** Senators; officers, who are the President and President pro tempore of the Senate, the Secretary, the Sergeant at Arms, the Secretaries for the Majority and the Minority and the Chaplain; employees, interns, fellows and detailees included ([regulations, V](https://www.ethics.senate.gov/wp-content/uploads/2026/07/674e33d3-9372-4ee1-9f12-e6939d4e58b7-regulations-and-guidelines-for-privately-sponsored-travel-feb-2025-update.pdf)).
- **One filing per traveller.** The Committee "approves individual travelers, not trips", so a delegation of ten is ten filings. Nothing in the index ties them together.
- **A spouse or a child** may come at the sponsor's cost, one of them, and stands on the traveller's filing: "Expenses reimbursed for an accompanying spouse or dependent child must be included in the disclosure" ([the Senate's page](https://www.senate.gov/legislative/Public_Disclosure/gift-rule-travel.htm)). On the present forms [that is not shown apart](what_a_filing_contains.md#the-first-page).
- **What must be stated:** good faith estimates of transport, lodging, meals and other expenses, and a description of the meetings and events attended (Rule 35.2(c)).

## The deadline

- **30 days after the last day of travel.** A deadline on a weekend or a federal holiday moves to the end of the next business day ([regulations, II.B](https://www.ethics.senate.gov/wp-content/uploads/2026/07/674e33d3-9372-4ee1-9f12-e6939d4e58b7-regulations-and-guidelines-for-privately-sponsored-travel-feb-2025-update.pdf); [calculator](https://www.ethics.senate.gov/ethicsrules/travel/travel-calculators/)).
- **An extension of the trip does not move it.** It counts from the last day the sponsor paid for, while the dates in the index may include a private extension; which they do is unverified.
- **Not filing** can cost the traveller future approvals (regulations, IV); the regulations name no fine. After filing late, a traveller who files financial disclosures must report the trip there as well ([below](#what-is-filed-elsewhere)).
- **Counting late filings:** `date_received` past the deadline is not enough. Amendments are filings too, and most of the very late ones are amendments. See [late filings](coverage_and_quality.md#late-filings).

## Limits on a trip

| Sponsor | Longest trip, paid | Lobbyists on the trip |
|---|---|---|
| Employs or retains a lobbyist or foreign agent | One day of activities, one night, a second if the Committee agrees | None on any leg of the journey, except by coincidence (de minimis); may be at the event |
| Does not, or is a 501(c)(3) organisation | 3 days in the continental United States, 7 outside it | None at any point, except by coincidence ([de minimis](what_a_filing_contains.md#terms)) |
| 501(c)(3) private foundation | The same, but no trips outside the United States | The same |
| A lobbyist, a lobbying firm or a foreign agent | May not sponsor or pay at all | |

All from the [regulations, III.B and III.C](https://www.ethics.senate.gov/wp-content/uploads/2026/07/674e33d3-9372-4ee1-9f12-e6939d4e58b7-regulations-and-guidelines-for-privately-sponsored-travel-feb-2025-update.pdf). How to read them against the data:

- **A day is 24 hours from landing to take-off,** not a date, and the journey is on top. So a lawful three-day trip can span five dates, and a one-day event three. The length in dates in the index neither proves nor disproves a breach.
- **`continental United States`** leaves out Alaska and Hawaii: the limit there is seven days.
- **A mixed trip** may take seven days, of which 72 hours in the continental United States.
- **Six hours a day** of official activity is the least the Committee expects.
- **Not at home:** no trip within the traveller's duty station, which for Washington covers the District and named counties around it. For Senators there is a second one, 35 miles around their home.

What a sponsor may pay:

- **Transport** in coach or business class. First class and charters need special leave; private aircraft are barred.
- **Meals and lodging** within the federal per diem ([GSA](https://www.gsa.gov/travel/per-diem-rates) for the United States, the State Department abroad). Above it only for reasons given on the sponsor's form, chiefly events that would take place without anyone from Congress.
- **Other expenses** such as conference fees, visas and interpreters. No recreation, and no entertainment but what all who attend get.
- **There is no minimum:** a train ticket is disclosed like a flight to Asia. There is no maximum total either.
- **Money from others:** a sponsor may use a grant meant for the trip only from a government or from a 501(c)(3) "grantmaking organization", which signs a form of its own. The true payer may therefore stand on an attached form and not on the first page.

## What is filed elsewhere

A trip that is not in this database was not necessarily hidden. From the Committee's [travel chart](https://www.ethics.senate.gov/ethicsrules/travel/):

| Trip paid by | Committee approval | Reported |
|---|---|---|
| Private sponsor, official purpose | Yes | **Here** |
| Federal, state or local government | No | Nowhere under Rule 35; foreign travel on public funds is reported under the Mutual Security Act of 1954 |
| Foreign government, Foreign Gifts and Decorations Act | No | To the Ethics Committee within 30 days |
| Foreign government, exchange programme approved by the State Department (MECEA) | No | Part 6 of the traveller's financial disclosure, if they must file one |
| Outside job, job interview, personal friend | Friend: yes, above $250 | Part 6 of the financial disclosure |
| Campaign or political party | No | To the [Federal Election Commission](../../../sourcing/fec/FEC_campaign_finance.md) |

- **Financial disclosure and this database exclude each other.** A trip filed here in time is left out of Part 6. One filed late must be on both, if what the source paid in the year comes to more than $480 (2025) or $525 (2026); below that its absence there proves nothing ([instructions for 2025](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf), Part 6). Adding the two counts late trips twice; using Part 6 alone misses nearly all.
- **Part 6 does not give the cost:** it asks for the source, the itinerary, the dates and the kind of expense. Amounts "need not be specified" unless campaign funds paid.
- **Junior staff** file no financial disclosure, so their MECEA trips are published nowhere we know of.

## Publication and retention

- **In law:** [2 U.S.C. 4727](https://uscode.house.gov/us/usc/t2/s4727/) (section 546 of the [Honest Leadership and Open Government Act of 2007](https://www.govinfo.gov/content/pkg/PLAW-110publ81/pdf/PLAW-110publ81.pdf)) requires a free site with a search engine and the forms filed, for travel from 2008-01-01, sorted by Member and dates of travel.
- **At most four years:** the information is kept "for a period not longer than 4 years after receiving" it. The House keeps its own [six years](../../../sourcing/house/GTF_gift_travel_filings.md), as a least term.
- **Not before the trip is over:** Rule 35.2(g) makes filings public "as soon as possible after they are received, but in no event prior to the completion of the relevant travel".

## How the rules changed

| From | Change | Source |
|---|---|---|
| 1978 | The Office of Public Records takes in the filings of the Senate Code of Conduct | [OPR](https://www.senate.gov/legislative/opr.htm) |
| 1996-01-01 | Rule 35 rewritten (S. Res. 158, 104th Congress). Reports of reimbursed travel, confidential until then, become public | [OPR](https://www.senate.gov/legislative/opr.htm), [Code of Conduct, note 7](https://www.ethics.senate.gov/wp-content/uploads/2026/07/3507e6ae-2525-40ac-9ec8-7c6dbfe35933-2021-red-book-the-senate-code-of-official-conduct.pdf) |
| Until 2007 | One combined form, RE-1/2. Leave from the supervising Senator, none from the Committee. Organisations that employ lobbyists may sponsor like any other, and their lobbyists may send the invitations and attend | [Ethics Manual, 2003](https://www.ethics.senate.gov/wp-content/uploads/2026/07/f2eb14e3-1123-48eb-9334-8c4717102a6e-2003-senate-ethics-manual.pdf), pages 44 to 46 |
| 2007-09-14 | The 2007 Act: approval by the Committee, the sponsor's certification, limits on lobbyists, the description of events, the public database. The changes to travel took effect 60 days later or with the Committee's guidelines | [Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/pdf/PLAW-110publ81.pdf), sections 541 to 546 |
| 2023-01-31 | New regulations, forms and an online portal, for trips that begin on this day or later. They define a day and a lobbyist's incidental part and set rules for extensions; "do not change the prior guidance substantively" | [Letter of the Committee](https://www.ethics.senate.gov/wp-content/uploads/2026/07/e0e857f6-3308-4753-affe-fac7ec5077cd-dear-colleague-updated-travel-regulations.pdf) |
| 2025-01-01 | Regulations of February 2025, for trips from this day: a new definition of the duty station, else as before (compared word by word with those of [November 2023](https://www.ethics.senate.gov/wp-content/uploads/2026/07/674e33d3-9372-4ee1-9f12-e6939d4e58b7-regulations-and-guidelines-for-privately-sponsored-travel.pdf)) | [Regulations](https://www.ethics.senate.gov/wp-content/uploads/2026/07/674e33d3-9372-4ee1-9f12-e6939d4e58b7-regulations-and-guidelines-for-privately-sponsored-travel-feb-2025-update.pdf) |

Paragraph 2 of the rule reads the same in the [Code of Conduct of 2021](https://www.ethics.senate.gov/wp-content/uploads/2026/07/3507e6ae-2525-40ac-9ec8-7c6dbfe35933-2021-red-book-the-senate-code-of-official-conduct.pdf) and in the [Standing Rules printed in December 2022](https://www.rules.senate.gov/imo/media/doc/cdoc-117sdoc9.pdf), the edition the Rules Committee linked on 2026-12-31, and dates every change of its text to the Act of 2007.

## Against the House

| | Senate | [House](../../../sourcing/house/GTF_gift_travel_filings.md) |
|---|---|---|
| Filed after the trip within | 30 days | 15 days |
| Longest trip in the continental United States | 3 days of 24 hours, without the journey | 4 days, 96 hours with the journey |
| Kept online | At most 4 years | 6 years |
| Index names the sponsor and the destination | No | Yes |
| Index marks amendments | No | Yes |
| Office of a staff member | The Senator who signs | The Member who signs |

The clean tables `duckdata.data.senate.gift_travel.filings` and `duckdata.data.house.gift_travel.filings` have the same name for what is the same:

| Column | Both |
|---|---|
| `filer_name` | The traveller, first name first |
| `filer_role` | `member` or `employee` |
| `member_name`, `member_last_name`, `member_first_name`, `member_bioguide_id` | The Member or Senator the traveller works for, or is. The House has the seat beside it |
| `trip_filing_no`, `trip_filing_count` | The place of a filing among those of one trip, and how many there are |
| `pdf_url`, `pdf_held`, `in_index` | The PDF, and whether the filing is still listed |

What is not the same has another name:

| Senate | House | Difference |
|---|---|---|
| `begin_travel_date`, `end_travel_date` | `departure_date`, `return_date` | First and last day of the trip; first and last day that the sponsor paid, which leaves out days at one's own expense |
| `opens_with_amendment_cover` | `is_amendment` | Seen on the PDF, so amendments without a cover sheet are missed; stated by the Clerk |
| `trip_id` | None | The House's filings of a trip have the same filer and dates, the Senate's only overlap |
| `date_received`, `transaction_date` | None | The House does not say when it received a filing |
| `filer_last_name`, `filer_first_name` | None | The House has the traveller's name in one |
| None | `sponsor`, `destinations` | In the Senate only on scans |

Trips of both chambers by month. A trip begins on the day itself in the one, and on the first day paid for in the other:

```sql
select date_trunc('month', day) as month, chamber, count(*) as trips, count(distinct member_bioguide_id) as offices
from (
    select 'house' as chamber, departure_date as day, member_bioguide_id
    from duckdata.data.house.gift_travel.filings
    where trip_filing_no = 1
    union all
    select 'senate', begin_travel_date, member_bioguide_id
    from duckdata.data.senate.gift_travel.filings
    where trip_filing_no = 1
)
where day between '2023-01-01' and '2026-12-31'
group by all
order by month, chamber;
```
