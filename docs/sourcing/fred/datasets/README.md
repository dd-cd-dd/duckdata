# Kinds of data in FRED's catalog

A walk through every kind of data in the catalog of FRED (Federal Reserve Economic Data, Federal Reserve Bank of St. Louis), one row per kind, grouped into 12 topics, one file per topic. It is built from the crawl of run `20261204T135435Z` in `duckdata.raw.fred.catalog`; the tables, their columns and their traps are in the catalog [README](../../../knowledge-base/fred/catalog/README.md) and [data dictionary](../../../knowledge-base/fred/catalog/catalog_data_dictionary.md). For a tour of the same catalog by FRED's own category tree, from an earlier crawl, see [catalog.md](../catalog.md).

**How it was made.** The catalog's 853,468 series were cut into 79 chunks, mostly along releases (the publications FRED groups series into), with the largest releases cut further by topic. An agent read each chunk's series titles, units and notes, wrote one row per kind of data it found, and assigned every series to exactly one row. That gave 2,178 rows; 106 of them, which described the same kind of data as a row in another chunk, were merged into it, leaving 2,072. Every number in the tables (series counts, spans, frequencies, shares, release order and the first example) is computed by a script from that series-to-kind assignment; none is typed by hand.

**The text is agent-written and was reviewed against the series.** A second pass gave every 30 to 40 rows to an agent that checked each name, description, breakdown and geography against the row's own series (titles, units, frequencies, seasonal adjustment, notes) and tightened the wording; a reviewer then tried to refute each correction and restored any caveat lost. That changed a fact on 534 of the 2,072 rows. Each topic file opens with a summary of what it holds, written from the same catalog and recomputed figure by figure by a second agent. Apart from a few claims looked up on a publisher's site, none of it is verified against the publishers' documentation: read it as a map of what is there, and check the publisher before relying on a definition.

## How to read the tables

- **Kind of data** and **What it is**: the measure, its units and anything a user should know first (a closed dataset, a changed definition).
- **Breakdown**: the dimensions the kind's series vary along (by industry, by country, nominal vs real, by frequency).
- **Geography**: `US national`; `US regions` (Census regions and divisions, BEA regions, Federal Reserve districts); `US states`; `US counties`; `US metros`; `US sub-state mixed` (several sub-state levels together); `Countries`; `Country groups` (euro area, OECD, world); `Mixed` (several of these).
- **Release (source)**: up to three FRED releases holding most of the kind's series, largest first, each with its sources in brackets; `+N more` counts the remaining releases. A release with several sources lists them all, since the catalog cannot say which co-source made a series.
- **Freq**: FRED's `frequency_short` codes held by at least 10% of the kind's series, most common first: `D` daily, `W` weekly, `BW` biweekly, `M` monthly, `Q` quarterly, `SA` semiannual (not seasonally adjusted), `A` annual, `5Y` five-yearly, `10Y` ten-yearly (FRED also codes this `10 Year`; the two are counted together), `NA` not applicable.
- **Span**: the earliest `observation_start` year to the latest `observation_end` year over the kind's series. Single series are often much shorter, and years after 2026 are forecasts or projections.
- **Series**: how many series of the catalog are of this kind. Over all rows they add up to 853,468.
- **Updated in last year**: the share of the kind's series whose `last_updated` date is 2025-12-04 or later, so within the 365 days before the run date 2026-12-04. A low share means the kind is mostly discontinued or a closed historical dataset.
- **Examples**: the kind's most popular series by FRED's `popularity`, then series the describer picked as typical, at most four, each linked to its FRED page.

## From a row to its series

Every series is on exactly one release, so a row's series are found in `duckdata.raw.fred.catalog.release_series` under the releases it names. A release can hold several kinds, so look up an example first to see how the kind's series are titled, then list the release's series that match. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`. The tables keep every crawl; the `dd_sourced_at` filters take the last ([current](../../../dev/ARCHITECTURE.md#landings)).

```sql
-- 1. an example's release and title
select rs.id, rs.title, rs.units, rs.frequency_short, r.name as release
from duckdata.raw.fred.catalog.release_series rs
join duckdata.raw.fred.catalog.releases r on r.id = rs.release_id
where rs.id = 'UNRATE'
  and rs.dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.release_series)
  and r.dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.releases);

-- 2. the release's series with a similar title, most popular first
select rs.id, rs.title, rs.units, rs.frequency_short, rs.observation_start, rs.observation_end
from duckdata.raw.fred.catalog.release_series rs
join duckdata.raw.fred.catalog.releases r on r.id = rs.release_id
where r.name = 'Employment Situation' and rs.title ilike 'Unemployment Rate%'
  and rs.dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.release_series)
  and r.dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.releases)
order by rs.popularity desc, rs.id;
```
## Topics

| Topic | Kinds | Series |
|---|---:|---:|
| [National accounts & flow of funds](national_accounts_and_flow_of_funds.md) | 284 | 91,979 |
| [Labor market & employment](labor_market_and_employment.md) | 193 | 147,559 |
| [Income, poverty & population](income_poverty_and_population.md) | 109 | 216,921 |
| [Prices & inflation](prices_and_inflation.md) | 138 | 40,791 |
| [Interest rates, money & banking](interest_rates_money_and_banking.md) | 354 | 46,210 |
| [Financial markets & indicators](financial_markets_and_indicators.md) | 152 | 26,535 |
| [Housing & construction](housing_and_construction.md) | 105 | 108,796 |
| [Production, business activity & trade](production_business_activity_and_trade.md) | 332 | 75,316 |
| [Consumer spending & surveys](consumer_spending_and_surveys.md) | 57 | 18,168 |
| [Government finance & taxes](government_finance_and_taxes.md) | 64 | 5,624 |
| [International economies](international_economies.md) | 185 | 64,427 |
| [Academic, historical & research datasets](academic_historical_and_research_datasets.md) | 99 | 11,142 |
| **All** | **2,072** | **853,468** |
