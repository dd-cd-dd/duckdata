# Coverage and quality

What is in the data, what is missing, and what to check before counting. Counts are of the index of 2026-12-31, 1,992 filings. Figures on first pages are from the 1,992 PDFs, all held on 2027-01-01, sorted by comparing images. Which of them are the amendment cover sheet was then checked on small images of all, and is in the clean table; the rest is good for counts, not for a single filing.

## The window

- **The Senate shows about four years.** The Act has it keep a filing [no longer than four years](https://uscode.house.gov/us/usc/t2/s4727/) after receipt. The oldest in the index was received on 2023-01-02, so what came before is gone. Whether filings leave by the day or by the year will show early in 2027.
- **The lake keeps what it has seen,** from the index of 2026-12-31 on. The raw index is the Senate's at each landing; the clean table adds the landings up, with `in_index` false for what has gone.
- **Older filings:** none found with the Senate or with GPO. The National Archives' [web harvests](https://webharvest.gov/) of past Congresses may hold some (unverified).
- **Trips go back further:** 118 filings are of trips begun in 2021 and 2022; 88 of them open with the amendment cover sheet.

## By year

| Received in | Filings | Trips | Travellers | Offices | Pages, median |
|---|---:|---:|---:|---:|---:|
| 2023 | 578 | 503 | 405 | 97 | 17 |
| 2024 | 479 | 461 | 367 | 89 | 19 |
| 2025 | 324 | 319 | 276 | 90 | 20 |
| 2026 | 611 | 606 | 468 | 94 | 23 |

A trip counts where its first filing in the index was received ([what a trip is](names_and_joins.md#trips-and-groups)).

- **2023 is swollen by amendments,** [a quarter of it](#amendments). By trips, 2023 and 2026 are nearer.
- **2025 is low** in the index and by the Senate's own [page numbers](#the-page-stamps-count-what-is-missing), so it is not a gap in publication. Why fewer travelled is not stated anywhere we found.
- **Recess sets the months:** 464 filings are of trips begun in August, 290 in April, 24 in December.
- **Most trips are short:** by their dates, 791 filings are of three days, 369 of four, 234 of two and 149 of eight.
- **Every Senator in office on 2026-12-31 has filings but two,** Kevin Hern of Oklahoma and Darline Graham of South Carolina. The filings under `GRAHAM` are Lindsey Graham's.

The [Ethics Committee's yearly reports](https://www.ethics.senate.gov/news/annualreports/) count its letters on travel and gifts together, about 790 in [2023](https://www.ethics.senate.gov/wp-content/uploads/2026/07/0b4dcdb3-434e-42f7-9108-28d28dc3a92c-annual-report-for-2023.pdf), 776 in [2024](https://www.ethics.senate.gov/wp-content/uploads/2026/07/173ff81b-daae-47b9-af78-1f67c0dd82a9-annual-report-for-2024.pdf) and 822 in [2025](https://www.ethics.senate.gov/wp-content/uploads/2026/07/65d869b2-5c90-4c08-b49e-6689611da08d-annual-report-for-2025.pdf). They are no check on the filings: one letter can be about a gift, and an approved trip may not take place. No official count of the filings was found.

```sql
select year(date_received) as received, count(*) as filings, count(*) filter (trip_filing_no = 1) as trips,
    count(distinct (filer_last_name, filer_first_name)) as travellers,
    count(distinct coalesce(senator_bioguide_id, office_name)) as offices, median(page_count) as median_pages
from duckdata.data.senate.gift_travel.filings
group by received
order by received;
```

The clean table keeps what the Senate has dropped. Add `where in_index` for what it still lists.

## The page stamps count what is missing

Every page has a number in its header that runs through the year, by `reporting_year`, over all filings. Each filing takes as many numbers as it has pages, and one more. So the next filing's first number says whether anything was stamped in between. Read off all first pages:

| Year | Filings | Followed at once by the next | Gaps | Numbers missing |
|---|---:|---:|---:|---:|
| 2023 | 576 | 566 | 9 | 192 of 11,272 |
| 2024 | 481 | 462 | 18 | 556 of 11,170 |
| 2025 | 324 | 316 | 7 | 352 of 8,558 |
| 2026, to 2026-12-30 | 611 | 607 | 3 | 62 of 15,854 |
| All | 1,992 | 1,951 | 37 | 1,162 of 46,854 |

- **The index is nearly whole:** 97.5% of the numbers used are accounted for, 95.0% in 2024 and 99.6% in 2026.
- **What fills the gaps is unknown.** Their size is that of one filing or a few. A filing withdrawn, scanned twice or never put up would all look like this.
- **No number is used twice,** and the page counts of the index are right wherever the next filing follows at once.
- **The last numbers of a year** cannot be checked: nothing follows them.

Largest gaps: 132 numbers between the filings put up on 2025-04-15 and 2025-04-17; 78 on 2024-08-08; 68 between 2024-03-28 and 2024-04-01.

## Amendments

The index does not mark them. The clean table has `opens_with_amendment_cover`, seen on the first page of each of the 1,992 PDFs of 2026-12-31. It is null for a PDF put up since, until someone looks:

| Received in | Filings | Open with the amendment cover sheet | Of these without an earlier filing of the trip in the index |
|---|---:|---:|---:|
| 2023 | 578 | 148 | 79 |
| 2024 | 479 | 18 | 5 |
| 2025 | 324 | 3 | 1 |
| 2026 | 611 | 3 | 1 |
| All | 1,992 | 172 | 86 |

- **2023 is a year of repairs.** Many concern trips of 2022, whose first filing is no longer online, so an amendment of a few pages is all there is.
- **From 2024 on they are rare.** The portal's packages leave less to forget (inference).
- **Some amendments have no cover sheet:** 17 filings come later in a trip and open with a new RE-2 or RE-3.
- **Few pages is a hint, no proof.** Filings of 2 to 4 pages: 78 of 88 are cover sheets. A short one can also be [a first filing without its papers](https://giftrule-disclosure.senate.gov/media/2023/H8v5DZwEi0uFobiCypxg.pdf). The median amendment has 5 pages.
- **Of 99 trips with several filings** four have three, such as that of Senator Coons from 2023-04-10.

```sql
select trip_id, filer_last_name, filer_first_name, begin_travel_date, end_travel_date, trip_filing_no,
    opens_with_amendment_cover, date_received, page_count, pdf_url
from duckdata.data.senate.gift_travel.filings
where trip_filing_count > 1 or opens_with_amendment_cover
order by trip_id, trip_filing_no;
```

## Wrong dates

The Senate types the index from the forms. Seven trips last more than 14 days in it. In the PDFs, five do not:

| Filing | Index | First page of the PDF |
|---|---|---|
| [`2023/cnJe2ag5jUuXGGxt52lg`](https://giftrule-disclosure.senate.gov/media/2023/cnJe2ag5jUuXGGxt52lg.pdf) | 2022-09-10 to 2023-04-11 | 10 and 11 September 2022 |
| [`2023/TxvT4RckqxewEou9V4Kg`](https://giftrule-disclosure.senate.gov/media/2023/TxvT4RckqxewEou9V4Kg.pdf) | 2022-10-26 to 2023-05-28 | 26 to 28 October 2022 |
| [`2023/AymBN0vQ2Eipm9ZbZ5UCJQ`](https://giftrule-disclosure.senate.gov/media/2023/AymBN0vQ2Eipm9ZbZ5UCJQ.pdf) | 2023-05-19 to 2023-06-19 | 19 May 2023 |
| [`2024/yM9nL0wz6kA1bd46GZ0pw`](https://giftrule-disclosure.senate.gov/media/2024/yM9nL0wz6kA1bd46GZ0pw.pdf) | 2023-09-15 to 2023-10-17 | 15 to 17 September 2023 |
| [`2025/CcV90NE0SauY8XmjVJg`](https://giftrule-disclosure.senate.gov/media/2025/CcV90NE0SauY8XmjVJg.pdf) | 2025-05-24 to 2025-06-08 | 24 to 31 May 2025 |
| [`2024/SgWFZALR20ibT1rMP0kbQ`](https://giftrule-disclosure.senate.gov/media/2024/SgWFZALR20ibT1rMP0kbQ.pdf) | 2024-02-17 to 2024-03-03 | The same |
| [`2024/Pkh5fSBr0kqVnx0Q5kclA`](https://giftrule-disclosure.senate.gov/media/2024/Pkh5fSBr0kqVnx0Q5kclA.pdf) | 2024-08-12 to 2024-08-31 | The same |

- **Errors within a likely length do not show.** 16 trips have two pairs of dates in the index, each on another filing. Some travellers corrected them, some were typed wrongly. How common such errors are is unknown.
- **Medians are safe, means and maxima are not.**
- **No order is ever broken:** no trip ends before it begins or is received before it ends, so a check on order finds none of these.

## Late filings

A filing is due 30 days after the last day of travel, or on the next business day. Counted so, with federal holidays:

| Received in | Filings past the date | Less cover sheets and repeats of a trip | Share of first filings |
|---|---:|---:|---:|
| 2023 | 229 | 83 | 20% of 424 |
| 2024 | 92 | 76 | 17% of 456 |
| 2025 | 68 | 62 | 19% of 318 |
| 2026 | 120 | 115 | 19% of 605 |
| All | 509 | 336 | 19% of 1,803 |

- **Take the third column,** if any. It still has trips with a wrong end date, and amendments without a cover sheet whose first filing came before 2023.
- **102 of the 336 came more than 30 days past the date.**
- **Received is not always published:** the date is the Senate's, and two filings of 2023 were [put up in 2024](#publication).

The query takes 33 days for 30 and a weekend, and so finds fewer, 255, than the count by the calendar:

```sql
select year(date_received) as received, count(*) as trips,
    count(*) filter (date_received > end_travel_date + 33) as past_30_days_and_a_long_weekend
from duckdata.data.senate.gift_travel.filings
where trip_filing_no = 1 and opens_with_amendment_cover is distinct from true
group by received
order by received;
```

## Publication

- **Mostly at once:** by `transaction_date` 1,283 filings went up on the day of receipt, 505 the next day, 197 within a week.
- **Seven took longer,** 9 to 392 days. Two received in 2023 went up in 2024 and count there, with page numbers of 2024: [`2024/zmpZtGoeE2yoDL9QURoVg`](https://giftrule-disclosure.senate.gov/media/2024/zmpZtGoeE2yoDL9QURoVg.pdf), received 2023-03-28 and put up 2024-04-23, and [`2024/2r12dg4qJkSwrGEhi8EKUg`](https://giftrule-disclosure.senate.gov/media/2024/2r12dg4qJkSwrGEhi8EKUg.pdf), 149 days later. Neither has the office's hand stamp, and the first lacks the Senator's signature. Why is not stated.
- **So a year is never closed:** a filing can appear in the index with a `date_received` of long ago. Look for new `document_id`s, not for late dates.
- **The date in the page header** is `date_received` in every PDF looked at, as the two above show. It proves the date the Senate recorded, not a second witness.

## The PDFs

- **Complete:** all 1,992 PDFs of the index are held, each of another `sha256`, each with the number of pages the index says.
- **Images,** in letter format, 1,960 at 400 dots per inch. One has text, and that on 2 of its 24 pages: [`2023/KgTaIVKRp06skdkXdFxaew`](https://giftrule-disclosure.senate.gov/media/2023/KgTaIVKRp06skdkXdFxaew.pdf), the one file the Senate changed after putting it up.
- **Large:** the median is 37 MB, the largest 1,224 MB for 24 pages (`2026/IQ39ktA6cE2tH7OMaJNbQg`).
- **Some are photographs of paper,** grey and skewed ([one](https://giftrule-disclosure.senate.gov/media/2024/Lh60feHvo0akmNTul8ztA.pdf)). Stamps and signatures lie over printed text. OCR will lose some of both.

## What can be read without OCR

Nothing of a trip beyond the index. Measured over all PDFs held on 2027-01-01, by year received and kind:

| Received in | Kind | PDFs | With any text | With text on a form | Pages | With text |
|---|---|---:|---:|---:|---:|---:|
| 2023 | `employee` | 531 | 0 | 0 | 9,627 | 0 |
| 2023 | `member` | 47 | 1 | 0 | 928 | 2 |
| 2024 | `employee` | 457 | 0 | 0 | 9,590 | 0 |
| 2024 | `member` | 22 | 0 | 0 | 492 | 0 |
| 2025 | `employee` | 307 | 0 | 0 | 7,480 | 0 |
| 2025 | `member` | 17 | 0 | 0 | 402 | 0 |
| 2026 | `employee` | 590 | 0 | 0 | 14,552 | 0 |
| 2026 | `member` | 21 | 0 | 0 | 629 | 0 |
| All | | 1,992 | 1 | 0 | 43,700 | 2 |

- **The two pages are no forms:** page 11 of `2023/KgTaIVKRp06skdkXdFxaew` is the sponsor's invitation, page 18 a draft agenda. Their text is a scanner's, with errors such as `lune 20`. The RE-3 of that filing is an image like the others.
- **Nothing is hidden either.** In the files themselves no other page has a font, and no page a note or a form field; each is an image, on most with a mask over it. Three files have bookmarks, which are numbers of the page stamps. A second reader, `pdftotext`, finds text on the same two pages and no others.
- **So every `parse_status`** in [`trip_documents`](clean_tables.md#shape) is `unparsed_scan`. Should a build ever say otherwise, the Senate has begun to put up PDFs with text.

```sql
select year(f.date_received) as received, f.filer_role, t.parse_status, count(*) as pdfs,
    count(*) filter (len(t.text_page_nos) > 0) as with_any_text, sum(d.page_count) as pages,
    sum(len(t.text_page_nos)) as pages_with_text
from duckdata.data.senate.gift_travel.trip_documents as t
inner join duckdata.data.senate.gift_travel.filings as f on t.document_id = f.document_id
inner join duckdata.data.senate.gift_travel.documents as d on t.document_id = d.document_id
group by all
order by all;
```
