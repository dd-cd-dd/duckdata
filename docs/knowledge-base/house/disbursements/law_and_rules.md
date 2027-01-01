# Law and rules behind the report

What makes the House publish its spending, what the report must hold, and which rules decide whether an expense can appear in it. Statutes are linked to the [US Code](https://uscode.house.gov/us/usc/t2/s5535/), committee rules to the Committee on House Administration (CHA). Counts are of the landing of 2026-12-31.

## The statutes

| Law | Since | What it asks |
|---|---|---|
| [2 U.S.C. 5535](https://uscode.house.gov/us/usc/t2/s5535/) (P.L. 104-186, section 106; cited as 104b before the Code was renumbered) | August 1996 | The CAO submits a detailed, itemized report of House disbursements within 60 days of the end of each half year, printed as a House document |
| [2 U.S.C. 4108](https://uscode.house.gov/us/usc/t2/s4108/) (formerly 104a) | July 1964 | The same duty for both chambers. 5535(e) ends its use for the House; it still governs the [Senate's report](offices_and_members.md#the-senate). The House FAQ still cites 104a, and so did every book's letter until 2023 Q2; from 2023 Q3 they cite 5535a |
| [2 U.S.C. 506](https://uscode.house.gov/us/usc/t2/s506/) (P.L. 104-197, section 311) | 1996 | A table of each Member's mass mail, in pieces and cost, in total and per address of the district |
| [2 U.S.C. 5341](https://uscode.house.gov/us/usc/t2/s5341/) | September 1995 | One Members' Representational Allowance, in place of separate clerk-hire, expense and mail accounts |
| [2 U.S.C. 5505](https://uscode.house.gov/us/usc/t2/s5505/) | | Payments need the sanction of CHA |
| [2 U.S.C. 5507](https://uscode.house.gov/us/usc/t2/s5507/) | | Moving money between headings of the House appropriation |
| [2 U.S.C. 5537](https://uscode.house.gov/us/usc/t2/s5537/) | | The revolving fund for office equipment, one of [those shown net](printed_book.md#why-the-lines-add-up-to-more) |

The law asks for two reports a year, by June 30 and December 31. The House publishes four: the letter at the front of each book gives the CAO's reason as "the direction of the Committee on House Administration" (2009 Q3 and 2026 Q3 books).

## What the report must contain

[5535(b)](https://uscode.house.gov/us/usc/t2/s5535/) against what the files hold:

| Required | In the data |
|---|---|
| Name of each person who receives a payment | `vendor_name`; blank on internal charges, `WITNESS` where withheld, the card company for card purchases |
| Quantity and price of any item | `amount`; a quantity only on some lines, as `QTY - 10` inside `description` |
| Description of a service, the time required, name, title and amount of each person | For staff: title in `description`, period in `perform_start_dt` and `perform_end_dt` |
| All amounts appropriated, received or expended, and unexpended balances | Only in the PDF: the [Statement of Accountability](printed_book.md#statement-of-accountability) |
| Information given to the Comptroller General under [31 U.S.C. 3523(a)](https://www.law.cornell.edu/uscode/text/31/3523) | Not identifiable in the files |
| What CHA's regulations add | Mass communications besides mail ([resolution 110-10](printed_book.md#mass-mailings-and-mass-communications), cited in the books); the allowance of each Member |

No threshold: 314 lines are of one cent, and 777 are zero.

## Names withheld for a quarter

A witness heard in closed ("executive") session is left unnamed: the report shows "only the date of payment, voucher number, and amount paid", and the next report gives what was left out ([5535(c)](https://uscode.house.gov/us/usc/t2/s5535/)).

- **In the lines:** payee `WITNESS`, 156 lines in 34 of 43 quarters, $89,777.66 in all, 1 to 14 a quarter. All have a document number and a date, and the object code of witness travel (`2155`).
- **In the next book:** a "Listing of Excluded Information" from the 2013 Q2 book on, names only. The 2026 Q3 book names four people and Citibank for 2026 Q2, a quarter with four `WITNESS` lines. The number of names and lines does not always agree: 14 lines in 2016 Q2, five names in the 2016 Q3 book.
- Which name belongs to which line is not stated. The link of `WITNESS` lines to this rule is an inference from those counts; no House page says so.

## Deadlines and actual dates

| Step | When |
|---|---|
| Quarter ends | The four calendar quarters. Members' and committees' year ends January 2, so the last "quarter" of a [mass mail table](printed_book.md#mass-mailings-and-mass-communications) runs to January 2 |
| Letter of submittal to the Speaker | Usually 1 to 10 days after the quarter; eleven books of 2012 to 2017 have a letter dated before the quarter ended ([list](printed_book.md#the-69-books)) |
| Published | Within 60 days ([details](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/details)). 2026 Q3: files stamped 2026-11-23, day 54 |

`dd_effective_date` uses the 60 days, not the letter: on the day of the letter nobody outside could read the report.

## Corrections

The House does not edit a published line. "Corrections" appear in the quarter in which they are made, often as a negative line and a new one ([FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions)). Nothing ties the pair together. The tables printed only in the PDF are different: the next books reprint them for single Members, marked [Amended](printed_book.md#amended-tables). No rule on how long the files stay online was found; every quarter since 2009 Q3 is still served.

## Who decides what may be charged

| Rule | Covers |
|---|---|
| [Members' Congressional Handbook](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/members-congressional-handbook-6.25.26_0.pdf) (adopted 2023-09-28, updated 2026-06-25) | Member offices |
| [Committees' Congressional Handbook](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/committees-congressional-handbook-6.25.26_0.pdf) (2026-06-25) | Committees |
| [User's Guide](https://cha.house.gov/sites/evo-subsites/cha.house.gov/files/evo-media-document/users-guide-for-member-and-committee-offices-6.25.26.pdf) (2026-06-25) | How to lease an office, buy equipment, hire, pay |
| [ECMO handbook](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/060E7EA242C1E8675C994EFB95BCDA9B98E30A9C5A9C7B92D280DF4650D6924E.ecmo-handbook-as-of-1-23-25.pdf) (2025-01-23) | [Caucuses with their own money](offices_and_members.md#caucuses) |
| [Shared Employee Manual](https://cha.house.gov/sites/evo-subsites/republicans-cha.house.gov/files/migrated/documents/5E9ACF76CA21FE1AB043A5A50A12E4A89B57EB905D5DBEE978CB1FF36D25E7BE.shared-employee-manual-november-2025-.pdf) (November 2025) | [Staff paid by several offices](payees_and_pay.md#shared-employees) |
| [Committee resolutions](https://cha.house.gov/committee-resolutions) | [Allowance formula](member_allowances.md#the-formula), intern money, [student loans](payees_and_pay.md#student-loans-and-education) |
| Voucher Documentation Standards | What proof a voucher needs. Named by the handbook, kept on the House intranet, not public |

Each office also gets a monthly financial statement; "the expenditures reflected in the monthly financial statements are compiled and published in the quarterly Statement of Disbursements" (Members' handbook, Budgeting and Disclosure).

## Thresholds worth knowing

From the June 2026 Members' handbook unless linked otherwise. They hold now; earlier editions differed.

| Amount | Rule | Seen in the data as |
|---|---|---|
| 1/12 of the yearly maximum in the [Speaker's Pay Order](https://uscode.house.gov/us/usc/t2/s4532/) | Most one person can be paid in a month, lump sums included | Top of quarterly staff amounts |
| One month's pay | Most a lump sum can be ([2 U.S.C. 4537](https://uscode.house.gov/us/usc/t2/s4537/)) | `1100`, `(OTHER COMPENSATION)` |
| $1,200 to $38,500 a year | Pay rate of a paid intern, for no more than 120 days in 12 months | `PAID INTERN` titles |
| $1,000 a month | Car lease | `2145` |
| $500 | Appliances, and [habitation expense](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms) against furniture | `2610` below, `3106` above |
| $1,000 | Equipment goes on the House inventory; decorations stay below it | |
| $5,000 | A single piece of district furniture above this needs CHA's prior written approval | `3106` |
| $25,000 | Capital purchase, by the code's own label | `3122` to `3125`, against `3105`, `3106`, `3112` |
| $10,000 | The same for software | `3126`, against `3115` |
| $500, then $1,000 from 2025 Q3 | Cheap software, a supply, not equipment | `2623`, whose label changed |
| 500 people | A mailing or message counts as mass | [Tables in the PDF](printed_book.md#mass-mailings-and-mass-communications) |

## How long the money lasts

- A Member's allowance is for one legislative year, January 3 to January 2, and cannot be moved to the next. It is paid from the fiscal year appropriations it overlaps ([FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions)).
- An appropriation lasts its year and two more for late bills, then what is left goes back to the Treasury ([glossary](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/glossary-of-terms)). That shows as "lapsed appropriations" in the accountability statement of the July to September book.
- The allowance itself does not lapse: a bill for 2012 that arrives in 2016 is charged to legislative year 2012 and paid from the oldest appropriation still open ([FAQ](https://www.house.gov/the-house-explained/open-government/statement-of-disbursements/frequently-asked-questions)). Hence lines for budget years up to twelve years old.
