# Raw data dictionary: House financial disclosures

The six tables of `duckdata.raw.house.financial_disclosures`, declared in `incubator/V42__raw_house_financial_disclosures.sql`. No column is ever null: where the source has nothing the text is empty. Counts are of the landing of 2026-12-31. Which rows are current: [landings](../../../dev/ARCHITECTURE.md#landings).

## `yearly_index`

One row per line of a yearly index file. 42,343 rows of 19 files; the unit of a landing is a file. Every column but `row_no` and the lineage is the text of the file.

| Field | Type | Meaning | Presence |
|---|---|---|---|
| `filename` | varchar | The file, `2008FD.txt` to `2026FD.txt` | Always |
| `row_no` | bigint | Place of the line in the file, from 1, without the header | Always |
| `prefix` | varchar | Title as typed: `Hon.` 18,432, `HONORABLE` 4,059, `Mr.` 2,400, `Dr.`, `Ms.`, `Mrs.` | Empty on 16,333, mostly candidates |
| `last` | varchar | Last name; in capitals to 2012 and on 60% of 2013 | Always |
| `first` | varchar | First and middle names; sometimes a title too | Always |
| `suffix` | varchar | `Jr.`, `Jr`, `JR.`, `II`, `III`, `IV`, `Sr.` | Empty on 40,753 |
| `filing_type` | varchar | One of 13 letters: [filing types](filing_types.md) | Always |
| `state_dst` | varchar | State and district, `CA12`; `00` at large, delegate or unknown | Empty on 495, all `W`; eight in another form |
| `year` | varchar | Year of the file and of the PDF's folder: [what it means](coverage_and_gaps.md#what-year-means) | Always; equals the start of `filename` |
| `filing_date` | varchar | Date filed, `M/D/YYYY` without leading zeros; one is of 3013 | Empty on 711, 659 of them `W` |
| `doc_id` | varchar | The Clerk's number of the filing, 4, 7 or 8 digits: [by digit](identifiers_and_joins.md#filings) | Always; not unique |
| `dd_effective_date` | date | `filing_date`; if none or in the future, an upper bound: [rule](../../../sourcing/house/FD_financial_disclosure_reports.md#lineage-columns) | Always |
| `dd_as_at_date` | timestamptz | `Last-Modified` of the file's ZIP | Always |
| `dd_sourced_at` | timestamptz | Start of the scrape | Always |

## `member_search`

One row per result of the Clerk's search for Members and former Members, all fields blank. 24,544 rows; the unit is the table.

| Field | Type | Meaning | Presence |
|---|---|---|---|
| `row_no` | bigint | Place in the answer, from 1 | Always |
| `href` | varchar | Path of the PDF, `public_disc/ptr-pdfs/2016/20006168.pdf` | Always; 4 rows repeat |
| `name` | varchar | `Last, Prefix. First Suffix`, with a dot too many: `Sessions, Hon.. Pete` | Always |
| `office` | varchar | `TX32`, or `Former Member (PA07)`; some padded with spaces | Always |
| `filing_year` | varchar | Year, or two as `2012 - 2013`: [how it differs](coverage_and_gaps.md#what-year-means) | Always; one is 2102 |
| `filing` | varchar | The type in words: `FD Original`, `PTR Original`, `Extension` and ten more | Always |
| `dd_effective_date` | date | UTC day of the answer | Always |
| `dd_as_at_date` | timestamptz | `Date` of the answer | Always |
| `dd_sourced_at` | timestamptz | Start of the scrape | Always |

## `candidate_search`

The same for candidates. 18,232 rows; the unit is the table.

| Field | Type | Meaning | Presence |
|---|---|---|---|
| `row_no` | bigint | Place in the answer, from 1 | Always |
| `href` | varchar | Path of the PDF | Always; 15 rows repeat |
| `name` | varchar | `Johnson, Lacy` | Always |
| `office` | varchar | `Congressional Candidate (MN05)`; some padded with spaces | Always |
| `election_year` | varchar | Year of the election | `0` on 401; some mistyped, as 2089 |
| `filing` | varchar | The type in words: `Candidate/Misc`, `FEC Non-Filer`, `Withdrawal` and six more | Always |
| `dd_effective_date` | date | UTC day of the answer | Always |
| `dd_as_at_date` | timestamptz | `Date` of the answer | Always |
| `dd_sourced_at` | timestamptz | Start of the scrape | Always |

## `asset_type_codes`

The filing system's list of asset codes. 48 rows; the unit is the table.

| Field | Type | Meaning | Presence |
|---|---|---|---|
| `row_no` | bigint | Place in the list, from 1 | Always |
| `asset_code` | varchar | Two characters, `ST`; printed in brackets on e-filed PDFs | Always; unique |
| `asset_name` | varchar | `Stocks (including ADRs)`: [grouped](schedules_and_value_bands.md#asset-codes) | Always |
| `dd_effective_date` | date | UTC day of the answer | Always |
| `dd_as_at_date` | timestamptz | `Date` of the answer | Always |
| `dd_sourced_at` | timestamptz | Start of the scrape | Always |

## `documents`

The PDFs. One row per part of at most 4 MiB; the unit is a `document_id`. Count files with `part_no = 1`. A PDF not yet asked for is in neither this table nor the next.

| Field | Type | Meaning | Presence |
|---|---|---|---|
| `document_id` | varchar | Folder, year and number: `ptr-pdfs/2024/20024612` | Always |
| `url` | varchar | Address it was read from | Always |
| `media_type` | varchar | `application/pdf` | Always |
| `bytes` | bigint | Size of the whole file | Always |
| `sha256` | varchar | Hash of the whole file | Always |
| `part_no` | integer | Which part, from 1 | Always |
| `parts` | integer | How many parts the file has | Always |
| `content` | blob | The bytes of this part | Always |
| `dd_effective_date` | date | Filing date by the index, or the upper bound | Always |
| `dd_as_at_date` | timestamptz | `Last-Modified` of the PDF | Always |
| `dd_sourced_at` | timestamptz | Start of the scrape that landed this version | Always |

## `documents_missing`

PDFs the lists name and the Clerk does not have. One row when a PDF is first found missing, and another only if `documents` has landed a version of it since: not a log of requests. The unit is a `document_id`. A row stays after the PDF appears, so a filing lacks its PDF only where `documents` has no row for it.

| Field | Type | Meaning | Presence |
|---|---|---|---|
| `document_id` | varchar | As in `documents` | Always |
| `url` | varchar | Address asked for | Always |
| `status` | integer | `404` or `410` | Always |
| `dd_effective_date` | date | Filing date by the index, or the upper bound | Always |
| `dd_as_at_date` | timestamptz | When the Clerk gave that answer | Always |
| `dd_sourced_at` | timestamptz | Start of the scrape that first found it missing | Always |
