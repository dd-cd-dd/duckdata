# Identifiers and joins

What identifies a filing, a person, a seat and an asset, and how to reach other data. The source gives people no id; the clean `filings` has the Bioguide ID of Members, which joins the other House and Senate datasets.

## Filings

| Key | Form | Unique |
|---|---|---|
| `document_id` | Folder, year and number: `ptr-pdfs/2024/20024612` | Yes, one per PDF |
| `doc_id` | The Clerk's number, printed on e-filed PDFs as "Filing ID #" | No: 9110829 is in five yearly files. Exact repeats of a row aside, no other is in two |

- **From the index:** `ptr-pdfs` for type `P`, otherwise `financial-pdfs`, then `year`, then `doc_id`. This address is right for every index row whose filing a search has too.
- **From a search:** `href` without `public_disc/` and `.pdf`.

What the digits of `doc_id` mean, by the index:

| Digits | First | Rows | Types |
|---|---|---:|---|
| 4 | 6, 7, 8 | 464 | `W`, e-filed |
| 7 | 8, 9 | 14,192 | Any, on paper |
| 8 | 1 | 16,069 | `O`, `A`, `C`, `H`, `T` |
| 8 | 2 | 6,048 | `P` |
| 8 | 3 | 4,624 | `X` |
| 8 | 4 | 943 | `D`, 3 `E` |
| 8 | 5 | 3 | `G` |

The searches also have 7-digit PTRs of 2012 and 2013 that start with 2.

**Numbers are not in order of filing.** An e-filed one seems to be given when a draft is begun (inference): 20019182 was filed on 2026-04-30, among numbers around 20034000. A gap in the numbers is not a missing filing.

## People

In raw there is no id. A person is `prefix`, `last`, `first`, `suffix` as typed for that filing.

- **Compare without case and accents.** Names to 2013 are in capitals.
- **`first` varies most:** it holds middle names, initials and titles. 161 pairs of last name and seat that carry `Hon.` have more than one spelling of `first`. Do not join on it.
- **Last names vary too:** Delaney is McClain Delaney to the Clerk, Arenholz is Hinson, Coleman is Watson Coleman, Amata was Radewagen.
- **A seat is not a person, nor a person a seat.** Pelosi is `CA08` to 2012, `CA12` from 2013 and `CA11` from 2022. The seat may be stale too: in 2026 McBath files as `GA07` and McCormick as `GA06`, and the Clerk's list has them the other way round.
- **`state_dst` is the seat on the filing:** for a candidate the one sought, for a former Member the last one, unverified for each case. It is `00` for states with one seat, for delegates and where unknown.
- **`Hon.` marks most Members,** not all, and a few candidates. The searches tell better: `Former Member (PA07)`, `Congressional Candidate (TX21)`, or a bare seat for other Members.

### Members, with Bioguide IDs

**`filings.bioguide_id` of the clean tables has it** for 24,470 of the 24,540 filings of Members and former Members, [found by name, State and day](../members/clean_tables.md#which-datasets-have-the-id). The rest of this section is about raw.

The Clerk's [list of Members](https://clerk.house.gov/xml/lists/MemberData.xml) has `bioguideID` and a `statedistrict` in the form of `state_dst`. It is in the lake as `duckdata.raw.house.members.members`, with `statedistrict`, `bioguide_id` and `lastname`. Matched on 2026-12-31 on seat and last name, without case and accents:

| Filers | Matched | Not matched |
|---|---:|---|
| 117 with a PTR in 2026 | 113 | Delaney (the name), Hern (had left), McBath and McCormick (an old seat) |
| 506 spellings of name and seat marked `Hon.` under 2025 and 2026 | 428 | Mostly Members who left in January 2025 |

- **The list is of today.** For earlier years match by surname, State and day with [`name_keys`](../members/clean_tables.md#matching-a-name), which has the Members of every Congress. [congress-legislators](https://github.com/unitedstates/congress-legislators) has FEC numbers too; it is a third party's.
- **Match on the seat of the year of filing,** then on last name, then look at what is left by hand. The rest is short.

## The Senate

The Senate keeps its own system with other forms, ids and search ([its own dataset](../../senate/financial_disclosures/README.md)). A Member who moved there has reports in both, joined by `bioguide_id`, in tables with [the same columns and words](clean_tables.md#words-shared-with-the-senate). Type [`E`](filing_types.md#notices) marks most such moves, with the date. The bands, schedules and the law are the same; the lists of what a PTR leaves out [differ](../../senate/financial_disclosures/periodic_transactions.md#what-must-be-reported).

## Gift travel

Trips paid by private sponsors, for official work, are filed with the Clerk within 15 days of return, with sponsor, dates, places and cost ([House gift travel filings](../../../sourcing/house/GTF_gift_travel_filings.md)). [Schedule H](schedules_and_value_bands.md#c-to-j) of the annual report repeats those over the minimal value, without cost, beside trips paid by foreign governments, which are not in the gift travel filings. Join on `bioguide_id` to `member_bioguide_id` there, and the dates of the trip. Staff are in the gift travel filings and not here.

## Disbursements

The [Statement of Disbursements](../disbursements/README.md) has what the House paid for each Member's office, by the office's name and year. It has staff pay, so it can show who passes the [senior staff rate](schedules_and_value_bands.md#thresholds-by-year) and owes a report that is not online. It says nothing of a Member's own money.

## Lobbying

Lobbying reports name companies, bills and issues, not Members' assets. The only bridge is a company's name, typed freely on both sides.

## Elections

- **Candidates owe a report from $5,000,** the line at which the [law on campaign finance](https://www.law.cornell.edu/uscode/text/52/30101) makes a person a candidate. So nearly every `C` filer should have an FEC number, but it is not on the filing. Join on name, state, district and election year.
- **`election_year` of the candidate search** is the race, as typed: 401 rows have 0.
- **The other way round:** a candidate with money at the FEC and no `C`, `X` or `D` here may be late, or listed under another name.

## Assets

- **Free text.** The guide asks for the full name and, better, the ticker too. Nothing ties a holding to a CUSIP, ISIN or company number.
- **Ticker:** in parentheses on most e-filed shares, `(AAPL)`. It is of the day of filing: tickers are reused and renamed.
- **[Asset code](schedules_and_value_bands.md#asset-codes):** in brackets after it, from 2018. `asset_type_codes` has the meanings.
- **One asset has several names,** also in one report. Match on the ticker first, then on a name without "Common Stock", "Inc." and the like.

## Queries

Who filed trade reports under 2026, by the seat and last name to match on:

```sql
with idx as (
    from duckdata.raw.house.financial_disclosures.yearly_index
    qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
)
select state_dst, last, list_sort(list(distinct first)) as first_names, count(distinct doc_id) as trade_reports
from idx
where filing_type = 'P' and year = '2026'
group by state_dst, last
order by trade_reports desc;
```

Everything filed by one person, over changes of seat and spelling:

```sql
with idx as (
    from duckdata.raw.house.financial_disclosures.yearly_index
    qualify dense_rank() over (partition by filename order by dd_sourced_at desc) = 1
)
select state_dst, min(year) as first_year, max(year) as last_year, count(distinct doc_id) as filings
from idx
where strip_accents(last) ilike 'pelosi'
group by state_dst
order by first_year;
```
