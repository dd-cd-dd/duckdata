# House gift travel: what a filing contains

The lists say who, where, when and who paid. Everything else is in the PDF: [`documents`](gift_travel_data_dictionary.md#duckdatarawhousegift_traveldocuments) in raw, its text in the clean `pages`, its forms in columns from [`trip_documents`](clean_tables.md#what-the-forms-give) on, where they are not scans. Figures on PDFs are of all 10,004 that the Clerk listed on 2026-12-31, unless they name others.

## The forms

One PDF is a bundle. The [regulations](https://ethics.house.gov/wp-content/uploads/2023/12/TRAVEL-REGULATIONS-eff-4-1-21_0.pdf) (section 602) ask for these parts:

| Part | Made by | When | What it says |
|---|---|---|---|
| [Member/Officer](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Member-Officer-Post-Travel-2023-new-logo.pdf) or [Employee Post-Travel Disclosure Form](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Employee-Post-Travel-2023-new-logo.pdf) | Traveller | After | The disclosure itself, on page 1 |
| [Sponsor Post-Travel Disclosure Form](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Sponsor-Post-Travel-2023-new-logo.pdf) | Sponsor | After | The actual cost |
| [Traveler Form](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Traveler-Form-2023-new-logo_2.pdf), page 2 | Traveller | Before | The request: purpose, relative, a staff member's authorisation |
| [Primary Trip Sponsor Form](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Primary-Trip-Sponsor-Form-2023-new-logo.pdf) | Sponsor | Before | Money, lobbyists, hotel, transport, estimated cost |
| [Additional Sponsor Form](https://ethics.house.gov/wp-content/uploads/2024/11/Travel-Additional-Sponsor-Form-2023-new-logo.pdf) | Each further sponsor | Before | Its part, and whether foreign governments fund it |
| Invitation, list of House people invited | Sponsor | Before | Names, titles and why each was asked |
| Agenda, as planned and as held | Sponsor | Both | Hour by hour |
| List of House people who took part | Sponsor | After | |
| Approval letter | Committee | Before | Conditions, and a note if the request was late |

Not every bundle has them all. The Committee itself warns that a filing [may lack paperwork](https://ethics.house.gov/wp-content/uploads/2026/12/Summary-of-Activities-119th-Congress.pdf). The Campaign Legal Center counted, for Members' filings of January to July 2023, [36.6% without a personal agenda and 9.2% without the list of invitees](https://campaignlegal.org/sites/default/files/2023-07/CLC%20Letter%20to%20House%20Ethics%20Committee%20re%20Travel%20Gift%20Enforcement_FINAL.pdf); its method was not checked.

## What each form asks

Questions of the forms "last updated 7/2023". Only those in the last column are in the lists.

| Form, question | Asks | In the lists |
|---|---|---|
| Post-travel, box | Original or amendment | `filing_type`, `is_amendment` |
| 1 | Traveller | `filer_name` |
| 2 | Relative who came, and the relation | No |
| 3a | Departure and return | `departure_date`, `return_date` |
| 3b | Days at personal expense | No |
| 4 | City of departure, destination, city of return | The destination |
| 5 | Sponsors who paid | `travel_sponsor`, `sponsor` |
| 6 | Meetings and events attended | No |
| 7 | Boxes for the four attachments | No |
| 8 | Whether the traveller did all that the agenda says, and if not why | No |
| Signature (employee) | Supervising Member: authorised in advance, expenses necessary | `member_name` |
| Sponsor post-travel, 4 | Travellers. One form may name several, if all is the same for each | No |
| 5 | Cost, for the traveller and for the relative, in four columns | No |
| 6 | Box: actual cost, not a daily allowance | No |
| Traveler, 5 | Relative at the sponsor's expense | No |
| 6 | Whether a sponsor employs a lobbyist or foreign agent; why a second night | No |
| 8 | How the trip relates to the traveller's duties, with a job title for staff | No |
| 9 | Lobbyists the traveller knows to have helped plan it | No |
| 10 | The Member's authorisation of an employee | No |
| Primary sponsor, 3 | Whether others gave money for the trip, and who | No |
| 4 | Every House person invited, and why | No |
| 8, 9 | University, no lobbyist, or a one-day event by a body that employs one; nights offered | No |
| 12 | The sponsor's interest in the subject | No |
| 13 | Mode and class of travel | No |
| 15 | Whether the event is arranged for Congress; the cost of meals a day | No |
| 16 | Hotel, city, nightly cost and why it was chosen | No |
| 18 | Estimated total cost for each participant | No |
| Additional sponsor, 3, 4 | Charity; money from a foreign government or multinational organisation | No |

So the sponsor's relation to lobbyists, which decides [how long the trip may be](rules_and_deadlines.md#how-long-a-trip-may-be), is on paper only.

## Costs

- **Four columns:** transportation, lodging, meals and other, the last with a description. They are for one traveller, even where the form names several.
- **The relative has a line of its own.** Add it for the cost of the trip.
- **Two sets of figures:** the Primary Trip Sponsor Form has estimates from before the trip, the Sponsor Post-Travel Form the actual cost. Take the second.
- **Actual may still be estimated.** Where the sponsor does not know within 15 days, it gives good-faith estimates and the traveller [files an amendment later](https://ethics.house.gov/wp-content/uploads/2023/12/TRAVEL-REGULATIONS-eff-4-1-21_0.pdf) (603). The lists do not say which figures are estimates.
- **Days at personal expense are not costed.**
- **No total is published** by the Clerk or the Committee.

An example, [`500022694`](https://disclosures-clerk.house.gov/gtimages/MT/2020/500022694.pdf), 23 pages, a Member's trip to the United Kingdom in December 2019: transport $3,667.08, lodging $1,392.22, meals $692.41, other $84.99 and $20. For the spouse the sponsor paid $3,667.08, $648.51 for meals, and $84.99 and $20 again, and no lodging, as they shared a room. The request said 12 to 17 December, the disclosure 12 to 16.

## Reading the PDFs

- **Order:** usually the traveller's form, the sponsor's costs, page 2 of the Traveler Form, the sponsor's form, the approval letter, then lists and agendas. Do not rely on a page number.
- **Length:** median 24 pages, mean 28, from 1 to 352.
- **Scans:** all 362 PDFs of 2020 are scans without text. The form of 12/2018 had to be handed in at the Clerk's office, which [stamped it](coverage_and_comparability.md#how-late-filings-are). Those since are to be [sent by email](https://ethics.house.gov/wp-content/uploads/2023/12/Travel-Employee-Post-Travel-2023-new-logo.pdf), and from 2021 many PDFs have text on some pages.

| Filing year | PDFs read | No text at all | Text on some pages | Text on every page |
|---|---:|---:|---:|---:|
| 2020 | 362 | 362 | 0 | 0 |
| 2021 | 772 | 416 | 312 | 44 |
| 2022 | 1,590 | 588 | 912 | 90 |
| 2023 | 1,402 | 418 | 845 | 139 |
| 2024 | 2,113 | 627 | 1,329 | 157 |
| 2025 | 1,709 | 439 | 1,155 | 115 |
| 2026 | 2,056 | 377 | 1,404 | 275 |

- **Text may be the printed form without the answers.** They can be in form fields or notes, which the text of a page leaves out: of the 6,090 post-travel forms with text of their own, 2,845 are filled in by field. Those answers are in `form_entries`. Or they are handwriting or a picture, and nowhere.
- **Text may be out of date.** In [`500028218`](https://disclosures-clerk.house.gov/gtimages/MT/2024/500028218.pdf), page 2, the amended form, shows $7,539.78 for transport and has only the printed form as text; page 3, the original, yields $7,171.58. Look at every sponsor form in a bundle and read its box. Of the 124 filings listed as amendments whose sponsor's form could be read, 80 have one ticked `Original`, 15 one without a readable tick, and 29 one ticked `Amendment`. So the costs the clean tables have for an amendment may be the old ones: [how to tell](clean_tables.md#querying-safely).
- **Portfolios:** [`500023302`](https://disclosures-clerk.house.gov/gtimages/MT/2021/500023302.pdf) is a container of 7 files. Its one page says to open it in Acrobat, and that sentence is all its text. The forms are the files attached inside: take them out with `pdfdetach -saveall`. It is the only one whose text says so. Another, `500025878`, holds a file beside its own pages, an Additional Sponsor Form.
- **The footer dates the form:** `Version date 12/2018`, `05/2019` and `3/2021` before `last updated 7/2023`. Old versions go on being used: a bundle of 2023 can hold forms of both 2021 and 2023.
- **Forms before April 2021** tell "grantmaking" from "non-grantmaking" sponsors. Since then there is one Additional Sponsor Form.
- **Personal details:** page 1 of the Traveler Form, with office telephone and address, should be left out and sometimes is not.
