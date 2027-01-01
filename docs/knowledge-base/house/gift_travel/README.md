# House gift travel (`house/gift_travel`)

Trips that private sponsors paid for, taken by Members of the US House, its officers and staff for their official work: who went, for which Member, where, when and who paid, with the PDF of each filing. How it is fetched: [sourcing](../../../sourcing/house/GTF_gift_travel_filings.md). Counts are of the lists landed 2026-12-31, unless dated otherwise.

| Aspect | Value |
|---|---|
| Unit | A filing: one traveller, one trip, or an amendment of one |
| Producer | The traveller and the sponsor declare; the [Committee on Ethics](https://ethics.house.gov/travel/) approves the trip beforehand; the [Clerk of the House](https://disclosures-clerk.house.gov/GiftTravelFilings) publishes, under [2 U.S.C. 4712](https://uscode.house.gov/us/usc/t2/s4712/) |
| Tables | Clean: `duckdata.data.house.gift_travel`; start with `filings`. Raw: three in `duckdata.raw.house.gift_travel` |
| Time span | Filing years 2020 to 2026, a rolling window of six years at the source |
| Size | 10,004 filings online, 387 of them amendments; 1,841 in the Members' folder, 8,163 in the staff's |
| Frequency and lag | Due 15 days after the trip. The PDF is posted a median of 14 to 17 days after it (2020 to 2022) |
| Revised | By a further filing, marked as an amendment. The index is also edited in place |
| Only in the PDFs | Costs, relatives, approval and agenda; the clean tables have them for forms that are not scans: [coverage](clean_tables.md#what-the-forms-give) |
| Not in it | trips paid for by governments, campaigns or friends |

## Quirks

1. **No amount is in the lists.** Transport, lodging, meals and other costs are in the PDFs alone, most of which are scans: a sum over `trip_expenses` is never that of all trips. [Costs](what_a_filing_contains.md#costs).
2. **An amendment counts as a filing** and names no original. 318 of 387 match one by traveller and dates. It can be the corrected page alone. Another 84 trips were filed twice as originals. [Amendments and repeats](coverage_and_comparability.md#amendments-and-repeats).
3. **A filing is a person, not a trip of a group.** One sponsor's event of February 2024 is 224 filings. [Events](coverage_and_comparability.md#one-event-many-filings).
4. **`member_name` is often not the traveller.** On a staff filing it is the Member the person works for. Leaders and chairs collect the staff of their offices and committees: Steve Scalise has 152 filings, one his own. [Members](names_and_identifiers.md#member_name).
5. **`MT` is not quite "Member".** At least 25 filings of that folder are by staff, and a few dozen Members' own trips are under `ST`. [Folders](names_and_identifiers.md#the-folders-st-and-mt).
6. **`district` is the Member's latest,** on old filings too. Ami Bera's of 2021 say `06`, when he [sat for the 7th](https://www.govinfo.gov/content/pkg/CDIR-2022-10-26/html/CDIR-2022-10-26-CA-H-7.htm). [State and district](names_and_identifiers.md#state-and-district).
7. **Sponsors are free text,** several in one cell, without an id. The Aspen Institute stands in 64 different strings, alone or with others. [Sponsors](names_and_identifiers.md#sponsors).
8. **A destination is a place of official activity,** not an itinerary, and abroad often only a country. [Destinations](names_and_identifiers.md#destinations).
9. **Dates are the days the sponsor paid for,** as typed by hand. Four trips last over 20 days on paper. [Wrong dates](coverage_and_comparability.md#dates-that-cannot-be-right).
10. **The year is that of filing.** 191 filings are of a trip that ended in another year. [Years](coverage_and_comparability.md#which-year).
11. **2020 and late 2025 are nearly empty:** the pandemic, and the lapse in appropriations, when nobody may set out on such a trip. [Gaps in time](coverage_and_comparability.md#gaps-in-time).
12. **31 index rows are blank but for the Member.** They are probably filings taken back, and their `year` is not that of filing. [Withdrawn filings](coverage_and_comparability.md#withdrawn-filings).
13. **Two different sponsor regimes set the length.** One that employs lobbyists may pay for one day and a night or two; others for four days, or seven abroad. [Limits](rules_and_deadlines.md#how-long-a-trip-may-be).

## Files in this directory

| File | Covers |
|---|---|
| [rules_and_deadlines.md](rules_and_deadlines.md) | Statute, House rule and regulations; who may pay; limits; deadlines; how they changed since 1995 |
| [what_a_filing_contains.md](what_a_filing_contains.md) | The forms question by question, attachments, costs, form versions, and how to read the PDFs |
| [coverage_and_comparability.md](coverage_and_comparability.md) | What is missing, counts against the Committee's approvals, gaps, amendments, withdrawn filings, wrong dates |
| [names_and_identifiers.md](names_and_identifiers.md) | `DocID`, folders, names, seats, sponsors, destinations, and joins to other datasets |
| [clean_tables.md](clean_tables.md) | How the clean tables are derived, checked and queried |
| [gift_travel_clean_data_dictionary.md](gift_travel_clean_data_dictionary.md) | Every column of the clean tables |
| [gift_travel_data_dictionary.md](gift_travel_data_dictionary.md) | Every column of the three raw tables |

## Sample queries

On the raw tables, current landing only. The clean tables are easier: [queries](clean_tables.md#querying-safely).

Filings of a Member and the Member's staff, newest first:

```sql
select travel_dates, filer_name, destinations, sponsor, is_amendment,
    'https://disclosures-clerk.house.gov/' || pdf_path as pdf_url
from duckdata.raw.house.gift_travel.search_results
where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.gift_travel.search_results)
    and member_name = 'Bera, Ami'
order by travel_dates_sort desc;
```

Who pays for the most people to travel, a year of travel at a time:

```sql
select left(travel_dates_sort, 4) as travel_year, trim(sponsor) as sponsor_as_typed,
    count(distinct (lower(filer_name), travel_dates_sort)) as trips
from duckdata.raw.house.gift_travel.search_results
where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.house.gift_travel.search_results)
group by travel_year, sponsor_as_typed
qualify row_number() over (partition by travel_year order by trips desc, sponsor_as_typed) <= 3
order by travel_year, trips desc;
```

## References

| Document | What it covers |
|---|---|
| [2 U.S.C. 4712](https://uscode.house.gov/us/usc/t2/s4712/); [Public Law 110-81](https://www.govinfo.gov/content/pkg/PLAW-110publ81/pdf/PLAW-110publ81.pdf), section 304 | The duty to post the filings, how soon, how long, what may be left out |
| [House Rule XXV](https://www.govinfo.gov/content/pkg/HMAN-119/html/HMAN-119-pg1011.htm), with its history | Clause 5: the gift ban, the exception for travel, what is disclosed |
| [Travel Regulations of 2021](https://ethics.house.gov/wp-content/uploads/2023/12/TRAVEL-REGULATIONS-eff-4-1-21_0.pdf) | In force for trips from 1 April 2021: definitions, sponsors, limits, forms, deadlines |
| [Travel Regulations of 2012](https://ethics.house.gov/wp-content/uploads/2012/12/travel-regs_0.pdf) | For trips from 1 April 2013 |
| [Travel Guidelines of 2007](https://ethics.house.gov/wp-content/uploads/2024/12/02.20.07.pdf) | The first, of 20 February 2007 |
| [Ethics Manual: sponsored travel](https://ethics.house.gov/manual/officially-connected-travel-paid-for-by-a-private-source-ethics-committee-travel-regulations/), [foreign governments](https://ethics.house.gov/manual/travel-paid-for-by-a-foreign-government/) | Plain-language guides |
| [Travel FAQs](https://ethics.house.gov/faqs-about-travel/), [calculator of deadlines](https://ethics.house.gov/travel-calculator/) | Which trips need which form; counting the days |
| [Travel forms](https://ethics.house.gov/travel-forms/) | The six forms in use, each linked in [what a filing contains](what_a_filing_contains.md#the-forms) |
| [Travel pink sheets](https://ethics.house.gov/category/travel-pink-sheets/) | The Committee's dated notices, since 2008 |
| [Activity report, 119th Congress](https://ethics.house.gov/wp-content/uploads/2026/12/Summary-of-Activities-119th-Congress.pdf) | Requests and approvals of 2025 and 2026; [earlier reports](coverage_and_comparability.md#filings-against-approvals) |
| [Statement of the Committee, 2014](https://ethics.house.gov/press-releases/statement-chairman-and-ranking-member-committee-ethics-regarding-disclosure-privately/) | How these filings relate to annual financial disclosure |
| [CRS report RS22566](https://www.everycrsreport.com/reports/RS22566.html), 2008 | The changes of 2007 |
| [Campaign Legal Center to the Committee](https://campaignlegal.org/sites/default/files/2023-07/CLC%20Letter%20to%20House%20Ethics%20Committee%20re%20Travel%20Gift%20Enforcement_FINAL.pdf), 2023 | A review of Members' filings of early 2023 for missing parts; an advocacy group's count, not checked here |
| [Howard Center project](https://www.ire.org/2025/09/30/student-built-database-shows-lawmakers-skirting-travel-rules/), 2025 | 17,000 trips of 2012 to 2023 read by OCR |
