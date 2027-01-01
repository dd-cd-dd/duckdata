# House gift travel: how the clean tables are derived

Why `duckdata.data.house.gift_travel` has its shape, how to query it safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](gift_travel_clean_data_dictionary.md). The DDL and comments are [V51](../../../../incubator/V51__data_house_gift_travel.sql) and, for what the forms say, [V52](../../../../incubator/V52__data_house_gift_travel_trips.sql); the build is [`gift_travel.py`](../../../../packages/dd_clean/src/dd_clean/house/gift_travel.py), the raw tables are in the [sourcing file](../../../sourcing/house/GTF_gift_travel_filings.md). Counts are of the lists as of 2026-12-31. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

| Table | Answers |
|---|---|
| `filings` | Who travelled, for which Member, when, and who paid. Start here |
| `destinations` | Where to, one row per place, with its country and US state |
| `trip_documents` | How far the forms in each PDF could be read, and on which pages they are. Start here for costs |
| `trip_expenses` | What the sponsor paid, one row per amount |
| `traveler_forms`, `sponsor_forms` | The two forms made after the trip, one row per form |
| `trip_approvals` | The Committee's letters of approval, one row per letter |
| `form_entries` | All that is filled in on any page: fields, ticked boxes, notes |
| `documents`, `pages` | The PDF of each filing and the text of its pages, agendas and lists among it |
| `index_entries` | What each yearly file of the Clerk says of a filing, word for word: for tracing a value of `filings` |

All join on `document_id`, the Clerk's `DocID`.

| Rule | Why |
|---|---|
| A filing has one row, whatever lists it: the yearly files, the search, or both | Neither has everything. State and district are in the files only, the PDF's address and folder in the search only |
| `filings` is built from every landing, not the current one | The Clerk removes a filing after six years. What was last said of it stays, and `in_index` and `in_search` say whether it is still listed |
| A value comes from the search, else from the yearly file of the latest year that has one | The search is live, the files are made the night before. The two say the same of all 10,004 filings they share |
| Filings withdrawn (31) keep their row, marked `is_withdrawn` | The files blank all but the Member. That they were withdrawn is inferred. For 15, the 2018 or 2019 file still has the trip, and `filings` takes it, the year and the type from there |
| Ten filings take state and district from the 2019 file | The 2020 file leaves them blank for former Members |
| `trip_filing_no` numbers the filings of one filer with the same two dates, originals before amendments | The Clerk links an amendment to nothing. The match is ours: see below |
| `destinations` takes the list of the search; for a filing never in it, the rows of the 2018 and 2019 files, else the text of the file as one place | The files join places with the commas that are also inside them |
| `country` and `us_state_code` are read from the words of the destination, by [`_places.py`](../../../../packages/dd_clean/src/dd_clean/house/_places.py) | `Cambridge, MD`, `Cambridge. MD`, `Austin, Texas` and `Isreal` are all in the list. A city alone (`Tel Aviv`) has no country here, as its words name none |
| `sponsor` is one line, `sponsor_lines` the lines as typed | In 517 filings the text has several. A break parts two sponsors in some and one long name in others, so the build does not split them |
| The forms are read by where an answer stands, by [`_trip_forms.py`](../../../../packages/dd_clean/src/dd_clean/house/_trip_forms.py) | The Committee's forms do not move, and an answer is a field, a note or typed text. `page_text` has only the last |
| Text loses spaces at its ends and repeated ones; a destination also a comma at its end | `Fargo, ND,` is `Fargo, ND`. Spelling is never changed. `index_entries` has the text as sent |

## Querying safely

- **Count trips with `trip_filing_no = 1`.** Of 10,007 filings not withdrawn, 9,603 are the first of their trip. 387 are amendments, and 84 more are second originals.
- **The match can miss.** 67 amendments are the first of their trip here: the original is older than the window, or gives other dates or another spelling of the name. Five trips have filings under two Members: a correction, or two people of one name.
- **For the latest word on a trip** take `trip_filing_no = trip_filing_count`.
- **Count filings, not rows, of `destinations`:** `count(distinct document_id)`. 970 filings in the search name several places.
- **Match sponsors by pattern:** `sponsor ilike '%aspen institute%'`. There are 848 spellings, and no id.
- **`filer_role` is the folder of the PDF.** About 1 filing in 150 is in the wrong one.
- **`district` is the Member's latest one, on filings of any year.** This is inferred: no Member has two in the files of 2020 to 2026, though most states drew new districts for 2023. To find a Member's id, join `member_last_name` and `state_district` to a list of Members of today, not of the year of the trip.
- **Dates are as typed.** Four trips have over 20 days between them, two of them 305 and 366: wrong years or months.
- **There is no date of filing.** `documents.dd_as_at_date`, when the PDF was last changed, is the nearest. `dd_effective_date` is the day the filing was due.

Where does the Aspen Institute take people? The United States (105 trips), Italy (58) and Kenya (29) lead.

```sql
select d.country, count(distinct f.document_id) as trips
from duckdata.data.house.gift_travel.filings as f
inner join duckdata.data.house.gift_travel.destinations as d on f.document_id = d.document_id
where f.trip_filing_no = 1 and f.sponsor ilike '%aspen institute%'
group by all
order by trips desc
limit 3;
```

From a filing to the text of its PDF. A page without text is a scan; `documents.text_status` says so for the whole file, and no row means that the lake lacks the PDF.

```sql
select f.filer_name, f.pdf_url, d.text_status, p.page_no, p.page_text
from duckdata.data.house.gift_travel.filings as f
left join duckdata.data.house.gift_travel.documents as d on f.document_id = d.document_id
left join duckdata.data.house.gift_travel.pages as p on f.document_id = p.document_id
where f.document_id = '500023604'
order by p.page_no;
```

What did each trip cost? Take the page `trip_documents` names, and look at `is_incomplete`.

```sql
select f.document_id, f.filer_name, f.sponsor,
    sum(e.amount_usd) filter (where e.person = 'traveler') as traveler_usd,
    sum(e.amount_usd) filter (where e.person = 'relative') as relative_usd,
    bool_or(e.amount_status = 'unread') as is_incomplete
from duckdata.data.house.gift_travel.filings as f
inner join duckdata.data.house.gift_travel.trip_documents as d on f.document_id = d.document_id
inner join duckdata.data.house.gift_travel.trip_expenses as e
    on d.document_id = e.document_id and d.sponsor_form_page_no = e.page_no
where f.trip_filing_no = f.trip_filing_count
group by all
order by traveler_usd desc
limit 3;
```

## What the forms give

Only forms with text of their own are read. A scan is not, even where a scanner has added text to it: that is a guess. Each PDF has a `parse_status`, each form and letter one of its own.

| `parse_status` | Of a form or letter | Of a PDF |
|---|---|---|
| `parsed` | Every answer asked for is read | Both post-travel forms are `parsed` |
| `partial` | Some are; `unread_answers` names the others | Something of a form is read |
| `unparsed_scan` | It is a scan | No form is read: they are scans, or on pages without text |
| `unparsed_form` | The form is laid out like none known | No form is read, for that reason |
| `unparsed_blank` | The form's own words are text, the answers are not | No form is read, for that reason |
| `no_form` | | Every page has text, and none is a form. One: a portfolio, its forms in files inside it |
| `unreadable` | | pypdf cannot open the file, or it is no PDF. None so far |

The answers asked for are name, dates, destination and sponsors of a traveler's form; sponsors, destination, dates, travelers and expenses of a sponsor's; date, destination, dates and sponsors of a letter. A `signed_date` is mostly typed but can be written by hand, so its absence alone leaves a form `parsed`.

Coverage of the 2,208 PDFs landed by 2027-01-01 00:50 UTC: all of 2020 and 2021, and 1,074 of 2022. "In the text" counts PDFs in which the form or letter was recognised at all.

| Filing year, folder | PDFs | With any text | Pages with text | `parsed` | `partial` | Neither |
|---|---:|---:|---:|---:|---:|---:|
| 2020, `MT` | 61 | 0% | 0% | 0 | 0 | 61 |
| 2020, `ST` | 301 | 0% | 0% | 0 | 0 | 301 |
| 2021, `MT` | 133 | 41% | 25% | 9 | 29 | 95 |
| 2021, `ST` | 639 | 47% | 24% | 34 | 117 | 488 |
| 2022, `MT`, part | 248 | 53% | 48% | 29 | 79 | 140 |
| 2022, `ST`, part | 826 | 59% | 36% | 52 | 258 | 516 |

| Filing year | PDFs | Traveler's form: in the text, `parsed`, `partial` | Sponsor's form | Approval letter |
|---|---:|---:|---:|---:|
| 2020 | 362 | 0 | 0 | 0 |
| 2021 | 772 | 96, 60, 15 | 189, 164, 7 | 318, 300, 1 |
| 2022, part | 1,074 | 193, 131, 18 | 387, 339, 38 | 559, 529, 3 |

- **Why a PDF is `partial`:** one form is a scan and the other is not, probably as travelers sign on paper more often than sponsors. 332 of 483 have the sponsor's form in full and no traveler's form in their text.
- **Why a form is:** dates without a year (`October 13`), or "See Attached" for the other expenses. Neither is filled in from elsewhere.
- **Checked against the Clerk's list:** both dates agree on 192 of 200 traveler's forms, 520 of 553 sponsor's forms and 774 of 840 letters. In the three opened beside their PDF, the paper itself says something else than the list: a wrong month, or a trip approved for other days than it took.
- **Totals in a cell** (`$641.85 (airfare) + $217 (coach bus) = $858.85`) are left out when the other amounts add up to them. When they do not, the cell is `unread`. The forms have no total of their own.
- **A rate** (`$735 ($245/night)`) is part of the description, never an amount.
- **`official_purpose`** is from question 8 of the Traveler Form and only where that is filled in as fields: 72 PDFs. The post-travel forms do not ask for a purpose; `meetings_attended` is the nearest.

## How it is written

```sh
just build house gift_travel
```

The build first reads the PDFs landed since the last one, two at a time, and commits them by the gigabyte: a build that is stopped goes on from there. It reads the forms in them the same way, about 2,200 PDFs in 2 minutes; those without any text are not opened. It then makes `filings`, `destinations` and `index_entries` anew from one snapshot and replaces them together, in about a second. The first 873 PDFs (3.8 GB, 21,268 pages) took 4 minutes.

After a change to `_trip_forms.py`, `dd_clean.house._trips.write_trips(con, afresh=True)` reads all of them again. `forms laid out like none we know` in the log names pages that are `unparsed_form`: if there are many, the Committee has a new version of a form. Add its column of places to `_TRAVELER` or `_SPONSOR`.

It can run beside a scrape. `pdf_held` is false for a PDF that has not landed, and the next build finds it.

## What a person does when a check refuses

The command logs the check with the first rows that fail it, and exits 1. The three tables made from the lists keep their rows. PDFs read by then stay read.

| Message | Refuses | What to do |
|---|---|---|
| `holds nothing: just scrape ...` | A lake without the index | Run the command it gives |
| `one_row_per_destination` | A filing whose rows in one yearly file differ in more than the destination | Read the rows in raw. Decide which row counts, or widen the key |
| `lists_agree` | More than 20 filings of which the files and the search say different things | Fewer are only logged, and the search wins. Many mean that one of them has a new format, or that they are of different days: scrape again |
| `filings_whole` | A filing that is not withdrawn without a filer, date, sponsor or destination | If the Clerk now leaves one out, allow it in the check, the comments and the dictionary |
| `codes_known` | A state or a PDF folder not in `STATES` or `ROLES` | Find out what it is and add it |
| `documents_listed` | A PDF of a filing that no search landing lists | A scrape landed it without its list: look at `documents` and `search_results` in raw |
| `unique_key` | A repeated key | Read the rows in raw |
| `amounts_stated` | An amount below 0, or one that does not go with its `amount_status` | A mistake in `amounts` of `_trip_forms.py` |
| `parts_whole` | A PDF with a part missing or repeated in raw | The landing is broken: see [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#landings) |

## Where each raw column went

| Raw table | Column | Clean |
|---|---|---|
| `yearly_index` | every column | `index_entries`: typed, `''` as null, a filing's rows as one. `row_no` is `first_row_no`: the rows of a filing always follow each other |
| `search_results` | `doc_id`, `is_amendment`, `filer_name`, `member_name`, `sponsor` | `filings`, under the same names (`document_id`) |
| `search_results` | `pdf_path` | `filings.pdf_url`; its folder is `filer_role_code`, its year `filing_year` |
| `search_results` | `destinations` | `filings.destinations` and a row each in `destinations` |
| `search_results` | `travel_dates`, `travel_dates_sort` | `departure_date`, `return_date`; the second is the departure again |
| `documents` | all but the bytes | `documents` |
| `documents` | `content`, `part_no`, `parts` | the text in `pages`, what is filled in on the forms in `form_entries` and the tables made of it; the bytes are in raw only |

## Deliberately left out

- **The bytes of the PDFs:** raw has them, as [`dd_clean/_documents.py`](../../../../packages/dd_clean/src/dd_clean/_documents.py) does for every dataset.
- **Scans:** nothing has been read by OCR, and the text some scanners add is in `pages` but not in the tables of the forms.
- **The forms of before the trip** (Traveler Form, Primary and Additional Sponsor Form) as columns. Where they have fields, `form_entries` has them by field name; typed text is in `pages`.
- **Files inside a portfolio.**
- **Earlier versions of a filing's row:** raw has every landing. The Clerk rewrites names and districts in place.
- **A Bioguide ID:** the source gives none.
- **Repairs:** misspelt names, sponsors and places, impossible dates, PDFs in the wrong folder.
- **Several places typed as one** (`Georgia, Armenia, Azerbaijan`): one row, without a country where they are in more than one.

## Reference figures

Of the lists landed on 2026-12-31. A later landing moves them; no check holds them.

| Figure | Value |
|---|---|
| Rows: `filings`, `destinations`, `index_entries` | 10,038, 11,316, 10,133 |
| Raw rows behind them | 10,173 of `yearly_index`, which is the sum of `row_count`; 10,004 of `search_results` |
| Filings in the files and the search, in the files alone, withdrawn | 10,004, 3, 31 |
| `filer_role` | `employee` 8,163, `member` 1,841, null 34 |
| Amendments | 389, two of them withdrawn; the search marks 387 |
| Filings with `trip_filing_no = 1` | 9,603 |
| Filings by `filing_year`, 2018 to 2026 | 2, 13, 362, 772, 1,592, 1,416, 2,114, 1,710, 2,057 |
| `destinations` from the search, from the files | 11,274, 42 |
| `destinations` without a `country` | 62 rows, 29 texts |
| Filings that name a place in the United States, Israel, the United Kingdom | 7,307, 667, 253 |
| Filings without a state | 47 |
| Most frequent `sponsor`, first filings | `Congressional Institute` 1,952, `Center Forward` 598 |
