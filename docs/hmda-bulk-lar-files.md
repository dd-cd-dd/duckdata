# HMDA bulk loan-level (LAR) files on files.ffiec.cfpb.gov

Observed 2026-11-09 by four probes (curl HEAD and Range GETs, python `zipfile` over an HTTP-Range file object, raw
inflate of 64 KiB-16 MB heads) and re-verified by a fifth (`hmda-probe-refute/`: `heads.tsv` for every pattern URL
2017-2026, `cd.tsv` central directories, 4 MiB heads of 17 LAR zips). **No LAR file was downloaded whole by the
probes** (TS, panel and MSA/MD zips were, they are < 330 KB); since then `dd-scrape hmda fetch` has read the whole 2025
snapshot LAR once (`hmda-extraction-plan.md` §8), and the whole-file facts below say so. Samples and scripts are in the session scratchpad
(`hmda-probe-site/`, `hmda-probe-api/`, `hmda-probe-schema/`, `hmda-probe-transfer/`, `hmda-probe-refute/`). Program background:
`hmda-program.md`. How `dd_scrape` uses this: `hmda-extraction-plan.md`.

## Headline

- **Anonymous HTTPS, no account.** `https://files.ffiec.cfpb.gov` is Akamai NetStorage (`server: AkamaiNetStorage`,
  `akamai-grn`) in front of S3. Plain `http://` is a `HTTP/1.1 404`, not a redirect: HTTPS only.
- **No index, no listing.** `/`, `/?list-type=2&prefix=...`, `/static-data/`, `/static-data/snapshot/` and
  `/static-data/snapshot/2024/` are all the 52,452-byte HTML 404 page. The legacy S3 paths
  (`https://s3.amazonaws.com/cfpb-hmda-public/prod/...`, `https://cfpb-hmda-public.s3.amazonaws.com/?prefix=prod/`)
  are `403 AccessDenied`, objects and ListBucket alike. The URL list exists only inside the site's JS (the lazy chunk
  `https://ffiec.cfpb.gov/assets/index-DuXocMOj.js` today; hashed names change every deploy) and in the frontend repo
  (`src/data-publication/constants/{snapshot-dataset.jsx,dynamic-dataset.js,one-year-datasets.jsx,three-year-datasets.jsx}`).
  The year lists (not URLs) are in `https://raw.githubusercontent.com/cfpb/hmda-frontend/master/src/common/constants/prod-config.json`
  (`dataPublicationYears`). **A scraper builds URLs from the patterns below and probes them with HEAD.**
- **One real deflate member per LAR zip, >4 GiB, about 7x compression**: each LAR zip (0.6-1.5 GB) inflates to
  4.3-10.2 GB. (The 2023 and 2024 one-year LAR zips also carry a `__MACOSX/._` entry.)

## URL patterns (B = `https://files.ffiec.cfpb.gov`, Y = year)

| Product | LAR | TS | Others | Years that return 200 |
|---|---|---|---|---|
| Snapshot | `B/static-data/snapshot/Y/Y_public_lar_pipe.zip` (also `_csv.zip`) | `Y_public_ts_pipe.zip` | `Y_public_panel_pipe.zip` (2018-2023 only), `Y_public_msamd_pipe.zip` | 2018-2025 (2026: 404) |
| Dynamic | `B/dynamic-data/Y/Y_lar.zip` (pipe only) | `Y_ts.zip` | none | 2018-2025 (2026: 404) |
| One Year | `B/static-data/one-year/Y/Y_public_lar_one_year_pipe.zip` (also `_csv`) | `..._ts_one_year_pipe.zip` | panel, msamd alike | 2019-2024 (2018: 404) |
| Three Year | `B/static-data/three-year/Y/Y_public_lar_three_year_pipe.zip` (also `_csv`) | `..._ts_three_year_pipe.zip` | panel, msamd alike | 2017-2022 |
| 2017 (old schema) | snapshot `B/static-data/snapshot/2017/2017_public_lar_txt.zip` (155,879,180 B) and `_csv.zip` (155,879,359 B), TS `2017_public_ts_{txt,csv}.zip` (`_pipe.zip` is 404); three-year 2017 is above (47 columns, header); dynamic `B/dynamic-data/2017/dynamic_lar_ultimate_2017.txt` (**uncompressed**, 1,672,846,764 B, `text/plain`: never GET it casually) | | `arid2017tolei/arid2017_to_lei_xref_{csv,psv}.zip` | |
| Historic 2007-2017 | `https://files.consumerfinance.gov/hmda-historic-loan-data/hmda_Y_nationwide_all-records_{codes,labels}.zip` (CSV inside; 2016 codes 384,109,860 B, 2017 codes 182,021,055 B, 2007 labels 1,721,104,361 B) | | | not probed beyond HEAD |

Every 2018+ national LAR and TS file (all four products, pipe and CSV) starts with a header row, as does three-year
2017; the 2017 snapshot LAR (`_txt`) does not. Modified LAR offers a no-header variant. A year that is not published is a **404 with `content-type: text/html`, `content-length:
52452`, `etag: "00856cd708f643dd26c0a873abb803cf:1761696059.57402"`, `last-modified: Wed, 29 Oct 2025 00:00:59
GMT`**, so check the status: the 404 has a Last-Modified and an ETag of its own.

## Response headers

`curl -sI https://files.ffiec.cfpb.gov/static-data/snapshot/2024/2024_public_lar_pipe.zip`:

```
HTTP/2 200
last-modified: Fri, 21 Nov 2025 18:27:51 GMT
etag: "134fd39b48d50f15f2e990acb5fba2f8-26"
accept-ranges: bytes
content-length: 664202848
content-type: application/zip
cache-control: max-age=0, no-cache, no-store
pragma: no-cache
```

plus `expires`, `date`, `alt-svc: h3=":443"; ma=93600`, `akamai-grn`, `server-timing`. On a GET, `server-timing:
cdn-cache; desc=MISS` and an origin time of ~50-300 ms: the CDN does not cache, every request goes to the origin.

| Behaviour | Observed |
|---|---|
| Redirects | None on HTTPS |
| `Content-Encoding` | Never, even with `Accept-Encoding: gzip, deflate, br`: the wire bytes are the zip |
| `Content-Type` | `application/zip` or `application/octet-stream` (every dynamic zip; snapshot 2021 LAR pipe and csv and TS, 2020 TS; one-year 2019 and 2020 LAR and TS; three-year 2018 LAR and TS); 2017 dynamic `.txt` is `text/plain`. **Do not validate on it** |
| ETag | LAR zips: S3 multipart (`"<md5>-N"`, e.g. `-26`, `-88`, `-141`), **not** an MD5 of the file. Static TS/panel/msamd zips: plain 32-hex (`"14ebf20dda22ad0537d02b6df9cd2849"`), presumably the MD5 (unverified); dynamic TS 2022-2025 are single-part multipart (`"b01d2238203bc1577d68e79ebe5a2d62-1"`). An opaque version token only |
| HEAD | Full headers, as above. 15 back-to-back HEADs: all 200, 0.22-0.27 s each; ~130 sequential HEADs in the re-check: no 429, no rate-limit headers |
| Range | `-r 0-65535` -> 206 `content-range: bytes 0-65535/664202848`; suffix `-r -65536` -> 206; multi-range -> 206 `multipart/byteranges` |
| Range past the end | `-r 900000000-900000010` on an 877,720,977 B file -> **404**, not 416 |
| `If-Range` | Correct ETag -> 206; correct Last-Modified -> 206; wrong (`"deadbeef"`) -> 200 full body |
| `If-Modified-Since` | Equal to Last-Modified -> **304** (HEAD and GET); older -> 200 |
| `If-None-Match` | **Ignored**: HEAD 200, GET 200 with the full body (one probe paid ~664 MB to learn this; re-checked on the 196,516 B 2024 TS). Never send it expecting a 304 |
| Throughput | Range GETs of 33,554,432 B: 2.10 s and 1.51 s (~16-22 MB/s); the whole 737,088,066 B 2025 snapshot LAR zip: ~22 s including spool and rewrap (~34 MB/s). A 0.9 GB zip is well under a minute |

## Sizes (HEAD `Content-Length`; uncompressed from the zip central directory)

| Year | Snapshot pipe zip | Snapshot member | Dynamic `Y_lar.zip` | Dynamic member | Snapshot TS pipe zip |
|---|---:|---:|---:|---:|---:|
| 2018 | 823,082,071 | 5,856,369,323 | 827,899,219 | 5,879,041,667 | 228,057 |
| 2019 | 980,114,891 | 6,816,270,981 | 984,719,992 | 6,836,468,943 | 221,008 |
| 2020 | 1,460,438,304 | 10,029,803,062 | 1,430,986,169 | 9,713,564,918 | 180,684 |
| 2021 | 1,517,953,624 | 10,206,391,218 | 1,494,433,967 | 9,958,236,319 | 175,129 |
| 2022 | 877,720,977 | 6,058,473,013 | 892,151,968 | 6,087,441,305 | 180,210 |
| 2023 | 624,508,204 | 4,339,556,230 | 632,153,124 | 4,384,409,635 | 205,152 |
| 2024 | 664,202,848 | 4,625,405,352 | 665,456,275 | 4,637,566,626 | 196,516 |
| 2025 | 737,088,066 | 5,114,449,258 | 736,805,708 | 5,120,347,687 | 191,539 |
| **2018-2025** | **7,685,108,985** | **53,046,718,437** | **7,664,606,422** | **52,617,077,100** | 1,578,295 |

- Expected LAR rows = TS `sum(lar_count)` (all 16 TS files downloaded and summed). Snapshot: 2018 15,120,213; 2019
  17,545,457; 2020 25,551,868; 2021 26,124,552; 2022 16,080,210; 2023 11,483,889; 2024 12,229,298; 2025 13,543,606
  (**137,679,093**). Dynamic: 2018 15,139,059; 2019 17,573,963; 2020 25,699,043; 2021 26,269,980; 2022 16,125,975;
  2023 11,588,020; 2024 12,260,661; 2025 13,558,724. Equal to the LAR row count for the 2025 snapshot (13,543,606,
  the one whole LAR file read, 2026-11-09); unverified for the others.
- `_csv.zip` sizes are within ~0.1% of pipe (2018 csv 823,719,647; 2023 csv 624,535,331; 2024 csv 664,242,987).
- Other LAR zips seen: one-year 2022 890,351,920 (member 6,076,750,324), one-year 2024 666,439,564, three-year 2022
  892,692,397, three-year 2018 827,994,867 (member 5,878,429,835), three-year 2017 605,384,394.
- Panel pipe zips 221,263-319,974 B (2018-2023); MSA/MD 5,460-9,907 B. Dynamic 2025 TS 191,956 B.
- Last-Modified and ETag per file: `hmda-program.md` ("Observed update behaviour") and the raw dumps
  `hmda-probe-site/snapshot_heads.tsv` / `other_heads.tsv`. Snapshot ETags: 2018 `"e0219ba66a961555cd7eb2ce877f971a-32"`,
  2019 `"ee2d591a369795754e71a5abce737c79-38"`, 2020 `"bdea1cd6c0248fcb4c880280f22752e7-56"`, 2021
  `"bce08b0762dc8f1ad810e83f0741c806-58"`, 2022 `"34ed2b91f12174c973708a2a20973010-34"`, 2023
  `"97f97cfe8345a9541820db2813d27b34-24"`, 2024 `"134fd39b48d50f15f2e990acb5fba2f8-26"`, 2025
  `"9997b12f923264c5948029e09c7b459a-88"`. Dynamic 2018 `"ddc7c81d4f408d912c8e9d4043ee2bba-99"`, 2024
  `"610a3f617517da76fd971203993083c8-127"`, 2025 `"71928ea51cbb7fbafa686b06951109d8-141"` (2026-11-08 build; changes weekly).

## Zip layout

| Property | Observed |
|---|---|
| Members | One real member, deflate (method 8), at offset 0. Snapshot and dynamic LAR zips have nothing else. Others carry junk: 2018 snapshot TS and panel `['2018_public_ts_pipe.txt', '__MACOSX/', '__MACOSX/._2018_public_ts_pipe.txt']`, 2019 msamd likewise; 2022/2023 panel, 2021-2025 msamd and the **2023 and 2024 one-year LAR zips** have a `__MACOSX/._...` (163-219 B) entry |
| ZIP64 | Every 2018+ LAR member is > 4 GiB, so the central directory carries ZIP64 sizes. The local header varies: 2018/2019 snapshot have sizes `0xFFFFFFFF` with the real ones in a zip64 extra; 2022/2023 `0xFFFFFFFF` with a zeroed zip64 extra; 2024/2025 zero sizes and an empty zip64 extra; 2020/2021 snapshot and every dynamic zip have version 20, zero sizes and **no extra at all**. 2017 snapshot (1.79 GB member) and three-year 2017 (2.99 GB) are not ZIP64 |
| GP flags | Pipe snapshot 2018 `0x0` (ver 45); 2019 `0x0`; 2020/2021 `0x808` (data descriptor + UTF-8 name); 2022-2025 `0x8`; dynamic `0x808`; 2017 `0x2`. The `_csv` twin can differ (2018 csv is `0x8`). With bit 3 set the local header has no CRC or sizes: read them from the central directory (or the data descriptor after the stream) |
| Member names (do not derive them) | Snapshot pipe `Y_public_lar_pipe.txt`, but **2020 `2020_lar_pipe.txt`, 2021 `2021_public_lar_psv.txt`**; snapshot csv `Y_public_lar_csv.csv` but 2020 `2020_lar_csv.csv`, 2021 `2021_public_lar.csv`; dynamic `Y_lar.txt` / `Y_ts.txt`; TS `Y_public_ts_pipe.txt`, 2020 `2020_ts_pipe.txt`, 2021 `2021_ts.txt`; one-year `Y_public_lar_one_year_pipe.txt` but 2019/2020 `Y_public_lar_one_year_psv.txt`; three-year `Y_public_lar_three_year_pipe.txt` but 2018 `2018_public__lar_three_year_psv.txt` (double underscore), 2017 `2017_public_lar_three_year.txt`; 2017 snapshot `2017_public_lar.txt` / `.csv` |
| Member timestamps | Original build times, not the upload: snapshot 2018 2019-08-22, 2024 2025-08-11, 2022 2023-05-10 03:50:38; dynamic 2022 2026-04-30 11:59:56, dynamic 2023/2024/2025 2026-11-08 05:00/06:00/07:00; dynamic 2018 built 2022-01-02 |
| CRC | Present in the central directory (e.g. snapshot 2022 `0x59b4bef5`). `dd_scrape.hmda` copies it into the gzip trailer it writes, and polars checks it when it inflates the `.gz` |
| Streaming | Verified: parse the 30-byte local header, skip name + extra (2022 snapshot: data at byte 30+24+52 = 106), feed `zlib.decompressobj(-15)`; 64 KiB of compressed input gave 483,922 B and 1,299 complete lines. Possible, but the extraction plan spools the zip, reads the central directory with `zipfile`, and copies the member's raw deflate stream into a gzip wrapper without inflating it (the same local-header skip; the `.gz` is the zip less 224 B for the 2025 snapshot LAR) |

**Selecting the member:** the single `ZipInfo` that is not a directory and whose name does not start with
`__MACOSX/`. Anything else (0 or 2+ such members) is an error.

## Text format (2018+)

| Property | Observed |
|---|---|
| Delimiter | `\|` (pipe file); the `_csv` variant is a comma copy with the same columns and values. No embedded pipes seen |
| Header | Yes, every file. Trust the file header, not the docs: doc anchors use hyphens (`derived_msa-md`, `aus-1`, `open-end_line_of_credit`), files use underscores |
| Encoding | UTF-8, no BOM. TS contains U+FFFD in source data (`Cr\xef\xbf\xbddito`) and literal backslashes (`A\C Aibonite\xc3\xb1a`): valid UTF-8, read strictly (`encoding="utf8"`, not lossy) |
| Line endings | LF only (0 CR bytes), trailing newline present |
| Width | Exactly 99 fields on every LAR row: 0 bad rows in 298,444 (2023 snapshot), 216,230 (2018 snapshot), 231,622 (2025 dynamic) sampled rows, and in all 13,543,606 rows of the whole 2025 snapshot (the sink's line pass refuses any other) |
| Quoting | Essentially none. Exceptions: the **2018 and 2019 snapshot LAR** write `""` as the whole value of `discount_points` (2018: 31,282 of 216k rows; 2019: 26,242 of 76k) and `lender_credits` (25,981; 20,942), where every other sampled file (incl. 2018/2019 dynamic, one-year and three-year) writes an empty field; with polars' default `quote_char='"'` it reads as `""` -> empty string (wanted; `quote_char=None` would keep the 2 characters). Panel 2020-2023 writes `""` for empty names/ids; MSA/MD 2023 has `99999\|""\|""`. 2021 TS has one RFC-quoted name, `"Home Financing Center, Inc."` |
| Numbers | Not canonical and not consistent between products or years: the **2020 snapshot writes `loan_amount` as `275000.0`** (71,987 of 71,995 sampled rows; every other sampled file writes integers such as `235000`), and 2020/2021 snapshot write `tract_to_msa_income_percentage` and some money/CLTV values as `90.0`; dynamic 2025 has trailing zeros (`10.50000`, `-6.990000`, `8623.7000`) and long decimals (CLTV `80.643036622583`); snapshot 2023 is trimmed; 2018 has float noise (`36.2800000000000011`, `9.9999999999989E-4`) and one CLTV `1.4E8`. **Keep as text in raw** |
| Bytes per row | 372-398 B in 4 MiB heads of 17 files (2022 snapshot first 64 KiB: 483,922 B / 1,299 lines = 372.4). Member bytes / TS `sum(lar_count)` gives 376.8-392.5 per snapshot year. For row counts use the TS sum, not a byte estimate |

### Header drift

The 99-name header is byte-identical (md5 of the header line `9ff21ad929e77eff917d560c7becce88`) in snapshot
2019-2025, dynamic 2018-2025, three-year 2018 and 2022 and one-year 2019 and 2024 (md5 includes the trailing `\n`).
**The only deviation is the 2018 snapshot** (md5 `7d4d025e977167916d2ae6b59b2043fb`): column 23 is
`loan_to_value_ratio` instead of `combined_loan_to_value_ratio`. The 2018 dynamic and three-year files use
`combined_loan_to_value_ratio` for the same field. The live schema page says `combined_loan_to_value_ratio`; the
schema markdown in `cfpb/hmda-documentation` (`markdown/{2018,2019,2020}/public-lar-schema.md`) still says
`loan_to_value_ratio` and types `loan_amount` Alphanumeric.

## LAR columns (99, file order)

Doc types / max lengths from the live public LAR schema page (Num = Numeric, Alnum = Alphanumeric; a blank length
is blank on the page). Max lengths are not limits the data respects (`purchaser_type` is Numeric(1) but holds `71`,
`72`). Values are what ~878k sampled rows (4 MiB heads of the 2018-2025 snapshots and 2018/2023/2025 dynamic)
showed. Every column is read as text in raw (see the extraction plan for the one LAR exception, `activity_year`;
the TS's `lar_count` is the other).

| # | Column | Doc type | Values / sentinels observed |
|---:|---|---|---|
| 1 | `activity_year` | Numeric(4) | the year |
| 2 | `lei` | Alnum(20) | filer LEI |
| 3 | `derived_msa_md` | Alnum(5) | `99999` = not in an MSA; also `0` (2018-2022 samples, up to 2,807 of 78k rows) |
| 4 | `state_code` | Alnum(2) | ~55 values incl. DC, PR, VI, GU; `NA` |
| 5 | `county_code` | Alnum(5) | 5-digit FIPS with leading zeros (`06071`); `NA` |
| 6 | `census_tract` | Alnum(11) | leading zeros; `NA` (the whole 2025 snapshot also has 4 `na`/`Na`) |
| 7 | `conforming_loan_limit` | Alnum(2) | `C`, `NC`, `U`, `NA` |
| 8 | `derived_loan_product_type` | Alnum(29) | `{Conventional\|FHA\|VA\|FSA/RHS}:{First Lien\|Subordinate Lien}` |
| 9 | `derived_dwelling_category` | Alnum(38) | `Single Family (1-4 Units):Site-Built`, `...:Manufactured`, `Multifamily:Site-Built`, `Multifamily:Manufactured` (docs say `(5+ Units)`; data has no suffix) |
| 10 | `derived_ethnicity` | Alnum(23) | Hispanic or Latino, Not Hispanic or Latino, Joint, Ethnicity Not Available, Free Form Text Only |
| 11 | `derived_race` | Alnum(41) | American Indian or Alaska Native, Asian, Black or African American, Native Hawaiian or Other Pacific Islander, White, 2 or more minority races, Joint, Free Form Text Only, Race Not Available |
| 12 | `derived_sex` | Alnum(17) | Male, Female, Joint, Sex Not Available |
| 13 | `action_taken` | Num(1) | 1-8 |
| 14 | `purchaser_type` | Num(1) | 0-6, 71, 72, 8, 9 |
| 15 | `preapproval` | Num(1) | 1, 2 |
| 16 | `loan_type` | Num(1) | 1-4 |
| 17 | `loan_purpose` | Num(2) | 1, 2, 31, 32, 4, 5 |
| 18 | `lien_status` | Num(1) | 1, 2 |
| 19 | `reverse_mortgage` | Num(4) | 1, 2, 1111 |
| 20 | `open_end_line_of_credit` | Num(4) | 1, 2, 1111 |
| 21 | `business_or_commercial_purpose` | Num(4) | 1, 2, 1111 |
| 22 | `loan_amount` | Integer | midpoint of a $10k bucket (x5000); up to 2,000,005,000 seen (2022 snapshot); **`275000.0` form in the 2020 snapshot** |
| 23 | `combined_loan_to_value_ratio` (2018 snapshot: `loan_to_value_ratio`) | Alnum | decimal, `NA`, `Exempt`; `78.81999999`, `1.4E8` |
| 24 | `interest_rate` | Alnum | decimal, `NA`, `Exempt` |
| 25 | `rate_spread` | Alnum | decimal (can be negative), `NA`, `Exempt`; `-0.0279999999999996` |
| 26 | `hoepa_status` | Num(1) | 1, 2, 3 |
| 27 | `total_loan_costs` | Alnum | $ decimal, `NA`, `Exempt` |
| 28 | `total_points_and_fees` | Alnum | as 27 |
| 29 | `origination_charges` | Alnum | as 27 |
| 30 | `discount_points` | Alnum | $ decimal, `NA`, `Exempt`, **and empty** (a third state; `""` in 2018 snapshot) |
| 31 | `lender_credits` | Alnum | as 30 |
| 32 | `loan_term` | Alnum | months, `NA`, `Exempt` |
| 33 | `prepayment_penalty_term` | Alnum | months, `NA`, `Exempt` |
| 34 | `intro_rate_period` | Alnum | months, `NA`, `Exempt` |
| 35 | `negative_amortization` | Num(4) | 1, 2, 1111 |
| 36 | `interest_only_payment` | Num(4) | 1, 2, 1111 |
| 37 | `balloon_payment` | Num(4) | 1, 2, 1111 |
| 38 | `other_nonamortizing_features` | Num(4) | 1, 2, 1111 |
| 39 | `property_value` | Alnum | midpoint $ (x5000), `NA`, `Exempt` |
| 40 | `construction_method` | Num(1) | 1, 2 |
| 41 | `occupancy_type` | Num(1) | 1, 2, 3 |
| 42 | `manufactured_home_secured_property_type` | Num(4) | 1, 2, 3, 1111 |
| 43 | `manufactured_home_land_property_interest` | Num(4) | 1-5, 1111 |
| 44 | `total_units` | Alnum(7) | `1`-`4`, `5-24`, `25-49`, `50-99`, `100-149`, `>149` |
| 45 | `multifamily_affordable_units` | Alnum(6) | percent integer, `NA`, `Exempt` |
| 46 | `income` | Alnum | $ thousands, integer, **negative values occur** (`-12252`), `NA` |
| 47 | `debt_to_income_ratio` | Alnum | `<20%`, `20%-<30%`, `30%-<36%`, `36`..`49` (single integers), `50%-60%`, `>60%`, `NA`, `Exempt` |
| 48 | `applicant_credit_score_type` | Num(4) | 1-9, 11-15, 1111 |
| 49 | `co_applicant_credit_score_type` | Num(4) | as 48, plus 10 = no co-applicant |
| 50-54 | `applicant_ethnicity_1` .. `_5` | Alnum(2) | 1, 11-14, 2 (3, 4 on `_1`); empty when unused (`_1` empty in 164 "Free Form Text Only" rows) |
| 55-59 | `co_applicant_ethnicity_1` .. `_5` | Alnum(2) | as above, plus 5 = no co-applicant on `_1` (`8` also seen on `_1`) |
| 60 | `applicant_ethnicity_observed` | Alnum(1) | 1-3 |
| 61 | `co_applicant_ethnicity_observed` | Alnum(1) | 1-4 |
| 62-66 | `applicant_race_1` .. `_5` | Alnum(2) | 1, 2, 21-27, 3, 4, 41-44, 5 (6, 7 on `_1`); empty when unused |
| 67-71 | `co_applicant_race_1` .. `_5` | Alnum(2) | as above, plus 8 = no co-applicant |
| 72 | `applicant_race_observed` | Num(1) | 1-3 |
| 73 | `co_applicant_race_observed` | Num(1) | 1-4 |
| 74 | `applicant_sex` | Num(1) | 1, 2, 3, 4, 6 |
| 75 | `co_applicant_sex` | Num(1) | 1-6 |
| 76 | `applicant_sex_observed` | Num(1) | 1-3 |
| 77 | `co_applicant_sex_observed` | Num(1) | 1-4 |
| 78 | `applicant_age` | Alnum | `<25`, `25-34`, `35-44`, `45-54`, `55-64`, `65-74`, `>74`, `8888` |
| 79 | `co_applicant_age` | Alnum | as 78, plus `9999` |
| 80 | `applicant_age_above_62` | Alnum | `Yes`, `No`, `NA` |
| 81 | `co_applicant_age_above_62` | Alnum | `Yes`, `No`, `NA` |
| 82 | `submission_of_application` | Alnum(4) | 1, 2, 3, 1111 |
| 83 | `initially_payable_to_institution` | Alnum(4) | 1, 2, 3, 1111 |
| 84 | `aus_1` | Num(4) | 1-7, 1111 |
| 85-88 | `aus_2` .. `aus_5` | Alnum(1) | 1-5, 7, empty |
| 89 | `denial_reason_1` | Alnum(4) | 1-10, 1111 |
| 90-92 | `denial_reason_2` .. `_4` | Alnum(1) | 1-9, empty |
| 93 | `tract_population` | Numeric | |
| 94 | `tract_minority_population_percent` | Numeric | float noise in 2018 (`0.760000000000000009`) |
| 95 | `ffiec_msa_md_median_family_income` | Numeric | |
| 96 | `tract_to_msa_income_percentage` | Numeric | `370` (2018), `105.64` (2023), `337.0` (2025 dynamic) |
| 97 | `tract_owner_occupied_units` | Numeric | |
| 98 | `tract_one_to_four_family_homes` | Numeric | |
| 99 | `tract_median_age_of_housing_units` | Numeric | `-1` seen (2024 snapshot, 2023 dynamic) |

### Sentinels

| Token | Meaning | Where |
|---|---|---|
| `Exempt` | Partially exempt filer (free-value columns); ~5.5k of 298k rows in the 2023 sample | 23-25, 27-34, 39, 45, 47 |
| `1111` | Exempt (coded columns) | 19-21, 35-38, 42-43, 48-49, 82-84, 89 |
| `NA` | Not applicable | 4-7, 23-25, 27-34, 39, 45-47, 80-81 |
| empty | Unused slot (ethnicity/race/aus/denial `_2`..`_5`, sometimes `_1`); in 30-31 a state distinct from `NA` | as listed |
| `8888` / `9999` | Age not applicable / no co-applicant | 78-79 |
| `99999` | Not in an MSA/MD | 3 |
| `0` | Not on the schema page; seen in 2018-2022 samples | 3 |
| `-1` | Not on the schema page | 99 (and Panel rssd ids, `assets`, `other_lender_code`) |

## TS, Panel and MSA/MD

| File | Header | Notes |
|---|---|---|
| TS (10) | `activity_year\|calendar_quarter\|lei\|tax_id\|agency_code\|respondent_name\|respondent_state\|respondent_city\|respondent_zip_code\|lar_count` | Identical 2018-2025, snapshot and dynamic. One row per filer. e.g. `2023\|4\|549300WN576XI5QFH005\|75-2945170\|7\|Aspire Financial, Inc.\|TX\|Dallas\|75244\|570`. `tax_id` `NN-NNNNNNN`; zip keeps leading zeros (`02842`) and is sometimes ZIP+4 (`66086-0219`). `calendar_quarter` is `4` except in 2022 (`1`, `3`, `12`, `1231`, `2022`). Lines incl. header: snapshot 2018 5,684, 2019 5,509, 2020 4,476, 2021 4,334, 2022 4,461, 2023 5,114, 2024 4,909, 2025 4,783; dynamic 2018 5,736, 2025 4,796. `lar_count` parses as an integer in all 16 snapshot and dynamic TS files |
| Panel 2018-2019 (16) | `activity_year\|lei\|tax_id\|agency_code\|id_2017\|arid_2017\|respondent_rssd\|respondent_name\|respondent_state\|respondent_city\|assets\|other_lender_code\|parent_rssd\|parent_name\|topholder_rssd\|topholder_name` | `-1` = blank for rssd ids, `assets`, `other_lender_code`; 2019 uses `-1` in name fields too |
| Panel 2020-2023 (15) | as above without `arid_2017` | Empty names/ids are `""`. Doc names `top_holder_*` (`public-panel-schema.md`); files say `topholder_*`. None for 2024+ |
| MSA/MD (3) | `msa_md\|msa_md_name\|state` | 2018 has only 2 columns (`msa_md\|msa_md_name`, 411 rows). 2023: 413 rows, 2025: 418 rows (+ header) |

## Detecting a changed file

1. `HEAD` the URL. Status 404 = not published (do not read its Last-Modified/ETag: they are the error page's).
2. Compare `Last-Modified` with what the lake recorded at the last sink (`dd_src_modified_at`; `Content-Length` is
   not stored). Equal = unchanged. `If-Modified-Since` -> 304 also works; `If-None-Match` does not.
3. Expect false positives: the November 2025 bulk re-upload moved every 2018-2024 snapshot's Last-Modified without
   changing the members. A Last-Modified change costs one re-download; that is accepted rather than comparing
   member CRCs (possible with three ~200 B Range requests per file, not adopted).
4. Dynamic 2023-2025 change roughly weekly; snapshot, one-year, three-year and older dynamic years are frozen.
