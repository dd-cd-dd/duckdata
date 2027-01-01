# House gift travel: rules and deadlines

What the law and the House's rules require, which explains what a filing can and cannot say. "Regulations" are the [Travel Regulations in force since April 2021](https://ethics.house.gov/wp-content/uploads/2023/12/TRAVEL-REGULATIONS-eff-4-1-21_0.pdf), "the rule" is [House Rule XXV, clause 5](https://www.govinfo.gov/content/pkg/HMAN-119/html/HMAN-119-pg1011.htm).

## The logic

The rule bans gifts to Members, officers and employees, with exceptions. Travel for official work is one: a private source's payment counts as a payment to the House, not a gift, if the trip was authorised beforehand and disclosed to the Clerk within 15 days of its end (clause 5(b)(1)). So each filing is the condition on which a trip was lawful, and there is no minimum value below which none is due.

Three bodies have a part:

| Body | Part |
|---|---|
| The sponsor | States who pays, why and for what before the trip, and the actual cost after it |
| The Committee on Ethics | Approves or refuses each traveller's request, writes the regulations, and alone interprets the rule (clause 5(h)). It also reviews the filings and [asks for amendments](https://ethics.house.gov/wp-content/uploads/2026/12/Summary-of-Activities-119th-Congress.pdf) |
| The Clerk | Receives the filings and posts them. [2 U.S.C. 4712](https://uscode.house.gov/us/usc/t2/s4712/) asks that they can be searched, sorted and downloaded, as far as practicable |

## Who travels

Members, Delegates, the Resident Commissioner, officers and employees. Employees include detailees whose pay the House reimburses, and interns and fellows whom it pays; unpaid interns are left out (regulations, 104(n)).

One relative may come at the sponsor's expense: a spouse, parent, child, grandchild, sibling or parent-in-law, at least 18 years old, but not a fiancé (regulations, 104(z), 403). The index never says that one did.

## Who may pay

| Sponsor | May it? | Regulations |
|---|---|---|
| US university or college | Yes, without the limits for lobbyists | 201.1(a) |
| Body or person that employs no federal lobbyist or foreign agent | Yes | 201.1(b) |
| Body that employs one | For a one-day event only, and the lobbyist's part in planning must be negligible | 201.1(c), 204.1 |
| Registered lobbyist, foreign agent, lobbying firm | Never | 201.2 |
| Private foundation | In the US yes. Abroad only as an additional sponsor | 203.1 |
| Foreign government | Not under these regulations: see [below](#trips-that-are-filed-elsewhere) | 103(b) |

A non-profit has no privilege: it meets the same conditions as a company (203). Since 2021 whoever gives money, services or goods for the trip knowing that House people may take part is an "additional sponsor" and files a form (104(a), 104(h)).

No lobbyist or foreign agent may come along on any part of a trip, whoever pays, but for a university's (204.2, 204.3).

A sponsor's statements are its own, and false ones to the Committee are [a crime](https://uscode.house.gov/us/usc/t18/s1001/) (206). What the Committee found about trips it had approved:

| Trips | Finding |
|---|---|
| Carib News conferences in the Caribbean, [2007 and 2008](https://ethics.house.gov/committee-reports/matter-investigation-officially-connected-travel-house-members-attend-carib-news/) | Many sponsors were not named, and people tied to the sponsor made false statements, for which one was convicted. The travellers had to refund the trips ([summary, page 5](https://www.govinfo.gov/content/pkg/CRPT-113hrpt176/pdf/CRPT-113hrpt176.pdf)) |
| Turkey, [August 2008](https://www.govinfo.gov/content/pkg/CRPT-113hrpt176/pdf/CRPT-113hrpt176.pdf) | One of two sponsors, the Turkish Coalition of America, retained a lobbyist, so the trip was too long for it. The one form filed, by the other sponsor, did not show it. The Committee found no false statement by the Coalition, and took no further action |
| Azerbaijan, [2013](https://www.govinfo.gov/content/pkg/CRPT-114hrpt239/pdf/CRPT-114hrpt239.pdf) | The sponsors made false statements about the source of the money, the travellers did not know. Who paid in the end was not established |

## How long a trip may be

| Sponsor | Where | Limit (regulations, 303) |
|---|---|---|
| No lobbyist employed, or a university | Continental US | 4 calendar days or 96 hours, travel included |
| The same | Elsewhere, Alaska, Hawaii and the territories included | 7 calendar days, not counting days partly spent travelling there or back |
| Employs a lobbyist or foreign agent | Anywhere | Activity on one calendar day, and one night's lodging; a second night if the Committee agrees |

- **A one-day event can span three dates,** with two nights. It is then `return_date` minus `departure_date` = 2, the most frequent length: 4,355 of 10,007 dated filings in the index.
- **A lawful trip abroad can span nine dates or more,** as travel days do not count.
- **The traveller may stay on at his own expense,** up to as many days as the sponsor's programme and at most 7 abroad or 96 hours at home (312(a), (d)). Whoever pays for half of the transport may stay longer (312(f)). Those days are on the forms, not in the index: departure and return are [the sponsor's days](#what-the-dates-and-places-mean).

## What the sponsor may pay for

Transport in coach or business class; first class or a charter only with a stated reason, such as a journey of over 14 hours (305). Lodging and meals, at cost and never as a daily allowance. Other expenses that the trip needs, such as visas, interpreters, security and insurance, but no entertainment (310).

What the sponsor does not cover, a Member may pay from personal or principal campaign funds, for staff too; staff may not pay it themselves, and House funds may not be used (314). A trip can also have a second purpose that somebody else pays for (313.2). So the sponsor's costs are not always the whole cost of a trip.

## What the dates and places mean

- **Departure** is "the day the Trip Sponsor begins paying", **return** the day it "stops paying" (104(e), (f)).
- **Destination** is where official activity takes place, as city and state, or city and country. A stopover is not one (104(i)). It must be over 35 miles from the Capitol, and as a rule 35 miles or more from the nearest district office if it is in the Member's own district (302). In practice many filings name the country alone.

## Deadlines

| When | What | Regulations |
|---|---|---|
| 30 days before departure | The traveller's request reaches the Committee. Later ones only for media appearances or exceptional circumstances, and the approval letter notes it | 501 |
| 15 and 7 days before | The sponsor's list of House guests; answers to the Committee's questions | table of dates |
| 10 days after return | The sponsor gives each traveller a form with the actual costs | 603.1 |
| **15 days after return** | **The traveller files with the Clerk** | 601 |
| The next business day | If the 15th day is a weekend or a federal holiday | 601.1 |
| As soon as practicable | An amendment, where the first filing gave estimates | 603(b) |

[Day 1 is the day after the return](https://ethics.house.gov/travel-calculator/). `dd_effective_date` is the 15th day, without the move for weekends and holidays. So a filing one to four days after it is not proof of lateness. When it was filed is not in the lists; [some PDFs show it](coverage_and_comparability.md#how-late-filings-are).

Who travels without approval must repay the sponsor, and the Committee gives none afterwards but in exceptional circumstances (505). It may refuse further trips of a sponsor after a breach, such as a post-travel disclosure not filed (506), and a traveller's false statements are a crime as a sponsor's are (404.1).

## How long they stay public

- **Posting:** the law gives the Clerk [periods of 45 days](https://uscode.house.gov/us/usc/t2/s4712/), the rule says "as soon as possible". Today's filings appear sooner: the index is remade every night (inferred from its dates).
- **Six years** from receipt, then the Clerk may take them down, and does.
- **May be left out of the public copy:** home address and telephone, Social Security number, bank account numbers, names of children. The [first page of the Traveler Form](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Traveler-Form-2023-new-logo_2.pdf), with office contacts, should not be filed at all.
- **The traveller keeps copies** for three further Congresses (404(d)).

## Trips that are filed elsewhere

| Paid for by | Where it is disclosed |
|---|---|
| Foreign government, under the exchange act (MECEA) | No approval and no filing here. The traveller's [annual financial disclosure](https://ethics.house.gov/faqs-about-travel/), if he files one |
| Foreign government, under the Foreign Gifts and Decorations Act | A report to the [Committee within 30 days](https://ethics.house.gov/manual/travel-paid-for-by-a-foreign-government/), and the Federal Register |
| The House or another public body | Official travel: the [Statement of Disbursements](../../../sourcing/house/SOD_statement_of_disbursements.md), and [Foreign Travel Reports](https://disclosures-clerk.house.gov/ForeignTravel) for delegations abroad |
| Political organisation, for a campaign event | Its reports to the Federal Election Commission |
| Charity, for its own fundraiser; personal friend; spouse's employer; prospective employer | Not here (regulations, 103). Some go on the annual financial disclosure |
| Senators and their staff | The [Senate's own database](https://www.senate.gov/legislative/Public_Disclosure/gift-rule-travel.htm) |

The same trip can be in two places. Members and the staff who file annual financial disclosures list it there too, on Schedule H, if one source's travel came to more than a threshold in the year: [$480 for 2025](https://ethics.house.gov/wp-content/uploads/2026/07/7-8-2026-2025-Published-Instruction-Guide.pdf). That schedule states no amount, and "the vast majority of House employees" [do not file one](https://ethics.house.gov/press-releases/statement-chairman-and-ranking-member-committee-ethics-regarding-disclosure-privately/).

The Clerk's page says that its filings also cover payments to charity in place of an honorarium. None was found in the lists, which have no field for one.

## How the rules changed

| From | Change | Source |
|---|---|---|
| 1995, 16 November | The House adopts the gift rule. Trips are disclosed to the Clerk within 30 days | [Rule history](https://www.govinfo.gov/content/pkg/HMAN-119/html/HMAN-119-pg1011.htm) |
| 2005, 4 January | A relative may come, no longer only a spouse or child | The same |
| 2006 | The Committee offers voluntary certification of trips in advance | [Notice](https://ethics.house.gov/press-releases/temporary-deadline-for-submitting-requests-for-voluntary-travel-certification/) |
| 2007, 1 March | Approval before the trip becomes compulsory, limits for sponsors with lobbyists begin, and the deadline falls to 15 days | [Rule history](https://www.govinfo.gov/content/pkg/HMAN-119/html/HMAN-119-pg1011.htm), [first guidelines](https://ethics.house.gov/wp-content/uploads/2024/12/02.20.07.pdf) |
| 2007, 14 September | Filings received from now on must be online, the first by 1 August 2008 | [2 U.S.C. 4712](https://uscode.house.gov/us/usc/t2/s4712/) |
| 2013, 1 April | New regulations: requests 30 days ahead, before 14. Sponsors are "grantmaking" or not. The sponsor's form of costs becomes part of each filing | [Regulations of 2012](https://ethics.house.gov/wp-content/uploads/2012/12/travel-regs_0.pdf), [forms notice](https://ethics.house.gov/wp-content/uploads/2013/03/New-Travel-Forms-Pink-Sheet.pdf) |
| 2014 | The Committee stops, then restores, the listing of these trips in annual financial disclosures | [Statement](https://ethics.house.gov/press-releases/statement-chairman-and-ranking-member-committee-ethics-regarding-disclosure-privately/) |
| 2021, 4 January | Electronic signatures are allowed | [Rule history](https://www.govinfo.gov/content/pkg/HMAN-119/html/HMAN-119-pg1011.htm) |
| 2021, 1 April | The regulations in force: one kind of additional sponsor, 96 hours, rules on staying longer | [Regulations of 2021](https://ethics.house.gov/wp-content/uploads/2023/12/TRAVEL-REGULATIONS-eff-4-1-21_0.pdf) |
| 2023, July | The forms in use | [Forms](https://ethics.house.gov/travel-forms/) |

Within the lake's window only the change of April 2021 matters, and it touched what the forms ask more than what the lists hold.
