# Names, identifiers and joins

What identifies a report, a person and an asset, and what each joins to. Counts are of the list read on 2026-12-31, 5,745 reports.

## Report

`report_id` is the site's own id, a UUID, and names a report in every table. 619 paper reports have it in upper case, everything else in lower. **Keep the case**: it is the address.

An amendment has an id of its own and no field that names the report it corrects. The link is by name and title: [count one version](coverage_and_comparability.md#count-one-version-of-a-report).

## One person, several names

eFD has **no identifier of a person**. The same Senator appears in up to four spellings, mostly one online and one or more on paper:

| Variation | Examples |
|---|---|
| Upper case on paper | `BLUNT, ROY ` and `Blunt, Roy` |
| Trailing and double spaces | `MORAN`, `ROY `; `Enzi, Michael  B` |
| Given name or nickname | `REED, JACK`, `REED, JOHN F`; `CRUZ, RAFAEL EDWARD (TED)`; `UDALL, TOM S`, `Udall, Thomas`; `TESTER, JON`, `Tester, Raymond J` |
| Suffix in either field, comma or not | `Casey, Jr.`; `Perdue , Jr`; `Manchin, III`; `MANCHIN, JOSEPH III` |
| A number inside the surname | `Duckworth, 2242854`; `Young, 2245623` with the first name `Senator Todd` |
| Two accounts | `Harris ` as candidate, `Harris` as Senator |

Surnames are shared: Brown (four people), Scott, Johnson, Smith, Murphy, Marshall, Young, Graham, Williams. **A surname without a state is not a person.**

A safe key is the surname up to the comma, trimmed and in upper case, with the state. It joins every spelling above. It needs a hand for two people of one surname and state, such as the Senators Lindsey and Darline Graham of South Carolina, and for reports without a state.

### `state_code`

The site shows no state. It is derived from which state's search lists the report.

- Null on 228 reports, all by Senators or former Senators: Blunt, Carper, Duckworth (under the name with a number), Gardner, Menendez, Portman, Stabenow, Toomey and Udall have some. Other reports of the same people have it, so it can be filled by surname.
- A candidate's state is also on the page: `State of Candidacy: UT`, with the day the candidacy began, which 61 of the 304 pages held leave empty.

### `office`

Text made by the site, with changing content:

| Form | Reports | Meaning |
|---|---:|---|
| `Carper, Thomas R. (Senator)` and other names | 3,919 | Office and the filer's role at filing; 21 end in `(Former Senator)` |
| `Senator`, `Former Senator`, `Candidate` | 1,183 | Paper reports |
| `Candidate (Candidate)`, `Former Senator (Candidate)`, `Former Senator (Former Senator)` | 640 | Candidates, and Senators when they were candidates or had left |
| `Afghanistan War Commission (Former Senator)`, `Agriculture, Nutrition &amp; Forestry (Former Senator)` | 3 | A later body; the second with an HTML entity left in |

The words in brackets, unlike `filer_type_code`, are about the time of filing.

The name in the heading of a page is fuller: `The Honorable A. Mitchell McConnell Jr. (McConnell, A. Mitchell Jr.)`. Behind the name stands the office today, or `(Former Senator)`.

## To the Bioguide ID

The [Biographical Directory](https://bioguide.congress.gov/)'s id is what most data on Congress is keyed by. The clean `reports` has it as `bioguide_id`, matched by name; null for candidates who never sat in Congress. Two lists lead there by surname and state:

| List | Covers |
|---|---|
| [Senate's contact list](https://www.senate.gov/general/contact_information/senators_cfm.xml) | The 100 Senators of today, with `bioguide_id` |
| [congress-legislators](https://github.com/unitedstates/congress-legislators) | Every Senator with the dates of each term, and ids of the FEC, ICPSR, GovTrack, LIS and others |

With the second, surname and state found a type 7 report in every year from 2019 to 2026 for all 100 Senators in office on 15 May. Match on the term's dates too, since a state can have had two of one surname.

**Most losing candidates are in neither.** They have a candidate id at the Federal Election Commission; name, state and year are all there is to match on.

## Assets and companies

- **Ticker** is the only identifier of an asset, and only where the filer picked it. In PTRs 2,403 of 11,772 lines have none; in `assets` it is null on about half of the lines. A few comments hold a CUSIP.
- Tickers change hands. Join to prices by ticker **and** date.
- Companies, employers, creditors and payers are free text with a city and state: `Wells Fargo Los Angeles, California` and `Wells Fargo Los Angeles, CA`. No LEI, EIN or registry number. To reach an [LEI](../../gleif/code_lists/README.md), match names, and say so.

## Related records

| Dataset | Relation | Join |
|---|---|---|
| [House financial disclosures](../../../sourcing/house/FD_financial_disclosure_reports.md) | The same law and the Clerk of the House. Senators who came from the House have earlier reports there; a House member who runs for the Senate files there, not here (p. 5 of the [instructions](https://www.ethics.senate.gov/wp-content/uploads/2026/07/acfec831-2c03-4c3b-a020-e914de75a5b0-cy25-fd-instructions.pdf)). Bands differ at the low end, and trades have a code for the asset | Name and state |
| [House gift travel](../../../sourcing/house/GTF_gift_travel_filings.md) and the Senate's own [gift rule filings](../gift_travel/README.md) | Trips paid by private sponsors. Part 6 leaves out those reported in time under Senate Rule 35, so the two complete each other | Name, dates, sponsor |
| [Lobbying contributions, LD-203](../../house/lobbying_disclosures/README.md), as filed with the House | What lobbyists pay for events and in honour of Members; payers in Parts 1, 2, 5 and 6 may be registrants or clients | Names as text |
| [FEC campaign finance](../../../sourcing/fec/FEC_campaign_finance.md) | A candidate for the Senate registers there too; loans to the own campaign may show as liabilities here | Name, state, cycle; FEC id through congress-legislators |
| [Statement of Disbursements](../../../sourcing/house/SOD_statement_of_disbursements.md) and its Senate counterpart | Salaries of Members and staff, which Part 2 leaves out | Name |
| Votes, committees, hearings | To set trades against official acts, by the Bioguide or LIS id and the date. Use the trade's date and the day of filing: the public learnt of it then | Bioguide, LIS |
