# The law and the three forms

Who has to file, and in which raw column each line of a form ends up. The law is the [Lobbying Disclosure Act of 1995](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm) (LDA) as amended, [2 USC chapter 26](https://uscode.house.gov/us/usc/t2/s1602/); the Senate keeps it [section by section](https://www.senate.gov/legislative/Lobbying/Lobby_Disclosure_Act/TOC.htm), current to April 2019. The Secretary of the Senate and the Clerk of the House explain it in one [guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), last revised 2025-02-28 and cited below as "guidance" with its section. It has no force of law (section 1).

One submission goes to both chambers, so the rules are those of the [House's copy](../../house/lobbying_disclosures/law_and_forms.md). Columns here are of `duckdata.raw.senate.lobbying_disclosures`.

## Who files what

| Form | Where | Filed by | When |
|---|---|---|---|
| LD-1, registration | `filings`, type `RR`, amended `RA` | A firm, once per client; an organisation with its own lobbyists, once for itself | Within 45 days of the first lobbying contact, or of being hired to make one ([2 USC 1603](https://uscode.house.gov/us/usc/t2/s1603/)) |
| LD-2, activity report | `filings`, all other types | The same registrant, per client and quarter, until it terminates, also with nothing to report | 20 days after the quarter ([2 USC 1604(a)](https://uscode.house.gov/us/usc/t2/s1604/)) |
| LD-203, contribution report | `contributions` | Every active registrant and, each on their own, every active lobbyist | 30 days after the half-year ([2 USC 1604(d)](https://uscode.house.gov/us/usc/t2/s1604/)) |

A deadline on a weekend or holiday moves to the [next business day](https://www.senate.gov/legislative/Public_Disclosure/filing_deadlines.htm): the contribution reports for the second half of 2026 are due on 1 February 2027. There are no extensions (guidance, section 6). Before 2008 the activity report was half-yearly and [due after 45 days](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm): mid-August and mid-February.

### Who counts

- **A lobbyist** is paid by a client, makes more than one lobbying contact, and spends at least 20% of the time worked for that client on lobbying, over any three months ([2 USC 1602(10)](https://uscode.house.gov/us/usc/t2/s1602/)). Until 2008 it was [over six months](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm).
- **A lobbying contact** is a communication to a covered official about federal law, rules, programmes, contracts or nominations, with [nineteen exceptions](https://uscode.house.gov/us/usc/t2/s1602/), such as testimony and public comments.
- **Lobbying activities** are contacts and the work that prepares them. Income and expenses are of activities.
- **Covered officials** are the President, the Vice President, the Executive Office, Executive Schedule levels I to V, officers from grade O-7 and Schedule C staff; in Congress, Members, elected officers and nearly all staff ([2 USC 1602(3) and (4)](https://uscode.house.gov/us/usc/t2/s1602/)).
- **The client** is who pays. A coalition is the client, not its members. An organisation that lobbies for itself is its own client.
- **Public bodies** need not register for their own staff; a firm they hire must. Agents of a foreign government or party register under [FARA](../../../sourcing/doj/FARA_foreign_agents_registration.md); those of a foreign company may use the LDA (guidance, section 9).

### From what amount

Below the threshold nobody need register. It is reset every fourth year by the consumer price index, to the nearest $500 ([2 USC 1603(a)(3)](https://uscode.house.gov/us/usc/t2/s1603/)). Once registered, a registrant reports however little it earned.

| From | Firm: income from the client | Organisation: total expenses | Period | Source |
|---|---:|---:|---|---|
| 1996 | $5,000 | $20,000 | Half-year | [Public Law 104-65](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm), section 4 |
| 1997, 2001 | not found | not found | Half-year | Unverified |
| 2005 | $6,000 | $24,500 | Half-year | [Senate notice](https://www.senate.gov/pagelayout/legislative/one_item_and_teasers/Registration_thresholds_page.htm) |
| 2008 | $2,500 | $10,000 | Quarter | [Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm), section 201 |
| 2009 | $3,000 | $11,500 | Quarter | [CRS RL34377](https://www.everycrsreport.com/files/2021-11-29_RL34377_4dbf02d95d7468071a6d76b7fb49660f888cda57.html), table 1 |
| 2013 | $3,000 | $12,500 | Quarter | GAO's audits [for 2013](https://www.gao.gov/assets/gao-14-485.pdf) and [for 2016](https://www.gao.gov/assets/gao-17-385.pdf). A [Clerk's notice](https://lobbyingdisclosure.house.gov/) of February 2013 says $13,000 |
| 2017 | $3,000 | $13,000 | Quarter | [GAO's audit for 2017](https://www.gao.gov/assets/gao-18-388.pdf) |
| 2021 | $3,000 | $14,000 | Quarter | [Clerk's notice](https://lobbyingdisclosure.house.gov/), March 2021 |
| 2025 | $3,500 | $16,000 | Quarter | [Senate](https://www.senate.gov/legislative/Public_Disclosure/new_thresholds.htm); next change 2029-01-01 |

## LD-1: registration

Lines of the [printed form](https://lda.gov/filings/public/filing/a934e791-d564-4fd3-8b78-041f8cfcf115/print/). "Today's" marks what the API gives [as it stands now](identifiers_and_matching.md#the-registrant-and-client-are-todays), not as filed.

| Line | Asks | Columns of `filings` |
|---|---|---|
| Head | New registrant, new client, or amendment | `filing_type` (`RR`, `RA`). Whether the registrant is new is not told |
| 1 | Effective date: when the duty to register arose | `client.effective_date`, today's |
| 2 | House and Senate identification | `registrant.id`, `client.client_id`, `registrant.house_registrant_id` |
| 3 | Registrant and its address | `registrant.name`, today's; `registrant_address_1` to `registrant_zip`, as filed |
| 4 | Principal place of business, if elsewhere | `registrant_ppb_country`: the country alone |
| 5 | Contact | `registrant.contact_name`, `contact_telephone`, today's. E-mail left out |
| 6 | The registrant's business | `registrant.description`, today's |
| 7 | Client; or "Self" | `client.name`, `state`, `country`, `client_self_select`, today's. Street and city left out |
| 8 | The client's principal place of business | `client.ppb_state`, `client.ppb_country`, today's |
| 9 | The client's business | `client.general_description`, today's |
| 10 | Each lobbyist, and covered positions of the last 20 years | `lobbying_activities[].lobbyists[]`, the same list on every issue |
| 11 | Issue areas expected | `lobbying_activities[].general_issue_code` |
| 12 | Specific issues | `lobbying_activities[].description`, the same text on every issue |
| 13 | Affiliated organisations, or the web page that lists them | `affiliated_organizations`, with a `url` on each |
| 14 | Foreign entities | `foreign_entities` |
| 15 | Convictions of a listed lobbyist, since 2019 | `conviction_disclosures` |
| Foot | Who signed, when | `posted_by_name`, `dt_posted` |

- **Affiliated organisation:** gives more than $5,000 in a quarter towards the lobbying **and** takes an active part in planning or controlling it ([2 USC 1603(b)](https://uscode.house.gov/us/usc/t2/s1603/)). Until 2008 it was [more than $10,000 in a half-year](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm) and planning or control "in whole or in major part".
- **Foreign entity:** owns at least 20% of the client or an affiliate, or controls or finances its activities in large part, or is an affiliate with a direct interest in the outcome ([2 USC 1603(b)(4)](https://uscode.house.gov/us/usc/t2/s1603/)). It is mostly a parent company, seldom a government.
- **A subcontract** names the firm that pays: "F on behalf of P", with P an affiliated organisation (guidance, section 5).

## LD-2: activity report

Lines of the [printed form](https://lda.gov/filings/public/filing/1ac8f302-e755-4467-9ad0-fd29ceaf564d/print/) since 2008.

| Line | Asks | Columns of `filings` |
|---|---|---|
| 1 | Registrant | `registrant.name`, today's |
| 2 | Address; ticked if different from before | `registrant_address_1` to `registrant_zip`, `registrant_different_address`, as filed |
| 3 | Principal place of business | `registrant_ppb_country` |
| 4 | Contact | `registrant.contact_name`, today's |
| 5, 6 | Senate and House ID | `registrant.id` with `client.client_id`; `registrant.house_registrant_id` |
| 7 | Client; "Self"; state or local government | `client.name`, `client_self_select`, `client_government_entity`, today's |
| 8 | Year and quarter | `filing_year`, `filing_period` |
| 9, 10 | Amendment; termination and its date | `filing_type`; `termination_date` |
| 11 | No lobbying issue activity | The `Y` that ends `filing_type` |
| 12 | A firm's income from the client | `income` |
| 13, 14 | An organisation's expenses, and the method | `expenses`, `expenses_method` |
| 15 | Issue area, a page for each | `lobbying_activities[].general_issue_code` |
| 16 | Specific issues, with bill numbers | `lobbying_activities[].description` |
| 17 | Houses of Congress and agencies contacted | `lobbying_activities[].government_entities`: [the same on every issue](reading_the_fields.md#agencies-are-of-the-filing) |
| 18 | Lobbyists on this issue, covered position, whether new | `lobbying_activities[].lobbyists[]` |
| 19 | Interest of a foreign entity in the issues | `lobbying_activities[].foreign_entity_issues` |
| 20 to 22 | The client's new address, place of business, description | Not as such: the client's entry changes |
| 23 | Lobbyists who no longer lobby for this client | **Left out** |
| 24 | Issue areas that no longer apply | **Left out** |
| 25, 26 | Affiliated organisations added, and removed | `affiliated_organizations`; removals **left out** |
| 27, 28 | Foreign entities added, and removed | `foreign_entities`; removals **left out** |
| 29 | Convictions, since 2019 | `conviction_disclosures` |

- **Income or expenses must be stated** [even when there was no activity](https://www.senate.gov/legislative/Public_Disclosure/FAQs.htm), by the Senate's FAQ. In the record they are [often null all the same](amounts.md#a-null-amount).
- **Bill numbers alone are not enough,** and repeating the issue area is not either (the same FAQ). The asked-for form is number, title and the sections of interest. It is text all the same: [bills](reading_the_fields.md#specific-issues).
- **Outside firms are not named** on an organisation's report, though their fees are in its expenses: [double counting](amounts.md#what-must-not-be-added).
- **A lobbyist is added** on line 18 of the next LD-2. That needs no amended registration.

### What the API leaves out

No key of a filing holds lines 23, 24, 26 and 28. So **the API does not say when a lobbyist stopped working for a client**, and the last report that names one is the best sign of it. It is a weak one, for two reasons:

- **A lobbyist who did nothing in a quarter is left off that report** without having left, if more work is expected ([guidance](https://lobbyingdisclosure.house.gov/ldaguidance.pdf), section 6). Look for the name in later quarters before taking it as gone.
- **Who leaves in a quarter is on its report all the same** if they lobbied in it: [listed and delisted at once](https://www.senate.gov/legislative/common/generic/deregistration.htm). A termination delists everybody.

The lines are in the filing's [document](../../../sourcing/senate/LDA_lobbying_disclosure.md#not-collected), and as columns in the House's copy, `updates_inactive_lobbyists` and its neighbours ([House dictionary](../../house/lobbying_disclosures/lobbying_disclosures_data_dictionary.md)).

## LD-203: contribution report

After the [printed form](https://lda.gov/filings/public/contribution/0034880d-5ef5-4e0a-b71c-4ecd8d31c8e6/print/), which has no line numbers.

| Asks | Columns of `contributions` |
|---|---|
| Organisation or lobbyist | `filer_type` |
| Lobbyist; registrant or employer | `lobbyist`; `registrant` |
| Address, contact | `address_1` to `country`; `contact_name`, of organisations only |
| Year, half, amendment | `filing_year`, `filing_period`, `filing_type` (`MM`, `YY`, `MA`, `YA`) |
| Political committees the filer established or controls | `pacs` |
| No contributions | `no_contributions` |
| Each contribution: type, contributor, payee, honouree, amount, date | `contribution_items` ([types](codes.md#contribution-types)) |
| Comments | `comments` |
| That the filer knows the gift and travel rules of both chambers and has broken neither | Not in the record |

What must be listed ([2 USC 1604(d)](https://uscode.house.gov/us/usc/t2/s1604/); guidance, section 7):

- **Federal campaign contributions** to a candidate, officeholder, leadership PAC or party committee, from $200 to that recipient in the half-year. State and local ones are not.
- **Events, gifts in honour, and payments to entities** tied to a covered official, whatever the amount, unless the FEC gets it from someone else. An event is its whole cost, so the amount is not what an official received.
- **Presidential libraries and inaugural committees,** from $200.
- **What a PAC the filer controls gave.** So one gift is on [several reports](amounts.md#contributions-repeat). A lobbyist on the board of a company's or association's PAC may point to its report in `comments` instead.

A report is due even with nothing to list, for the certification. A self-employed lobbyist files two, one as the registrant and one as the lobbyist (guidance, section 7). Filing takes an account that the [House reviews](https://www.senate.gov/legislative/Public_Disclosure/ObtainLobbyistID.htm), and the lobbyist must be on an LD-1 or LD-2 first. More on what goes in: [the House's page](../../house/lobbying_disclosures/law_and_forms.md#ld-203-contribution-report).

## Amendments and terminations

- **An amendment is a whole new filing** that stands beside the one it replaces and does not name it: [which to count](amounts.md#amendments-stand-beside).
- **A termination** is an activity report with the box ticked and a date.
- **Leaving a name off** a report, or amending it away, does not end a lobbyist's duty to file an LD-203: line 23 does ([notice of 2009-06-09](https://lobbyingdisclosure.house.gov/0609_Notice_Lobbyist_Terminations_Final.pdf)).
- **A changed name** of a firm or client is given on an LD-2 as ["ABC Lobbying Firm (Formerly XYZ Lobbying Firm)"](https://www.senate.gov/legislative/Public_Disclosure/FAQs.htm), which is why names look so.

## Checks, penalties, retention

- **Review.** The Secretary and the Clerk check filings and write to those who seem not to comply. Who does not answer in 60 days is referred to the US Attorney for the District of Columbia ([2 USC 1605](https://uscode.house.gov/us/usc/t2/s1605/)). The Secretary had referred [30,075 cases](https://www.senate.gov/legislative/Public_Disclosure/cumulative_total.htm) by 2027-01-01, the day we read it.
- **Penalties:** up to $200,000 for a knowing failure, up to five years in prison for a corrupt one ([2 USC 1606](https://uscode.house.gov/us/usc/t2/s1606/)). Until 2008 the fine was [up to $50,000](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm).
- **Neither office audits what filers state.** The law gives them [no general power to audit or investigate](https://uscode.house.gov/us/usc/t2/s1607/). The Government Accountability Office samples filings each year, from this database ([2 USC 1614](https://uscode.house.gov/us/usc/t2/s1614/)): [GAO-26-108486](https://www.gao.gov/products/gao-26-108486) estimates that 22% of LD-2 reports name someone whose past government post was not fully disclosed, and [GAO-25-107523](https://files.gao.gov/reports/GAO-25-107523/index.html) that 9% of the reports whose amount was documented had it wrongly rounded.
- **Retention:** registrations for six years after they end, reports for six years after filing ([2 USC 1605](https://uscode.house.gov/us/usc/t2/s1605/)). The Senate still offers those of 1999, but is not bound to.

## How the rules and forms changed

| When | Change | In the data |
|---|---|---|
| 1996-01-01 | [LDA](https://www.govinfo.gov/content/pkg/PLAW-104publ65/html/PLAW-104publ65.htm) in force, in place of an act of 1946: half-yearly reports, amounts rounded to $20,000 above $10,000, past posts of two years | Nothing before filing year 1999 |
| 1998-04-06 | [Technical amendments](https://www.govinfo.gov/content/pkg/PLAW-105publ166/html/PLAW-105publ166.htm): the tax-law methods clarified | `expenses_method` is null on filings of 1999 |
| 2008-01-01 | [HLOGA](https://www.govinfo.gov/content/pkg/PLAW-110publ81/html/PLAW-110publ81.htm): quarterly reports, rounding to $10,000 above $5,000, past posts of 20 years, government clients marked, electronic filing, online access | `filing_type` from `MM`, `YY` to `Q1` to `Q4` |
| 2008-07-30 | First [contribution reports](https://lda.gov/api/) due | `contributions` starts with the first half of 2008 |
| 2009-06 | Lobbyists leave [through line 23 only](https://lobbyingdisclosure.house.gov/0609_Notice_Lobbyist_Terminations_Final.pdf) | Not in the API |
| 2009-09-22 | Issue code [`TAR`](https://lobbyingdisclosure.house.gov/092209_TARIssueCode.pdf) for tariff bills | Before, they are under `TRD` |
| 2010-06-10 | Guidance: a past post counts from [first lobbying for each client](https://www.everycrsreport.com/files/2021-11-29_RL34377_4dbf02d95d7468071a6d76b7fb49660f888cda57.html) | `covered_position` can differ by client |
| 2015-01-20 | [Last day of the downloaded form](https://lobbyingdisclosure.house.gov/); all LD-1 and LD-2 online since | |
| 2019-01-03 | [JACK Act](https://www.govinfo.gov/content/pkg/PLAW-115publ418/html/PLAW-115publ418.htm): convictions. The [forms followed by 2019-03-29](https://lobbyingdisclosure.house.gov/Notice_re_JACK_Act.pdf) | `conviction_disclosures` empty before |
| 2021-02-14 | The Senate's [new database](https://lda.gov/api/redoc/v1/) holds agencies per issue; older filings were carried over per filing | `government_entities`: [what it means](reading_the_fields.md#agencies-are-of-the-filing) |
| 2022-02 | The system changes again: `dt_posted` loses its fractions of a second, and filings posted from 15 February lacked amounts until [fixed on 28 March](https://lda.gov/api/redoc/v1/) | That it was a new system is our inference |
| 2026-01-09 | `lda.senate.gov` gives way to [`lda.gov`](https://lda.gov/api/redoc/v1/), and closes by 2026-07-31 | Addresses in `url` columns |

More steps of the forms, such as the guidance on past posts and on naming clients: [the House's table](../../house/lobbying_disclosures/law_and_forms.md#how-the-rules-and-forms-changed).
