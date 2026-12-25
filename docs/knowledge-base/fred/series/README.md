# FRED series: observations, revisions and metadata (`fred/series`)

What FRED holds about one series: its values with every revision FRED kept, the versions of its metadata, the release that carried it over time, and its tags. One schema holds any series, whatever its frequency, units or source. Columns are in [series_data_dictionary.md](series_data_dictionary.md); the two dates of an observation, and where the second is missing, in [as_at_dates.md](as_at_dates.md); how they are scraped in [series.md](../../../sourcing/fred/series.md) and [requests.md](../../../sourcing/fred/requests.md). The tables are declared by [V16](../../../../incubator/V16__raw_fred_series.sql). They are built into `duckdata.data.fred.series` by `just build fred`: `observations`, every published version dated by its vintage, and six flat metadata tables keyed `series_id` first, `series` (one row per series: labels, coverage, publication cadence), `_releases` (the release that carried it over time, today's marked `current`), `_catalog` (every catalog series, `scraped` where the lake holds its values), `_categories` (where FRED files it, its path over level columns), `_sources` (who publishes its release) and `_fred_tags` (FRED's tags, the `cc` one its licence): [clean_tables.md](clean_tables.md), [series_clean_data_dictionary.md](series_clean_data_dictionary.md); declared by [V18](../../../../incubator/V18__data_fred_series.sql), [V19](../../../../incubator/V19__data_fred_series_metadata.sql) and [V26](../../../../incubator/V26__data_fred_series_catalog.sql).

| Aspect | Value |
|---|---|
| Unit | One value version: a series, the period it describes (`date`) and the vintage it was published in (`realtime_start`) |
| Effective date | `date`: the day, the first day of a month, quarter or year, or the stated day of a week |
| As-at date | `realtime_start`: the [ALFRED](https://alfred.stlouisfed.org/) vintage, a US Central calendar date. Null for a series ALFRED does not hold |
| Values | FRED's strings, never cast; `.` is missing |
| Coverage | The series asked for, not all of FRED: as scraped on 2026-12-10, the 4,904 of `dd_scrape.fred.included`, its test series and every series directly about mortgages (9,697,465 value versions). Every other series is in `duckdata.data.fred.series._catalog` and `duckdata.raw.fred.catalog`, without values |
| Not here | Categories (`duckdata.raw.fred.catalog.category_series`, `duckdata.data.fred.series._categories`), anything FRED computes on request (`units=`, `frequency=`), release calendars |

## Tables

| Table | One row per | Key | Written | Endpoint |
|---|---|---|---|---|
| `duckdata.raw.fred.series.observations` | Value an observation has held | (`series_id`, `date`, `realtime_start`); read the last `dd_sourced_at` of each | `--from-scratch`: every value again. `--if-changed`: the values that differ from the last sourced one of their key. Nothing is updated or deleted | [`fred/series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) over the whole realtime range |
| `duckdata.raw.fred.series.series` | Version of a series' metadata | (`id`, `realtime_start`) within a landing | Every version again, each time the series is crawled. A series' current landing is its last `dd_sourced_at` ([landings](../../../dev/ARCHITECTURE.md#landings)) | [`fred/series`](https://fred.stlouisfed.org/docs/api/fred/series.html) over the whole realtime range |
| `duckdata.raw.fred.series.release` | Release that carried a series over an interval | (`series_id`, `realtime_start`) within a landing | As `series` | [`fred/series/release`](https://fred.stlouisfed.org/docs/api/fred/series_release.html) over the whole realtime range |
| `duckdata.raw.fred.series.tags` | Tag of a series, today | (`series_id`, `name`) within a landing | As `series` | [`fred/series/tags`](https://fred.stlouisfed.org/docs/api/fred/series_tags.html) |

Joins: `series.id` = `observations.series_id` = `release.series_id` = `tags.series_id` = `id` in `duckdata.raw.fred.catalog.release_series` and `category_series`; `release.id` = `duckdata.raw.fred.catalog.releases.id` for a release FRED still lists. The catalog's `release_series` row is the series' metadata as of the catalog crawl; the `series` row ending `9999-12-31` is the same item as of the series scrape.

## Quirks

1. **Two dates, and the second can be null.** A series ALFRED does not hold (SP500, DJIA) has no vintages: `realtime_start` is null and the only as-at evidence is the first `dd_sourced_at` of a value. [as_at_dates.md](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date).
2. **`realtime_start` is not always a publication date.** For an observation older than ALFRED's tracking of its series it is the day tracking began (18,624 of 26,453 DFF dates carry 2005-06-28). [The test, and FRED's own first-release rule](as_at_dates.md#queries).
3. **No `realtime_end` on `observations`.** A value held until the day before the next row of the same date; read the latest with `arg_max(value, (coalesce(realtime_start, ''), dd_sourced_at))`, where a row without a vintage ranks below any vintage, or filter `latest` in the clean table, which is also right for a series ALFRED has dropped. `series` and `release` do carry it.
4. **The lake can hold more than FRED serves.** FRED drops old observations of licence-windowed series (SP500 and DJIA keep ten years, BAMLH0A0HYM2 three); the rows stay here (SP500 and DJIA from 2016-12-12). A value FRED withdraws outright, together with its vintage, stays too and is read as before.
5. **`.` is a value version.** A withdrawn number is revised to `.`, and `.` rows exist outside `observation_start` to `observation_end`.
6. **Units belong to a metadata version.** CPIAUCSL changed index base in 1988: join `observations` to the `series` row whose interval holds its `realtime_start`.
7. **Nothing before 1600.** FRED's observations endpoint has a floor of 1600-01-01: the nine series that start earlier (release 389, POPENA from 1086) land from 1600 on. [as_at_dates.md](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date).
8. **A vintage can be back-dated.** On VIXCLS and BAMLH0A0HYM2 `realtime_start` is the observation's business day, not the day FRED loaded the value, so an as-of query sees a close a day early. Same section.
9. **`dd_effective_date` is `date`**, the period itself and not a nominal release month as in the BLS datasets: FRED's sources share no lag ([lineage](../../../dev/ARCHITECTURE.md#effective-date)). Unchanged in `duckdata.data.fred.series.observations`, where `dd_as_at_date` becomes the vintage ([clean tables](clean_tables.md#lineage-dated-by-the-data-not-the-api)).

## What the schema was checked against

Probes of 2026-12-04, loaded through V16 in a scratch lake (the samples are not committed): 21 series ALFRED holds and 2 it does not, 205,434 value versions.

| Group | Series |
|---|---|
| Equity and housing indexes | SP500 and DJIA (not in ALFRED), CSUSHPINSA, VIXCLS, M1125AUSM343NNBR |
| Fed interest rates | DFF, FEDFUNDS, EFFR, DFEDTARU, DFEDTAR, IORB, SOFR |
| Job postings and labour market | IHLIDXUS, IHLIDXUSCA, IHLCHGUS (Indeed: FRED carries no LinkedIn series), JTSJOL, JTS00WEJOL, ICSA |
| Other macro series | GDP, PAYEMS, UNRATE, CPIAUCSL, DGS10 |

## References

| Document | What it covers |
|---|---|
| [`fred/series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) | The observation item, realtime parameters, `output_type`, limits |
| [`fred/series`](https://fred.stlouisfed.org/docs/api/fred/series.html), [`fred/series/release`](https://fred.stlouisfed.org/docs/api/fred/series_release.html), [`fred/series/tags`](https://fred.stlouisfed.org/docs/api/fred/series_tags.html) | The other three endpoints landed |
| [`fred/series/vintagedates`](https://fred.stlouisfed.org/docs/api/fred/series_vintagedates.html) | A series' vintage dates |
| [Real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html) | What `realtime_start` and `realtime_end` mean |
| [ALFRED](https://alfred.stlouisfed.org/) | The vintage archive behind the realtime parameters |
| [How FRED updates its database](https://fred.stlouisfed.org/help/data/understanding-the-data/how-does-fred-update-its-database) | Vintages, and replaced versions archived in ALFRED |
| [Date format](https://fred.stlouisfed.org/help/data/understanding-the-data/date-format) | Lower frequencies dated by the first day of the period |
