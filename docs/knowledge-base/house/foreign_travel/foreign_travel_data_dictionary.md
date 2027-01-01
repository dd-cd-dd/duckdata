# House Foreign Travel Reports: raw data dictionary

The five tables of `duckdata.raw.house.foreign_travel`, created by `incubator/V76__raw_house_foreign_travel.sql`. Values are as the sites sent them. Presence and counts are of the current landing, queried 2027-01-01. How they are fetched: [sourcing](../../../sourcing/house/FTR_foreign_travel_reports.md). Cleaned tables: [foreign_travel_clean_data_dictionary.md](foreign_travel_clean_data_dictionary.md).

## Tables

| Table | One row per | Key | Unit of a landing | Rows |
|---|---|---|---|---:|
| `searches` | Year and quarter the Clerk's form offers | `year`, `quarter` | The list | 132 |
| `search_results` | Day of reports the Clerk lists | `txt_href`; also `year`, `quarter`, `row_no` | The list | 473 |
| `record_sections` | Section or volume of the Congressional Record that a search found | `search`, `package_id`, `granule_id` | The list | 1,655 |
| `report_texts` | Text file of a day of reports, of either publisher | `filename` | `filename` | 972 listed |
| `documents` | Part of a PDF | `document_id`, `part_no` | `document_id` | 1,224 files listed, 1,223 to be had |

## Lineage columns

On every table, never null. Last in each.

| Field | Type | Semantics |
|---|---|---|
| `dd_effective_date` | date | `searches`: day of the response. Others: day of the Record. Three texts of the Clerk's hold the reports of another day than they are listed under: `1995q1feb09.txt` those of 1995-01-11, `1995q4dec13.txt` of 1995-05-17, `1997q2apr23.txt` of 1997-02-06. Of a day of the bound Record the day in its title, of a volume its last day |
| `dd_as_at_date` | timestamptz | `report_texts`, `documents`: the file's `Last-Modified`. Others: `Date` of the response. GPO's texts have 2020-04-07 to 2026-12-23: files made anew, not the time of printing |
| `dd_sourced_at` | timestamptz | Start of the run. The greatest per unit is the current landing |

## `searches`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | varchar | Always | Year of printing, `1994` to `2026` |
| `quarter` | varchar | Always | `q1` to `q4`, of printing, not of travel |
| `quarter_name` | varchar | Always | `First Quarter` to `Fourth Quarter` |
| `reports` | integer | Always | Days listed, not reports: 0 to 10, in all 473. 0 in 5 quarters |
| `message` | varchar | Always | `No reports meet your criteria.` where `reports` is 0, else `''` |

## `search_results`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `year` | varchar | Always | Year searched |
| `quarter` | varchar | Always | Quarter searched |
| `row_no` | integer | Always | Place in the list, 1 to 10 |
| `report_date` | varchar | Always | Day of the Record without its year, `February 10` |
| `pdf_href` | varchar | 468 of 473 | Path of the PDF. Null for `Not available`, the five days of 1994. `''` for an empty link, 2005-04-06 and 2008-09-22 |
| `txt_href` | varchar | Always | Path of the text, `foreign-reports/2025q1jan15.txt`. The column allows null |

## `record_sections`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `search` | varchar | Always | `daily`: the daily edition, 499 rows, 1994-02-10 to 2026-12-21. `bound`: the bound edition, 1,156 rows, 1959-01-29 to 1995-12-14 |
| `year` | varchar | Always | Year searched. Two rows of 1979-12-19 were found under 1980, so use `dd_effective_date` |
| `title` | varchar | Always | Heading. `daily`: `EXPENDITURE REPORTS CONCERNING OFFICIAL FOREIGN TRAVEL` on 459, `ADJOURNMENT` on 26, 14 of them of 1994 and 1995. `bound`: `House of Representatives: May 22, 1979` on 267, others are of the Senate, the index, the appendix, a whole day or a volume |
| `package_id` | varchar | Always | GPO's issue or volume: `CREC-2022-01-12`, `GPO-CRECB-1979-pt10` |
| `granule_id` | varchar | `daily` always; `bound` 834 of 1,156 | GPO's section: `CREC-2022-01-12-pt1-PgH75-5`. Null where the hit is the whole volume. The page after `Pg` is where it starts; one of House reports is `PgS40`, 1994-08-20 |
| `collection_code` | varchar | Always | `CREC`, or `GPO;CRECB` for the bound edition |
| `line1` | varchar | Always | Citation and title: `172 Cong. Rec. H1347  - EXPENDITURE REPORTS ...`. Of 1994 without a page |
| `line2` | varchar | Always | Name of the issue, for some a speaker, and its day. Of the bound edition the volume's last day, not that of the section |
| `url` | varchar | Always | Address at www.govinfo.gov of the text, or of the PDF for the bound edition |
| `pdf_file` | varchar | `daily` 489 of 499; `bound` always | Path of the PDF in the package. None for eight sections of 1994 and 1995, 2005-04-06 and 2026-01-22 |
| `pdf_size` | varchar | Always | Size in words, `218.5 KB`. `0.0 B` where `daily` has no PDF. On 489 rows of the bound edition it has a stray `D` and is the volume's: `D491.8 MB` |
| `html_file` | varchar | `daily` always; `bound` never | Path of the text in the package |
| `html_size` | varchar | `daily` always; `bound` never | Size in words |

## `report_texts`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `filename` | varchar | Always | GPO: `granule_id` and `.htm`, 499 files. The Clerk: the last part of `txt_href`, year, quarter and day of printing, `2026q4nov24.txt`, 473 files |
| `url` | varchar | Always | Address fetched |
| `media_type` | varchar | Always | `text/html` at GPO, `text/plain` at the Clerk |
| `encoding` | varchar | Always | `utf-8` for all of GPO's. `cp1252`, Windows-1252, for the Clerk's of 2012-12-11 |
| `bytes` | bigint | Always | Size as served. GPO: 3,023 to 348,672, in all 27.6 MB |
| `sha256` | varchar | Always | Of the bytes as served |
| `content` | varchar | Always | The file. GPO's is HTML around one `<pre>`, with `<SUP>` and entities in places; the Clerk's plain text. Encoded in `encoding`, it is the file byte for byte |

## `documents`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `document_id` | varchar | Always | File name. `CREC-....pdf`: a daily section, 489, or the whole issue of a day without one, 2 (`CREC-2005-04-06.pdf`, `CREC-2026-01-22.pdf`). `2026q4nov24.pdf`: the Clerk's, 465; a 466th, `2003q4nov10.pdf`, is served empty. `GPO-CRECB-....pdf`: the scan of a day of the House, 267 |
| `url` | varchar | Always | Address fetched |
| `media_type` | varchar | Always | `application/pdf` |
| `bytes` | bigint | Always | Size of the whole file, on each part. Daily sections: 129,836 to 389,695 |
| `sha256` | varchar | Always | Of the whole file, on each part |
| `part_no` | integer | Always | Place of the part, from 1 |
| `parts` | integer | Always | Parts of the file. 1 for every daily section; a scan has one per 4 MiB |
| `content` | blob | Always | Bytes of the part. Join them by `part_no` for the file as served |
