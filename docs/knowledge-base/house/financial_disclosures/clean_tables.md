# House financial disclosures: how the clean tables are derived

Why `duckdata.data.house.financial_disclosures` has its shape, the rules that turn raw into it, how to query it safely, what a build checks and what a person does when it refuses. Every column is in the [clean data dictionary](financial_disclosures_clean_data_dictionary.md). The DDL and comments are [V43](../../../../incubator/V43__data_house_financial_disclosures.sql), the build is [`dd_clean/house/financial_disclosures`](../../../../packages/dd_clean/src/dd_clean/house/financial_disclosures/), the raw tables and the source are in the [sourcing file](../../../sourcing/house/FD_financial_disclosure_reports.md). Counts are of the lists read on 2026-12-31. On a local `duckdata.open_lake()` connection, swap the prefix `duckdata` for `lake`.

## Shape

| Table | Question |
|---|---|
| **`filings`** | **Who filed what, and when? Start here** |
| `documents` | Is its PDF held, how long is it, and has it text? |
| `pages` | What does it say? |
| `asset_types` | What does `[ST]` after an asset stand for? |

The Clerk lists the filings three times: an index file per year, a search for Members and a search for candidates. None has all of them, so `filings` unites the three and says how often each names a filing.

| Named by | Filings |
|---|---:|
| Index and member search | 23,557 |
| Index and candidate search | 18,210 |
| Index only: 521 withdrawals, 23 extensions, 8 FEC non-filers, 3 candidate reports, 2 gift waivers | 557 |
| Member search only: 975 PTRs of 2012 and 2013, 8 old amendments | 983 |
| Candidate search only: 3 PTRs, 4 old amendments | 7 |
| **All** | **43,314** |

A filing has one PDF, so the address of the PDF is the key of all three tables: `document_id`.

## Rules from raw

| Rule | Why |
|---|---|
| `document_id` of an index row is `ptr-pdfs/<year>/<doc_id>` for type `P`, else `financial-pdfs/<year>/<doc_id>`; that of a search row is in its link | `doc_id` alone is not a key: `9110829` is in six years. Built so, the index and the searches meet on 41,767 filings |
| Rows that repeat whole become one, counted in `index_rows`, `member_search_rows` and `candidate_search_rows` | The index repeats 19 rows, the searches 4 and 15. The three columns add up to the rows in raw |
| Name, seat and type come from the index; where only a search names the filing, from the search | The index has the name in parts. On all 41,767 filings that both name, the two agree today |
| `search_name` and `search_office` are kept beside them | The index is made once a day and the searches answer live, so they can differ for a day |
| A label of the search and a letter of the index stand for each other | They pair one to one on all 41,767, so a filing that has one gets the other. `PTR Amendment` is on no index row: it gets the `P` of its folder |
| `is_amendment` is null on PTRs from folder year 2014 | From then on the searches call every PTR an original. Some do amend an earlier one, and only the PDF says so |
| Runs of spaces become one, outer ones go, and an empty text is null | The searches pad some seats and prefixes: `(CA48      )`. Nothing else in a text is changed |
| `KS/01` becomes `KS01` in `state_district` | One filing has it so. `search_office` keeps it |
| Mistyped years, dates and districts stay | `folder_year` `2103`, `filing_date` 3013-06-14, `election_year` `2924`, district 68 of Oklahoma: the right value would be a guess |
| `dd_effective_date` of a filing without a date is the earliest of 31 December of its folder's year, the day of the list and the day its PDF was last changed | An upper bound. [ptr-pdfs/2013/2001355](https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2013/2001355.pdf) was last changed on 2013-03-20. `documents` and `pages` take the day from `filings` |

## Querying the tables

- **Take the year from `filing_date`, not from `folder_year`.** An annual report from 2014 on is filed under the year it covers and handed in the year after.
- **Count undated filings too.** 1,701 have no `filing_date`, among them every PTR of 2012 and all but 8 of folder year 2013. Of the 8,525 PTRs with a date, 8,312 were filed in their `folder_year`.
- **Bound a date from above.** One filing is dated 3013.
- **Compare names with `ilike`.** Up to 2012 all are in capitals, and a person's name is typed in several ways. The Clerk gives no id of a person: use the name with `state_district`, and expect the district to change.
- **Do not add up PTRs as if each were new trades.** An amendment repeats the trades it corrects.
- **Left join `documents`.** `pdf_status` says why a filing has no row there.

How many PTRs were filed in a year? The index lacks those of the first two.

```sql
select
    coalesce(year(filing_date), folder_year) as filed,
    count(*) as ptrs,
    count(*) filter (where index_rows = 0) as only_in_search
from duckdata.data.house.financial_disclosures.filings
where filing_type_code = 'P'
group by filed
order by filed
limit 4;
```

| filed | ptrs | only_in_search |
|---:|---:|---:|
| 2012 | 198 | 198 |
| 2013 | 780 | 780 |
| 2014 | 675 | 0 |
| 2015 | 731 | 0 |

Which filings name a company? Only those made online can be searched: a scan has pages without text.

```sql
select f.filing_date, f.filer_name, f.state_district, count(*) as pages, any_value(f.pdf_url) as pdf_url
from duckdata.data.house.financial_disclosures.pages as p
inner join duckdata.data.house.financial_disclosures.filings as f on p.document_id = f.document_id
where p.page_text ilike '%nvidia%' and f.filing_date < '2027-01-01'
group by f.document_id, f.filing_date, f.filer_name, f.state_district
order by f.filing_date desc
limit 3;
```

How much of a year can be read?

```sql
select f.pdf_status, d.text_status, count(*) as filings, sum(d.page_count) as pages
from duckdata.data.house.financial_disclosures.filings as f
left join duckdata.data.house.financial_disclosures.documents as d on f.document_id = d.document_id
where f.filing_type_code = 'P' and f.folder_year = 2026
group by f.pdf_status, d.text_status;
```

Of the 539, 466 have text (1,338 pages) and 73 are scans (490 pages).

## How it is written

```sh
just build house financial_disclosures
```

A build first reads the PDFs that are new in raw or replaced there, then builds `filings` and `asset_types` anew from one lake snapshot and replaces the two together. Last, it gives `documents` and `pages` the `dd_effective_date` of their filing where theirs differs. With no new PDF it takes 4 seconds. It can run while a crawl is landing PDFs: a PDF not yet asked for is `not_fetched`, and a later build takes it up. A build that is stopped goes on where it was.

A filing that the Clerk takes off all three lists leaves `filings` with the next build, while its PDF stays in `documents` and `pages`. Raw keeps every version of the lists.

## What a person does when a check refuses

The command logs the check with the first rows that fail it and exits 1. `filings` and `asset_types` keep their rows; PDFs already read stay read.

| Message | Refuses | What to do |
|---|---|---|
| `holds nothing: just scrape ...` | A list that has never landed | Run the command it gives |
| `parts_whole` | A PDF in raw with a part missing or twice | Look at the landing in raw: it is broken |
| `unique_key` | A filing that one list names twice in different words | Read the rows in raw. Decide which holds, in `_filings.py` |
| `one_search` | A filing in both searches | As above |
| `types_known` | A letter or label of a filing that is new, or a pair of them that is | Find out what it is, and add it to `FILING_TYPES` |
| `offices_known` | A state, a form of a seat, or words before a seat that are new | Add it to `STATES`, `SEAT` or `ROLES` |
| `names_parsed` | A name that only a search has and that does not come apart, or a rule for names that no longer gives the parts the index has | Add the new prefix or suffix to `NAME`. A name with two commas needs a decision |
| `years_read` | A "Filing Year" that is not a year or two | Read the row in raw |
| `rows_reconcile` | Counts that do not add up to the rows of a list | An error in the build |
| A conversion error | A date or an election year in another form | Read the row in raw |

One finding is logged as a warning and refuses nothing: filings whose name or seat differs between a search and the index. Today there is none.

## Deliberately left out

- **`row_no`**, the place of a row in its list, and **`filename`**, which is `folder_year` and `FD.txt`.
- **The padding** of names and offices in the searches: 12,038 offices have it, for a reason the Clerk does not give.
- **`content`**: the bytes of the PDFs stay in raw, in parts of at most 4 MiB.
- **The filing that an amendment amends.** The lists do not say. Filings of the same person and `folder_year` are the place to look.
- **An id of a person.** The source has none, and a match by name would be a guess.
- **OCR.** A scan has `text_status` `none`.

## Reference figures

A later landing moves them; no check holds them.

| Figure | Value |
|---|---|
| `filings` | 43,314 |
| Sum of `index_rows`, `member_search_rows`, `candidate_search_rows` | 42,343, 24,544, 18,232 |
| Filings by letter | [data dictionary](financial_disclosures_clean_data_dictionary.md#filing-types) |
| Filings without a `filing_date`; those of them in the index | 1,701; 711 |
| `is_amendment` true, null | 3,830, 8,517 |
| Distinct `doc_id` | 43,309 |
| `asset_types` | 48 |
| `ptr-pdfs/2026`: `documents`, `pages` | 539, 1,828 |
