# BLS Public Data API v2 and download.bls.gov access policy (for OEWS)

Checked on 2026-11-03 with curl, no API key. Sources:
[developers](https://www.bls.gov/developers/),
[v2 signatures](https://www.bls.gov/developers/api_signature_v2.htm),
[FAQ](https://www.bls.gov/developers/api_faqs.htm),
[API ToS](https://www.bls.gov/developers/termsOfService.htm),
[BLS robot policy](https://www.bls.gov/bls/pss.htm),
[oe.txt](https://download.bls.gov/pub/time.series/oe/oe.txt).

## Bottom line

**The API cannot pull all of OEWS; only the flat files can.** The OEWS time series has about 6.02M
series, and each holds one observation (2025 A01). See the arithmetic below.

## API v2 request format

| Signature | Method | URL | Body / params |
|---|---|---|---|
| Single series (last 3 yrs) | GET | `https://api.bls.gov/publicAPI/v2/timeseries/data/<SERIES_ID>` | optional `?latest=true`, `?registrationkey=` |
| Multiple series / years | POST | `https://api.bls.gov/publicAPI/v2/timeseries/data/` | `Content-Type: application/json` |
| Popular series | GET | `.../v2/timeseries/popular?survey=OE` | returns 25 IDs |
| Survey metadata | GET | `.../v2/surveys/OE` | none |

POST JSON body (every field except `seriesid` is optional, and the booleans default to `false`):

```json
{"seriesid": ["OEUN000000000000000000001"], "startyear": "2025", "endyear": "2025",
 "catalog": false, "calculations": false, "annualaverage": false, "aspects": false,
 "registrationkey": "<32 chars>"}
```

- Years are 4-digit **strings**. Series IDs are upper case and may contain `_ - #`.
- Without a key, `catalog`/`calculations`/`annualaverage` are silently dropped, with the messages
  `"The catalog has been disabled for this request."` and `"Calculations have been disabled..."`.
- `/surveys/OE` reports `allowsNetChange:false, allowsPercentChange:false, hasAnnualAverages:false`,
  so the optional parameters do nothing for OE.
- An `.xlsx` variant of each URL exists (`.../timeseries/data.xlsx`).

## Limits (FAQ table, verbatim values)

| | v2 registered (key) | unregistered (v1 semantics) |
|---|---|---|
| Daily queries | 500 | 25 |
| Series per query | 50 | 25 |
| Years per query | 20 | 10 |
| Request rate | 50 req / 10 s | 50 req / 10 s |
| Net/% change, annual avg, catalog | yes | no |

- Observed: a 2015-2026 range without a key returned `"Year range has been reduced to the
  system-allowed limit of 10 years."` (the range was cut to 2015-2024 and 2025 was lost).
- Invalid key returns HTTP 200 with `{"status":"REQUEST_NOT_PROCESSED","message":["The key:... provided
  by the User is invalid..."],"Results":{}}`.
- Documented HTTP codes: 200, 202, 400, 401, 404, **429** (rate exceeded), 500. Application errors
  return **HTTP 200** with `status != "REQUEST_SUCCEEDED"`, so check `status`, not just the HTTP code.
- The API sends no rate-limit headers (`X-RateLimit-*`, `Retry-After`). It also sends
  `cache-control: no-store` and sets a JSESSIONID cookie.
- ToS ("Right to Limit"): attempts to exceed or circumvent limits can get access blocked
  permanently.

## Real OEWS response (POST, 2020-2026, no key)

```json
{"status":"REQUEST_SUCCEEDED","responseTime":21,
 "message":["No Data Available for Series OEUN000000000000000000001 Year: 2020", "...2021-2024, 2026..."],
 "Results":{"series":[
  {"seriesID":"OEUN000000000000000000001","data":[
    {"year":"2025","period":"A01","periodName":"Annual","latest":"true",
     "value":"155495730","footnotes":[{}]}]},
  {"seriesID":"OEUN000000000000000000004","data":[
    {"year":"2025","period":"A01","periodName":"Annual","latest":"true",
     "value":"69770","footnotes":[{}]}]}]}}
```

Shape notes for typing (TypedDicts):
- `Results` is an **object** `{"series": [...]}`. Some doc samples show it as a list; those samples are wrong.
- Every scalar is a **string**: `year`, `value`, and `latest` (`"true"`, not a bool).
- `footnotes` is `[{}]` (a list holding one empty dict) when a series has no footnotes. The flat file gives
  OEUN...001 footnote code `1`, but the API returned no footnote for it.
- An unknown series still appears in `series` with `"data":[]`, and the message reads
  `"Series does not exist for Series X"`.
- `"No Data Available ... Year: Y"` messages are noise. They appear once per series per empty year.

## Does OEWS have multi-year data in the API? No.

| Evidence | Result |
|---|---|
| API 2015-2026 and 2020-2026 for OEUN...001/004 | only `2025 A01`; every other year says "No Data Available" |
| `oe.data.0.Current` vs `oe.data.1.AllData` | same size (331,509,758 B); "AllData" holds only the current year |
| `oe.release` | single row `2025A01  May 2025` |
| Streamed `oe.data.0.Current` | 6,023,970 rows, all `year=2025`, `period=A01` |

Historical OEWS years exist only as per-year zip spreadsheets, for example
`https://www.bls.gov/oes/special-requests/oesm24all.zip`, which is 79,846,301 B and returns HTTP 206
on Range requests. They are linked from <https://www.bls.gov/oes/tables.htm> (`oesmYY{all,nat,st,ma}.zip`,
2003 onward). Neither the API nor `time.series/oe` has them.

## Feasibility: pull ALL OEWS series via the API?

Series count, from the `oe.data.0.Current` rows: OEUM 3,370,879, OEUN 2,017,155, OEUS 635,936,
for a **6,023,970** total.

| Mode | Series/query | Queries needed | Daily cap | Days |
|---|---|---|---|---|
| No key | 25 | 240,959 | 25 | ~9,640 (~26 years) |
| v2 key | 50 | 120,480 | 500 | ~241 |
| Flat file | n/a | 1 GET of `oe.data.0.Current` (332 MB) | none published | **~14 s** (measured stream) |

The API has no series-discovery endpoint ("We do not currently have a catalogue of series IDs", per
the FAQ). Enumerating the IDs requires `oe.series` anyway. **Conclusion: the extractor must use
download.bls.gov flat files. The API is at most a spot-check / smoke-test tool, and only within
25 queries/day without a key.**

## download.bls.gov behaviour (tested)

`/pub/time.series/oe/` listing (all files dated 2026-05-15 except where noted):

| File | Bytes |
|---|---|
| oe.series | 1,261,438,980 |
| oe.data.0.Current / oe.data.1.AllData | 331,509,758 each |
| oe.occupation | 263,424 |
| oe.industry / oe.area | 25,417 / 21,915 |
| oe.txt (2021) / oe.contacts (2021) | 12,751 / 3,154 |
| oe.sector, oe.footnote, oe.datatype, oe.areatype, oe.release, oe.seasonal (2018) | < 1.2 KB each |

Format: tab-separated with a header row. Fields are right/left **padded with spaces**
(`series_id` is padded to 30 chars and `value` is left-padded). Missing values are `-`
(191,336 rows in Current). `footnote_codes` is often empty.

| Test | Result |
|---|---|
| No UA / `curl/8.5.0` / `python-requests/2.32` / `python-httpx/0.28` / `Mozilla/5.0` | **403** (Akamai HTML page) |
| `dd-scrape/0.1` or `dd-scrape/0.1 (cd@mallard.fish)` | 200 |
| `/robots.txt` on download.bls.gov | 404 (none). www.bls.gov robots.txt disallows only `/scripts /crs /_private /iisadmin /srchadm /advisory/members/ /idcf /*print*` |
| `If-Modified-Since: <Last-Modified>` | **304, 0 bytes** (works) |
| `If-None-Match: <ETag>` | 200, full body (**ignored**) |
| ETag value | `"030991e73e4dc1:0"` is shared by different files (IIS weak tag), so it is useless for change detection |
| `Range: bytes=0-99` | 200, full body (**ignored**, even though `accept-ranges: bytes` is sent), so downloads cannot resume |
| `Accept-Encoding: gzip` | small text/plain files (oe.txt) are gzipped. `oe.series`/`oe.data.*` (`application/octet-stream`) are not |
| `Last-Modified` | present and accurate (e.g. `Fri, 15 May 2026 14:00:00 GMT`) |

Policy ([pss.htm](https://www.bls.gov/bls/pss.htm), "Automated retrieval program (robot) activity"):
BLS blocks robots that download "multiple times per second" and "reserves the right to block robots
that do not contain information that can be used to contact the owner. Blocking may occur in real
time." Use hostnames, not IPs. No numeric rate is published for download.bls.gov.

## Polite-download recommendations

| Item | Value |
|---|---|
| User-Agent | `dd-scrape/<version> (+https://github.com/<repo>; cd@mallard.fish)`. It must carry contact info, and generic library UAs get a 403 |
| Concurrency | 1 connection per host, sequential files, >= 1 s between requests |
| Freshness | store `Last-Modified` per file and send `If-Modified-Since`. Treat 304 as "skip". Don't rely on ETag. *(2026-11-08: a later date also gives 304, so this cannot see a rollback; `dd_scrape` compares a HEAD's `Last-Modified` with the lake's `dd_src_modified_at` for equality instead.)* |
| Resume | not possible (Range is ignored). Stream to `*.part`, then rename atomically, and on failure retry the whole file |
| Retries (tenacity) | retry on 429/5xx/connection errors with exponential backoff and jitter (start ~5 s, max ~5 min). A **403 means a UA or policy block: fail fast, do not retry** |
| Timeouts | long read timeout. `oe.series` is 1.26 GB |
| Schedule | OEWS updates annually (normally March to May). Avoid re-downloading more than once per day |
| API (if used at all) | key in env `BLS_API_KEY`. Check `status`, batch 50 IDs, stay < 5 req/s, count queries against the daily cap |
