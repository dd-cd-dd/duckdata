"""The FRED series ``dd-scrape fred series fetch`` pulls when it is given no ids.

The test series behind ``docs/sourcing/fred/series.md``, grouped by the dataset each was probed
for: between them they hold every case ``lake.raw.fred.series`` and its scraper must cover (a
series ALFRED does not hold, more vintage dates than one request may span, missing and withdrawn
values, an as-at date before the effective date, revised metadata, pre-1900 dates, discontinued
series). Each is ``lake.raw.fred.catalog.release_series.id``; add an id here to have it scraped.
"""

from typing import Final

INCLUDED: Final[tuple[str, ...]] = (
    # S&P 500 index prices
    "SP500",  # S&P 500, daily close: not in ALFRED (no as-at date), a rolling ten years only
    "DJIA",  # Dow Jones Industrial Average: under the same licence, not in ALFRED either
    "CSUSHPINSA",  # S&P Case-Shiller U.S. home prices, monthly: in ALFRED, revised every month
    "VIXCLS",  # CBOE VIX (S&P 500 implied volatility), daily: in ALFRED, over 2,000 vintages
    "M1125AUSM343NNBR",  # Cowles/S&P common stock prices, monthly 1871-1956 (NBER): one vintage
    # Fed interest rates
    "DFF",  # federal funds effective rate, daily (7 days a week) since 1954: the largest, 3 ranges
    "FEDFUNDS",  # its monthly average: revised, and its release changed over time
    "EFFR",  # the New York Fed's business-day rate: missing values (`.`), one real revision
    "DFEDTARU",  # target range, upper limit (DFEDTARL is its twin): never revised, 2 ranges
    "DFEDTAR",  # the single target, discontinued 2008-12-15: one vintage
    "IORB",  # interest on reserve balances: published ahead, so as-at precedes effective
    "SOFR",  # secured overnight financing rate: missing values, and metadata without `notes`
    # Job postings: FRED has no LinkedIn series, so Indeed's index and the nearest labour series
    "IHLIDXUS",  # job postings on Indeed, United States, daily: heavily revised
    "IHLIDXUSCA",  # the same for California: the sub-national case
    "IHLCHGUS",  # Indeed's discontinued predecessor: negative values, its metadata revised
    "JTSJOL",  # BLS JOLTS job openings, total nonfarm, monthly: a survey of vacancies, revised
    "JTS00WEJOL",  # the same for the West Census region, the finest geography FRED has
    "ICSA",  # initial jobless claims, weekly: not postings, the only weekly labour series here
)
