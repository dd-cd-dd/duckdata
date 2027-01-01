# The law and the three forms

Who has to file, what each form asks on which line, and in which raw column the answer is. The law is the [Lobbying Disclosure Act of 1995](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm) (LDA) as amended, [2 USC chapter 26](https://uscode.house.gov/us/usc/t2/s1602/). The Clerk of the House and the Secretary of the Senate explain it together in one [guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), last revised 2025-02-28, cited below as "guidance" with its section. The guidance has no force of law (section 1).

Table and column names are those of `duckdata.raw.house.lobbying_disclosures`; every column is in the [raw dictionary](lobbying_disclosures_data_dictionary.md).

## Who files what

| Form | Table | Filed by | When |
|---|---|---|---|
| LD-1, registration | `registrations` | A lobbying firm, once per client. An organisation with its own lobbyists, once for itself | Within 45 days of the first lobbying contact, or of being hired to make one ([2 USC 1603](https://uscode.house.gov/us/usc/t2/s1603/)) |
| LD-2, activity report | `reports` | The same registrant, per client and quarter, until it terminates | 20 days after the quarter ([2 USC 1604(a)](https://uscode.house.gov/us/usc/t2/s1604/)) |
| LD-203, contribution report | `contribution_reports` | Every active registrant and, on their own, every active lobbyist | 30 days after the half-year ([2 USC 1604(d)](https://uscode.house.gov/us/usc/t2/s1604/)) |

A deadline on a weekend or holiday moves to the next business day. No extension can be granted (guidance, section 6).

One submission goes to both chambers: since HLOGA the Clerk and the Secretary must use [the same software](https://uscode.house.gov/us/usc/t2/s1604/) (2 USC 1604(e)). So these filings are the same filings as the Senate's: [how to match them](identifiers_and_matching.md#matching-the-senates-copy).

### Who counts

- **A lobbyist** is paid by a client, makes more than one lobbying contact, and spends at least 20% of the time worked for that client on lobbying, over any three months ([2 USC 1602(10)](https://uscode.house.gov/us/usc/t2/s1602/)). Advisers below 20% are nowhere in this data.
- **A lobbying contact** is a communication to a covered official about federal legislation, rules, programmes, contracts or nominations. Nineteen kinds are exempt: testimony, answers to a request, comments in a public docket, contacts by public officials, churches and others ([2 USC 1602(8)](https://uscode.house.gov/us/usc/t2/s1602/)).
- **Lobbying activities** are wider: contacts and the preparation for them. Income and expenses count activities, not only contacts.
- **Covered officials** are, in the executive branch, the President, the Vice President, the Executive Office, Executive Schedule levels I to V, officers of grade O-7 and above, and Schedule C staff; in Congress, Members, elected officers and nearly all staff ([2 USC 1602(3) and (4)](https://uscode.house.gov/us/usc/t2/s1602/)). Career senior executives are not covered (guidance, section 3).
- **The client** is who pays. A coalition is the client, not its members. An organisation that lobbies for itself is its own client, and `self_select` is `Y`.
- **Governments and foreign powers.** A public body need not register for its own staff, but a firm it hires must. Agents of a foreign government or party register under [FARA](../../../sourcing/doj/FARA_foreign_agents_registration.md) with the Justice Department instead; those of a foreign company may use the LDA (guidance, section 9).

### From what amount

A registrant below the threshold for a quarter need not register. The amounts are reset every fourth year by the consumer price index ([2 USC 1603(a)(3)](https://uscode.house.gov/us/usc/t2/s1603/)). Once registered, it must report every quarter, however little it earned or spent.

| From | Firm: income from the client | Organisation: total expenses | Period | Source |
|---|---:|---:|---|---|
| 1996 | $5,000 | $20,000 | Half-year | [Public Law 104-65](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm), section 4 |
| 2008 | $2,500 | $10,000 | Quarter | [Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm), section 201 |
| 2009 | $3,000 | $11,500 | Quarter | [CRS RL34377](https://www.everycrsreport.com/files/2021-11-29_RL34377_4dbf02d95d7468071a6d76b7fb49660f888cda57.html), table 1 |
| 2013 | $3,000 | $12,500 | Quarter | GAO's audits [for 2013](https://www.gao.gov/assets/gao-14-485.pdf) and [for 2016](https://www.gao.gov/assets/gao-17-385.pdf). The [Clerk's notice](https://lobbyingdisclosure.house.gov/) of February 2013 says $13,000 |
| 2017 | $3,000 | $13,000 | Quarter | [GAO's audit for 2017](https://www.gao.gov/assets/gao-18-388.pdf) |
| 2021 | $3,000 | $14,000 | Quarter | [Clerk's notice](https://lobbyingdisclosure.house.gov/), March 2021 |
| 2025 | $3,500 | $16,000 | Quarter | [Clerk's notice](https://lobbyingdisclosure.house.gov/), April 2025; next change 2029-01-01 |

The amounts of 1997, 2001 and 2005 were not looked up: the filings here hardly reach back that far ([coverage](coverage_and_comparability.md)).

## LD-1: registration

Line numbers are those of the printed form ([an example on LDA.gov](https://lda.gov/filings/public/filing/a934e791-d564-4fd3-8b78-041f8cfcf115/print/)).

| Line | Asks | Columns of `registrations` |
|---|---|---|
| Head | New registrant, new client of a registrant, or amendment | `reg_type`, `report_type` |
| 1 | Effective date: when the duty to register arose, up to 45 days before filing | `effective_date` |
| 2 | House and Senate identification | `house_id`, `senate_id` |
| 3 | Registrant: an organisation, or a self-employed person | `organization_name`, or `prefix`, `first_name`, `last_name`; `address1` to `country` |
| 4 | Its principal place of business, if elsewhere | `principal_city` to `principal_country` |
| 5 | Contact | `contact_name`, `contact_phone` and so on. Nearly always absent: [withheld](reading_the_fields.md#contact-details-are-withheld) |
| 6 | The registrant's business | `registrant_general_description` |
| 7 | Client; or "Self" | `client_name`, `client_address` to `client_country`; `self_select` |
| 8 | The client's principal place of business, if elsewhere | `prin_client_city` to `prin_client_country` |
| 9 | The client's business | `client_general_description` |
| 10 | Each lobbyist, and any covered position held in the 20 years before first lobbying for this client | `lobbyists` |
| 11 | Issue areas expected | `alis` ([codes](codes.md#issue-areas)) |
| 12 | Specific issues, present and expected | `specific_issues` |
| 13 | Affiliated organisations; or the web page that lists them | `affiliated_orgs`, `affiliated_url` |
| 14 | Foreign entities | `foreign_entities` |
| 15 | Convictions of a listed lobbyist, since 2019 | `conviction_disclosure_indicator`, `convictions` |
| Foot | Who signed, when | `printed_name`, `signed_date` |

- **Affiliated organisation:** gives more than $5,000 in a quarter towards the lobbying **and** takes an active part in planning or controlling it. A member that only pays dues is not one. If the client's own site lists its members, the address of that page is enough ([2 USC 1603(b)](https://uscode.house.gov/us/usc/t2/s1603/)). So an empty `affiliated_orgs` beside a filled `affiliated_url` is a pointer, not a no.
- **Foreign entity:** owns at least 20% of the client or an affiliate; or controls, directs or finances its activities in large part; or is an affiliate with a direct interest in the outcome ([2 USC 1603(b)(4)](https://uscode.house.gov/us/usc/t2/s1603/)). It is a corporate parent far more often than a government.
- **A subcontract** names the firm that pays: "F on behalf of P" is the client, and P an affiliated organisation (guidance, section 5).

## LD-2: activity report

Lines after the [printed form](https://lda.gov/filings/public/filing/1ac8f302-e755-4467-9ad0-fd29ceaf564d/print/).

| Line | Asks | Columns of `reports` |
|---|---|---|
| 1 | Registrant | `organization_name`, or `prefix`, `first_name`, `last_name` |
| 2 | Address; ticked if different from before | `address1` to `country`, `registrant_different_address` |
| 3 | Principal place of business, if elsewhere | `principal_city` to `principal_country` |
| 4 | Contact | `contact_*`: [withheld](reading_the_fields.md#contact-details-are-withheld) |
| 5, 6 | Senate and House ID | `senate_id`, `house_id` |
| 7 | Client; "Self"; state or local government | `client_name`, `self_select`, `client_govt_entity` |
| 8 | Year and quarter | `report_year`, `report_type` |
| 9, 10 | Amendment; termination and its date | `report_type`, `termination_date` |
| 11 | No lobbying issue activity | `no_lobbying` |
| 12 | A firm's income from the client | `income` |
| 13, 14 | An organisation's expenses, and the method | `expenses`, `expenses_method` |
| 15 | Issue area, a page for each | `alis[].issue_area_code` |
| 16 | Specific issues, with bill numbers | `alis[].specific_issues` |
| 17 | Houses of Congress and agencies contacted | `alis[].federal_agencies` |
| 18 | Lobbyists active on this issue, covered position, whether new | `alis[].lobbyists` |
| 19 | Interest of a foreign entity in the issues | `alis[].foreign_entity_issues` |
| 20 to 22 | The client's new address, place of business, description | `updates_client_*`, `updates_prin_client_*`, `updates_general_description` |
| 23 | Lobbyists who no longer lobby for this client | `updates_inactive_lobbyists` |
| 24 | Issue areas that no longer apply | `updates_inactive_alis` |
| 25, 26 | Affiliated organisations added, and removed | `updates_affiliated_orgs`, `updates_affiliated_url`, `updates_inactive_orgs` |
| 27, 28 | Foreign entities added, and removed | `updates_foreign_entities`, `updates_inactive_foreign_entities` |
| 29 | Convictions, since 2019 | `conviction_disclosure_indicator`, `convictions` |

- **Lines 20 to 28 change the registration.** They are the only record of a lobbyist's removal: leaving a name off a report, or amending it away, does not end the duty to file (guidance, section 8). Who is active for a client is therefore line 10 of the LD-1, plus the lobbyists marked new on line 18 since, less those on line 23.
- **Bill numbers must be given where there are any,** and a bare number is not enough (guidance, section 6). There is no field for them: they are in the text.
- **Outside firms do not appear on an organisation's report.** Their fees are in its expenses, their lobbyists on their own reports: [double counting](amounts.md#what-must-not-be-added).
- **Income and expenses** are good-faith estimates, rounded: [amounts](amounts.md).

## LD-203: contribution report

After the [printed form](https://lda.gov/filings/public/contribution/0034880d-5ef5-4e0a-b71c-4ecd8d31c8e6/print/), which has no line numbers.

| Asks | Columns of `contribution_reports` |
|---|---|
| Organisation or lobbyist | `filer_type` (`O`, `L`) |
| Name; for a lobbyist also the employer | `lobbyist_*`, `organization_name` |
| House and Senate registrant ID | `house_reg_id`, `senate_reg_id` |
| Year, half, amendment | `report_year`, `report_type`, `amendment` |
| Political committees the filer established or controls | `pacs` |
| No contributions | `no_contributions` |
| Each contribution: type, contributor, payee, honouree, amount, date | `contributions` ([types](codes.md#contribution-types)) |
| Comments | `comments` |
| That the filer knows the gift and travel rules of both chambers and has broken neither | `certifiedcontent` |

What must be listed ([2 USC 1604(d)](https://uscode.house.gov/us/usc/t2/s1604/); guidance, section 7):

- **Federal campaign contributions** to a candidate, officeholder, leadership PAC or party committee, from $200 to that recipient in the half-year. State and local ones are not listed.
- **Events, gifts in honour, and payments to entities** tied to a covered official, whatever the amount, unless someone else must report them to the FEC.
- **Presidential libraries and inaugural committees,** from $200. Gifts to a transition organisation are not.
- **What a PAC the filer controls gave.** Two board members of one PAC each list its contributions, and so may the organisation: [the same gift, several times](amounts.md#contributions-repeat).

What that makes of the rows ([guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), section 7, with its examples):

- **A separate segregated fund,** the PAC of a company, union or association, is the exception: a lobbyist on its board may say so in `comments` and leave its gifts out, if the organisation's report has them (example 10). Of 56,152 reports with a comment, 9,929 mention a board, an SSF or a segregated fund. A lobbyist without gifts can thus control a PAC that gives.
- **Who pays reports.** What a registrant reimburses is on the registrant's report, not the lobbyist's.
- **An event is its whole cost,** hotel, food and flowers but not staff, even where one of 50 people honoured is an official (examples 5 and 11). So an amount for `Honorary Expenses` is not what an official received.
- **`payee_name` can be `various vendors`,** which the guidance allows for an event: 2,252 items have a payee with `various`. `recipient_name` can name several officials at one cost.
- **Not listed:** a ticket or a table bought at someone else's event (example 9), an event where an official only speaks (example 6), and, as the [Clerk's notice of November 2026](https://lobbyingdisclosure.house.gov/) stresses, a gift to a charity that an official merely said they support.

A report is due even if there is nothing to list, because of the certification. A self-employed lobbyist files two, one as the registrant and one as the lobbyist (guidance, section 7).

## Amendments, terminations, corrections

- **An amendment is a whole new filing.** It stands beside the one it replaces and does not name it. [Choosing the last word](amounts.md#amendments-replace).
- **A termination** is an activity report with the box ticked and a date. Termination amendments have codes of their own ([report types](codes.md#report-types)).
- **An amended LD-1 or LD-2 does not undo a listing** for the LD-203: whoever was listed must file ([notice of 2009-06-09](https://lobbyingdisclosure.house.gov/0609_Notice_Lobbyist_Terminations_Final.pdf)).
- **Late filings** keep coming for years: [when filings arrive](coverage_and_comparability.md#when-filings-arrive).

## Checks and penalties

The Clerk and the Secretary review filings and write to those that seem not to comply. Whoever does not answer in 60 days is referred to the US Attorney for the District of Columbia ([2 USC 1605](https://uscode.house.gov/us/usc/t2/s1605/)). A knowing failure can cost up to $200,000, a corrupt one up to five years in prison ([2 USC 1606](https://uscode.house.gov/us/usc/t2/s1606/)). The Clerk's site gives 7,476 referrals ([read 2026-12-31](https://lobbyingdisclosure.house.gov/), undated there).

The Government Accountability Office audits a random sample each year ([2 USC 1614](https://uscode.house.gov/us/usc/t2/s1614/)). Its latest, [GAO-26-108486](https://www.gao.gov/products/gao-26-108486), covers the third quarter of 2024 to the second of 2025: 94% of lobbyists could document income or expenses, 93% of LD-203 reports held every reportable contribution, and 22% of LD-2 reports named someone whose past government post was not fully disclosed.

## Retention

Registrations must be kept for six years after termination and reports for six years after filing; both must be free to search and download online ([2 USC 1605](https://uscode.house.gov/us/usc/t2/s1605/)). The Clerk still offers older files, but is not bound to.

## How the rules and forms changed

| When | Change | In the data |
|---|---|---|
| 1996-01-01 | [LDA](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm) in force: half-yearly reports, amounts rounded to $20,000 above $10,000 | Nothing this old |
| 1998-04-06 | [Technical amendments](https://www.govinfo.gov/content/pkg/PLAW-105publ166/html/PLAW-105publ166.htm): tax-law methods B and C clarified | |
| 2007-12-10 | The House takes the [Senate's password](https://lobbyingdisclosure.house.gov/contact.html) instead of a digital signature | |
| 2008-01-01 | [HLOGA](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm): quarterly LD-2, rounding to $10,000 above $5,000, past posts of 20 years instead of 2, government clients marked, electronic filing | `report_type` turns from halves to quarters |
| 2008-01-25 | Guidance on [past posts of lobbyists](https://lobbyingdisclosure.house.gov/) under HLOGA | `covered_position` |
| 2008-03-15 | Half-yearly reports, still due late or amended, go to [both chambers at once](https://lobbyingdisclosure.house.gov/) on a new form. Until then they could be filed with each on its own | Reports of before may be at one chamber only (inference) |
| 2008-06-30 | [LD-203 system](https://lobbyingdisclosure.house.gov/) opens; first reports due 2008-07-30 | `contribution_reports` starts with the first half of 2008 |
| 2009-06 | [Lobbyists leave through line 23 only](https://lobbyingdisclosure.house.gov/0609_Notice_Lobbyist_Terminations_Final.pdf) | `updates_inactive_lobbyists` |
| 2009-06-16 | [Clarified](https://lobbyingdisclosure.house.gov/0615_Notice_Lobbyist_Clarification.pdf), in place of the notice's answer 4: a lobbyist may be taken off who is under 20% this quarter and expects to be in the next, or expects no further contacts | `updates_inactive_lobbyists` |
| 2009-09-22 | Issue code [`TAR`](https://lobbyingdisclosure.house.gov/092209_TARIssueCode.pdf) for tariff bills | Before, they are under `TRD` |
| 2009-12-23 | Guidance adds [in-kind contributions and foreign affiliates](https://www.everycrsreport.com/files/2021-11-29_RL34377_4dbf02d95d7468071a6d76b7fb49660f888cda57.html) | |
| 2010-06-10 | Guidance: a post counts if held [within 20 years of first lobbying for each client](https://www.everycrsreport.com/files/2021-11-29_RL34377_4dbf02d95d7468071a6d76b7fb49660f888cda57.html), and a report is due for each half-year of activity | `covered_position`: the same person may list a post for one client and not another |
| 2011 | Online forms appear beside the downloaded "IBM form" (the Clerk said in July 2014: ["for over three years now"](https://lobbyingdisclosure.house.gov/)) | |
| 2011-12-15 | Guidance: how to [name a client when working for a third party](https://www.everycrsreport.com/files/2021-11-29_RL34377_4dbf02d95d7468071a6d76b7fb49660f888cda57.html), and when a client is a state or local government | `client_name` ("on behalf of"), `client_govt_entity` |
| 2015-01-20 | [Last day of the IBM form](https://lobbyingdisclosure.house.gov/); all LD-1 and LD-2 online since | |
| 2019-01-03 | [JACK Act](https://www.govinfo.gov/content/pkg/PLAW-115publ418/html/PLAW-115publ418.htm): convictions. The [forms followed by 2019-03-29](https://lobbyingdisclosure.house.gov/Notice_re_JACK_Act.pdf) | `conviction_disclosure_indicator`, `convictions` |
| 2026-07-31 | The Clerk's search site closes but for the ZIPs and points to [LDA.gov](https://lda.gov/api/) | This source |
