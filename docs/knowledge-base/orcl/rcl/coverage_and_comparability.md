# Coverage and comparability

What the register's tables hold for each period, and which changes over time are changes in the record rather than in lobbying. Counts are of the crawl of 2026-12-21; "inference" marks a reading of ours. What a row states is in [what_a_return_says.md](what_a_return_says.md).

## Profiles are survivors

A profile is the entry as it stands. The Registrar **may** publish former entries ([section 7(2)](https://www.legislation.gov.uk/ukpga/2014/4/section/7)); the 2015 guidance promised ["at least one year"](https://assets.publishing.service.gov.uk/media/5a80626eed915d74e33fa1f5/20151111Guidancerevised.pdf) (3.6). No profile gives a ceasing day before 13 February 2025. So firms that left earlier are missing, and with them all their returns. The client pages do not repair this: every firm they name has a profile.

| 31 March | Registrants, official (`accounts_years`) | Profiles registered by then and not ceased | Profiles with a return for January to March |
|---|---:|---:|---:|
| 2015 | 41 | 28 | 48 |
| 2016 | 116 | 69 | 69 |
| 2017 | 123 | 80 | 79 |
| 2018 | 132 | 91 | 90 |
| 2019 | 140 | 100 | 98 |
| 2020 | 143 | 109 | 108 |
| 2021 | 152 | 125 | 127 |
| 2022 | 194 | 155 | 157 |
| 2023 | 209 | 183 | 185 |
| 2024 | 213 | 199 | 200 |
| 2025 | 240 | 241 | 250 |
| 2026 | 247 | 250 | 255 |

- **For the size of the register, use `accounts_years`.** Growth measured on profiles is too steep: 69 to 250 against 116 to 247.
- **Published studies that used the files of their day found more.** McKay and Wozniak counted 918 clients and 116 consultancies for January 2015 to September 2016 ([2020](https://doi.org/10.1057/s41309-019-00074-9), page 113); the profiles now give 736 client names and 79 firms with a return, 68 of them naming a client. Global Witness counted 384 lobbyists for 2015 to 2024 ([2025](https://globalwitness.org/en/campaigns/fossil-fuels/uk-pr-firms-increased-fossil-fuels-lobbying-since-paris-agreement/)); the profiles give 241 with a return, 215 naming a client. Definitions differ a little.
- **249 registrants in March 2025,** in the [EIC report](https://eic.independent-commission.uk/document/report-lobbying-business-appointment-rules-and-disclosure/), is the CIPR's figure. The Registrar's is 240.
- **The next crawl can lose more.** Only the current crawl counts here, so an entry the Registrar removes goes from here too; its rows stay in raw, under the crawl that saw them.

## What the bulk files add

The quarterly files start with 2023 Q1. They hold 148 rows of 31 entries that no profile shows for the quarter: 139 of 28 entries without a profile, one of them the test row `Test CMS`, and 9 of 3 firms whose profile lacks the return. The files of 2015 to 2022 exist as workbooks, which answer 403 (`bulk_files.rows_held = 0`).

They repair little, and only from 2023, so a series built on both **steps up at 2023 Q1**: from 118 firms naming a client in 2022 Q4 to 148, where the profiles alone go to 128. For a trend use `return_clients` alone. The query is in [clean_tables.md](clean_tables.md#every-declaration-the-lake-holds).

## 2023 Q2 is missing

No profile and no client page shows April to June 2023, though 186 entries have returns on both sides of it. The law required returns, and a bulk file has 10 rows from 4 firms, so this is a gap in publication, not a quarter of silence (inference). Do not read clients gained or lost across it, and compare 2023 with other years by quarter, not by year.

## Four quarterly files are fragments

| File | Firms in the file | Profiles naming a client that quarter |
|---|---:|---:|
| 2023 Q2 | 4 | none |
| 2023 Q3 | 7 | 141 |
| 2024 Q4 | 10 | 182 |
| 2025 Q1 | 7 | 176 |
| the other nine | 123 to 192 | 117 to 192 |

`partial_file` marks their rows. A firm that is absent from them has not left. The 2025 Q1 file may not even hold that quarter: 30 of its 43 rows match the same firm's return for 2024 Q4, and 7 its return for 2025 Q1.

## Returns are rewritten in place

The register shows a return as corrected, without a date. Two cases prove it:

- `NorthPoint Strategy Ltd` removed the Jazz APPG "in five quarters between April 2023 and September 2025, as no payment was made" (its `notes`). The client is still in five quarterly files, 2023 Q3 to 2024 Q3, and on none of its returns.
- `Birmingham Airport` and `GB Railfreight` were credited to the wrong firm by the Registrar's office in 2015 (`clients.notes`).

So where a file and a return disagree, the return is the register as it now stands and the file an earlier state (inference: no file says when it was made). Most differences are respelt names. What differs in substance:

| `return_shows` in `quarterly_file_clients` | Rows | Reading |
|---|---:|---|
| `other_clients` | 107 | 69 respellings; 38 not: SME4Labour 29 (2025 Q1), Jazz APPG 5, Gemserv 2, Bradshaw Advisory 2 |
| `nil` | 11 | The return now says nil: Campaign Marketing Services 5, Beyond 2050 3, Cogitamus 2, and a client called `test` |

The other way round, the nine full files lack only 2 to 16 of the client rows their quarters have on returns.

Names are rewritten too: [names_and_identifiers.md](names_and_identifiers.md#names-are-overwritten).

## One firm: Policy Connect

Policy Connect runs the secretariats of parliamentary groups. It names 2 to 10 clients a quarter from 2015 Q2 to 2016 Q4, files nil for 2017 Q1 and Q2, then names 239 clients in 2017 Q3 and 90 to 247 a quarter since. A change of habit at one firm thus makes the largest jump in the data, 180 client rows in 2017 Q2 to 475 in Q3.

| Year | Client rows | Policy Connect | Share |
|---|---:|---:|---:|
| 2016 | 926 | 15 | 1.6% |
| 2017 | 1,415 | 486 | 34.3% |
| 2018 | 2,002 | 938 | 46.9% |
| 2019 | 1,900 | 890 | 46.8% |
| 2020 | 2,329 | 876 | 37.6% |
| 2022 | 3,420 | 769 | 22.5% |
| 2024 | 4,205 | 423 | 10.1% |
| 2025 | 4,760 | 398 | 8.4% |

Count firms, or leave it out, before speaking of growth. In 2017 the Registrar told its chair that his work for it ["is classed as lobbying"](https://www.publicaffairsnetworking.com/news/legislator-or-lobbyist-barry-sheerman-has-been-forced-to-decide); that this caused the change is an inference from the timing.

## A quarter listed twice

Seven firms show a quarter twice; `return_no` keeps the two apart, and nothing on the page says which prevails. Five of the seven are 2015 Q4. In three of those, the list with `return_no` 1 looks **misdated** and fits 2020 or 2021 (inference):

| Firm | Evidence |
|---|---|
| The Terrapin Group Ltd | Its four clients are exactly those of its 2021 Q1 return, and none is on another return before 2020 Q4 |
| Luther Pendragon Limited | Names the APPG on First Do No Harm, otherwise listed from 2021 Q1 on |
| Sovereign Strategy Limited | Names RLDatrix, otherwise listed only for 2020 Q3 and Q4 |

Leave them out of a list of 2015 Q4 and of any "first quarter of a client":

```sql
select registrant_name, client_name, min(quarter_start) as first_quarter
from duckdata.data.orcl.rcl.return_clients
where not (quarter_start = '2015-10-01' and return_no = 1 and registrant_name in (
    'The Terrapin Group Ltd', 'Luther Pendragon Limited', 'Sovereign Strategy Limited'
))
group by all;
```

The other four are Cooley (UK) LLP and T&I Communications Ltd (2015 Q4), AA Access Partnership Limited (2017 Q3) and Westco Trading Limited (2020 Q4).

## Gaps in a firm's returns

Besides 2023 Q2, 21 entries skip at least one quarter between their first and last return. A gap can be a time off the register, a late return or an unpaid one. `notes` explains a few, such as Quatro Public Relations Limited, which left on 1 January 2023 and rejoined on 18 July 2024. Nine entries skip 2020 Q2, the most of any quarter: the Registrar imposed no penalties for lateness then ([2020-21 statement](https://assets.publishing.service.gov.uk/media/63529c7de90e07768a8cf8ab/CCS207_CCS0221089028-001_RoCL-Statement-of-Accounts-2020-21_Web-Accessible-2.pdf), page 8); that this is why is an inference.

## When the rules or the form changed

What the Act asks a return to state has not changed; what firms were told to declare has. From the [statements of accounts](statements_of_accounts.md):

| When | Change | Effect on the data |
|---|---|---|
| Nov 2015 | Guidance asks for full, consistent client names | Fewer acronyms, in principle |
| 2017-18 | Office works on "removing any over-declaration of clients" | Old returns can differ from what was filed |
| Jan 2020 | Test for codes of conduct tightened | Fewer declared codes |
| Jan and Aug 2020 | Guidance for APPG secretariats; the quarter before registration | APPG rows; first returns |
| May 2022 | Declaration by APPG secretariats simplified | `funded_by` more common, though the rise starts in 2022 Q1, before it |
| Jul 2023 | "Any method" of communication, foreign clients, codes addressed to outsiders | Codes; possibly clients |
| 2025-26 | Return clarified for APPGs | Wording of APPG rows |

## The search counts more than it lists

The register's search announces 6,400 clients and lists 6,237, and announces 317 lobbyists and lists 316: its last page says 301-317 and has 16 rows. The 256 current profiles match the current register file one for one, so the missing entry is not in that file. What the counters count beyond the rows is not known.
