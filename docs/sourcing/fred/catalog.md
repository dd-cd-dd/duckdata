# What's in FRED, category by category

A plain-English tour of the FRED (Federal Reserve Bank of St. Louis) category tree: what each branch holds, where the data comes from, and how current it is.

**Source:** full crawl of the FRED API taken on 2026-12-04 with the crawler that `uv run dd-scrape fred catalog fetch` (into `duckdata.raw.fred.catalog`) has since replaced. Its output was parquet in `.cache/raw/fred/catalog/20261204T012555Z/`, and the counts below are computed from those files.

| | |
|---|---|
| Categories | 5,202 (deepest is 9 levels below the root) |
| Series (datasets) | 853,468 |
| Releases (publications series come from) | 337 |
| Category–series links | 1,052,631. A series can be filed in several categories. |
| Discontinued series | 8.8%. These are the ones FRED titles "(DISCONTINUED)". |

How to read the counts:

- **Series counts include subcategories.** Each count is the number of distinct series anywhere underneath that category. Because series are filed in more than one place, sibling counts can add up to more than their parent's total.
- **What "Updated" means.** It's the share of series that FRED revised on or after June 2025, so a low figure means the data has mostly gone stale.
- **Dates past today.** Some series end after 2026 because they're projections from CBO, the IMF or the FOMC.

## The eight top-level categories

| Category | Series | In one line |
|---|---:|---|
| [U.S. Regional Data](#us-regional-data) | 515,658 | The same national statistics broken down by state, county and metro area. This is most of FRED. |
| [International Data](#international-data) | 154,648 | Other countries' economies, mostly from OECD, IMF and World Bank feeds, filed by country and again by topic. |
| [Production & Business Activity](#production--business-activity) | 99,372 | Housing, consumer spending, services, manufacturing, industrial output, retail and business formation. |
| [National Accounts](#national-accounts) | 68,202 | GDP (from the national income and product accounts, NIPA), the Fed's Z.1 Financial Accounts, international transactions and federal debt. |
| [Population, Employment, & Labor Markets](#population-employment--labor-markets) | 54,320 | Jobs, unemployment, productivity, poverty, education, wages and taxes. |
| [Money, Banking, & Finance](#money-banking--finance) | 22,992 | Interest rates, the money supply, Fed balance sheet, bank lending, stock indexes and exchange rates. |
| [Prices](#prices) | 17,351 | CPI, PCE, PPI, house prices, commodity prices, import/export prices and the Employment Cost Index (ECI). |
| [Academic Data](#academic-data) | 16,690 | Research datasets: Penn World Table, NBER Macrohistory, policy uncertainty indexes, historical banking data. |

---

## U.S. Regional Data

515,658 series. About 60% of FRED, and it is mostly annual (66%) and monthly (29%). It contains little new content: most of it is national statistics repeated for every geography. It also holds 57 of the tree's 74 empty categories.

| Subcategory | Series | What's in it |
|---|---:|---|
| **States** | 506,666 | 53 state-level entries, each with **Counties** (or Parishes, Alaska's Census Areas & Boroughs, Connecticut's Planning Regions), **MSAs**, Metropolitan Divisions, New England City and Town Areas, and CPI for metro areas. There are about 3,190 county-level categories, the bulk of the tree. Texas is the largest state at 34k series because it has 254 counties. The biggest sources are listed below the table. 88% updated. |
| **BEA Regions** | 3,240 | The 8 BEA regions (New England, Mideast, Great Lakes, Plains, Southeast, Southwest, Rocky Mountain, Far West), with the same 405 series each: GDP by industry, personal consumption expenditures (PCE), population and income. |
| **Census Regions** | 2,214 | Northeast, Midwest, South and West. Consumer spending (from the Consumer Expenditure Survey), new home sales and median prices, bank call-report aggregates, PPI and unemployment. |
| **BLS Regions** | 1,966 | CPI-U for the 4 urban regions and 3 city-size classes, monthly and semiannual, from 1966. |
| **Federal Reserve Districts** | 1,522 | The 12 districts. Each Reserve Bank's weekly H.4.1 balance sheet, district bank statistics and regional Fed surveys. 70% discontinued. |
| **Freddie Mac Regions** | 50 | Regional fixed- and adjustable-rate mortgage averages for 1976–2015. All discontinued. |

The biggest sources in **States**:

- **Census Small Area Income & Poverty Estimates (SAIPE):** 81k series, county income and poverty.
- **County population by race and ethnicity:** 66k.
- **BLS State & Metro Employment, Hours, and Earnings (CES):** 62k, monthly.
- **Realtor.com housing inventory:** 49k, monthly.
- **BEA GDP by county:** 27k.
- **BLS local-area unemployment:** 26k, monthly.
- **Realtor.com Market Hotness:** 26k.
- **Exporters by state and destination:** 21k, ending 2022.
- **BEA GDP by state:** 17k.
- **One series per county, about 3,100 counties each:** county indicators such as homeownership, median age, commute time, burdened households, poverty and net migration.

## International Data

154,648 series. **Countries** and **Indicators** largely contain the same series: one arranges them by country, the other by topic. 54% are updated, and FRED marks 12–20% as discontinued.

| Subcategory | Series | What's in it |
|---|---:|---|
| **Countries** | 139,336 | 245 countries. Coverage is lopsided: 39 countries, mostly OECD members, have over 1,000 series each (Japan 2.9k, US 2.8k, Germany 2.7k), while 38 have under 100. The sources are listed below the table. Annual 52%, quarterly 29%, monthly 19%. |
| **Indicators** | 93,119 | The same international data arranged by topic: labour markets (45.7k), money & finance (17.8k), national accounts (12.1k), prices (11.6k), production (5.5k), plus OECD business- and consumer-opinion surveys. |
| **Institutions** | 9,051 | Aggregates for groups of countries: Euro Area (3.1k), EU (2.3k), OECD total (1.5k), G7 (1.3k), G20, ASEAN, NAFTA/USMCA and BLS country groupings. ECB rates and euro-area HICP sit here. 36% discontinued, mostly euro-area aggregates for country groupings that no longer apply. |
| **Geography** | 745 | Totals for the world and each continent. Includes World Bank world indicators, foreign holdings of US securities from the Treasury's TIC data, and US trade with each region. |

The sources in **Countries**:

- **OECD Main Economic Indicators:** 74k series.
- **US exports by state to each country:** 21k, ending 2022.
- **IMF Financial Access Survey:** 9.8k.
- **World Bank Global Financial Development:** 9.2k, ending 2021.
- **Eurostat HICP:** 5.4k.
- **BIS international debt securities:** 4.8k.
- **World Bank World Development Indicators:** 3.2k.
- **US Treasury TIC:** 3.2k.
- **IMF International Financial Statistics.**
- **IMF Regional Economic Outlooks:** includes projections to 2031.
- **BIS credit to the non-financial sector.**

## Production & Business Activity

99,372 series. 3,274 of them sit directly on the parent category. They are mostly Census **Business Formation Statistics** (monthly and weekly business applications, national and by state) and the total-business inventories-to-sales ratio.

| Subcategory | Series | What's in it |
|---|---:|---|
| **Housing** | 53,441 | 99% is Realtor.com listing data by metro and county: Housing Inventory Core Metrics (27k) and the Market Hotness Index (26k), monthly since about 2016. The national series people actually use are also here: Census new home sales, starts, permits and completions, manufactured housing, homeownership/vacancy, and existing home sales. 93% updated. |
| **Expenditures** | 18,514 | BLS Consumer Expenditure Survey, annual 1984–2024. Household spending, income and taxes broken down by income quintile/decile, race, age and other demographics. |
| **Services** | 8,509 | Census Service Annual Survey (6.3k), Quarterly Services Survey (1.1k) and the newer Annual Integrated Economic Survey (AIES). Revenue and expenses by detailed service industry (hospitals, car washes, golf courses and so on). 41% discontinued, as the annual survey has been folded into AIES. |
| **Manufacturing** | 6,023 | AIES annual manufacturing (4.6k) and the Census M3 survey of factory shipments, inventories and orders (monthly: durable goods, core capital goods). Also regional Fed manufacturing surveys (Dallas, New York and others). |
| **Patents** | 4,708 | US granted patents by state, country, county and metro area. Annual 1992–2020 and no longer updated. |
| **Industrial Production & Capacity Utilization** | 2,679 | Fed G.17: industrial production, capacity and utilization by industry and market group, monthly from 1919. |
| **Wholesale Trade** | 490 | Census monthly wholesale sales, inventories and inventories-to-sales ratios by product, plus AIES annuals. |
| **Business Surveys** | 465 | Fed Small Business Credit Survey (418, annual), Atlanta Fed Survey of Business Uncertainty, Dallas Fed Energy Survey and the Boston Fed's Survey of Regional Conditions and Expectations (SORCE). |
| **Retail Trade** | 451 | Census monthly and advance retail sales by store type, e-commerce share, Chicago Fed advance retail summary, and state retail sales. |
| **Business Cycle Expansions & Contractions** | 295 | NBER recession indicator series (daily/monthly/quarterly, peak- and trough-inclusive variants, 96% discontinued). Also the GDP-based recession indicator and the leading and coincident indexes. |
| **Finance Companies** | 222 | Fed G.20: finance company receivables, and new and used car loan rates, amounts and maturities. |
| **Construction** | 144 | Census construction spending by type (residential, manufacturing, commercial and others), monthly since 1993. |
| **Transportation** | 90 | Transportation Services Index, light vehicle and truck sales, vehicle miles travelled and the Cass freight index. |
| **Emissions** | 60 | EIA energy-related CO2 by sector and fuel, annual from 1970. |
| **Technology** | 18 | Ramp AI Index, which tracks business AI adoption by industry and by provider (OpenAI, Anthropic and others), and the SF Fed Tech Pulse. |
| **Health Insurance** | 5 | Census coverage counts and rates for 1999–2012. All discontinued. |

## National Accounts

68,202 series.

| Subcategory | Series | What's in it |
|---|---:|---|
| **Flow of Funds** | 48,487 | Fed **Z.1 Financial Accounts of the United States**: assets, liabilities and flows for every sector (households, corporates, government, financial business, rest of world), quarterly and annual from 1945. 46k of these sit directly in this category; only about 2.4k are sorted into the S.1–S.9, B and L table subcategories. Household net worth and corporate debt live here. |
| **National Income & Product Accounts** | 14,668 | BEA GDP and its components (12.7k from the GDP release), GDP by industry, state and county. Subcategories cover government receipts and spending, personal income and outlays (including the saving rate), saving and investment, price deflators (including the PCE price index), quantity indexes, foreign transactions, fixed assets and health spending. Includes CBO projections out to 2036. |
| **U.S. Trade & International Transactions** | 5,002 | Mostly Treasury TIC long-term securities holdings by country (4.3k). The rest is BEA's international transactions (current account, trade balance), exports and imports by partner, and the net international investment position. 95% updated. |
| **Federal Government Debt** | 41 | Public debt, the federal surplus or deficit, and debt-to-GDP, from the Treasury and OMB. Some series go back to 1901. |

## Population, Employment, & Labor Markets

54,320 series. CBO's natural rate of unemployment sits directly on the parent.

| Subcategory | Series | What's in it |
|---|---:|---|
| **Productivity & Costs** | 21,183 | 92% is BLS detailed-industry productivity (annual output, hours and labour productivity per industry; manufacturing alone is 10.7k). The headline quarterly Productivity and Costs release (nonfarm business productivity, unit labour costs, labour share) and total factor productivity (TFP) by major industry are also here. |
| **Population** | 13,243 | Mostly SAIPE poverty estimates (9.9k) and SNAP recipients (3.3k) by state and county. The national population and household counts are here too. |
| **Current Population Survey (Household Survey)** | 8,490 | Unemployment rate, participation, employment-population ratio, U-6, unemployment duration, labour-force flows, and weekly and hourly earnings (5.5k) by demographics. |
| **Education** | 6,445 | Census ACS educational attainment by county (5-year estimates), annual 2006–2024. |
| **Tax Data** | 2,095 | Census Quarterly Summary of State & Local Tax Revenue (1.4k) and IRS Statistics of Income historical tax rates and brackets. |
| **Labor Market Conditions** | 914 | Indeed job postings by occupation and country, daily since 2020 (842). Also DHI hiring indicators and worker-flow probabilities from academic research. |
| **Current Employment Statistics (Establishment Survey)** | 806 | BLS payrolls, hours and earnings by supersector: the headline jobs report. Monthly since 1939. |
| **Income Distribution** | 515 | Fed Distributional Financial Accounts (wealth shares by percentile, quarterly since 1989), Atlanta Fed Wage Growth Tracker, and Census median household and personal income. |
| **JOLTS** | 461 | Job openings, hires, quits, layoffs and separations by industry, monthly since December 2000. |
| **ADP Employment** | 93 | ADP private payroll employment, monthly and weekly. |
| **Minimum Wage** | 51 | Federal minimum wage and each state's, annual from 1968. |
| **Weekly Initial Claims** | 23 | Initial and continued unemployment claims (national and state), plus the discontinued pandemic programmes. |

## Money, Banking, & Finance

22,992 series.

| Subcategory | Series | What's in it |
|---|---:|---|
| **Financial Indicators** | 12,728 | 76% is Nasdaq daily index data (9.7k). Also the Census Quarterly Financial Report for corporate balance sheets (2.5k), consumer financial conditions (the Fed's household survey, SHED), bond and volatility indexes, the S&P 500, VIX, Chicago Fed NFCI, St. Louis Fed Financial Stress Index and UMich consumer sentiment. |
| **Banking** | 5,223 | Fed H.8 commercial bank assets and liabilities, the senior credit officer and senior loan officer surveys, call-report aggregates, delinquency and charge-off rates, consumer credit, mortgage debt and bank failures. |
| **Business Lending** | 2,603 | Fed E.2 Survey of Terms of Business Lending (2.4k, now discontinued, which is why 95% of this category is). Commercial paper outstanding and rates are still live. |
| **Monetary Data** | 1,187 | Fed H.4.1 weekly balance sheet, H.6 money stock (M1/M2/M3, MZM), H.3 reserves and monetary base, and money velocity. 45% discontinued; M3 is a notable example. |
| **Interest Rates** | 1,080 | H.15 Treasury yields and fed funds, corporate bond yield curve, ICE BofA credit spreads, Freddie Mac mortgage rates, FDIC deposit rates and caps, TIPS, swaps, commercial paper, plus foreign benchmark rates (SONIA, €STR, AMERIBOR). |
| **Exchange Rates** | 160 | Fed H.10/G.5 daily, monthly and annual bilateral rates, trade-weighted dollar indexes and state-level real dollar indexes. |
| **Foreign Exchange Intervention** | 21 | Daily intervention by the US, Japan, Switzerland, Mexico, Turkey and Australia. |

## Prices

17,351 series. The 44 series directly on the parent are inflation expectations from the Cleveland Fed, UMich, breakevens and the St. Louis Fed's price-pressure measures.

| Subcategory | Series | What's in it |
|---|---:|---|
| **Producer Price Indexes (PPI)** | 12,323 | BLS PPI by commodity (6.2k) and by industry (6.1k), monthly. Some series start in 1913. |
| **Commodities** | 1,969 | BLS average retail prices for specific items (ground beef, eggs and so on, 1.5k), EIA weekly gasoline and diesel prices, IMF primary commodity prices, and WTI/Brent crude spot. |
| **Trade Indexes** | 1,178 | BLS import and export price indexes by end use, industry and origin, plus international services prices. |
| **House Price Indexes** | 726 | FHFA house price index (491, national down to metro), S&P Case-Shiller (181), Zillow Home Value Index (52) and housing affordability. |
| **Consumer Price Indexes (CPI and PCE)** | 632 | CPI-U by item group, special aggregates, sticky-price CPI, research CPI, PCE price index and FOMC Summary of Economic Projections inflation projections. |
| **Employment Cost Index** | 417 | ECI wages and total compensation by industry and occupation, quarterly since 2001. |
| **Health Care Indexes** | 57 | BEA Health Care Satellite Account price indexes by disease and provider, annual 2000–2021. |
| **Cryptocurrencies** | 5 | Coinbase daily Bitcoin, Ethereum, Bitcoin Cash and Litecoin prices. |

## Academic Data

16,690 series. Datasets published alongside papers or historical compilations. Most are finished and never updated.

| Subcategory | Series | What's in it |
|---|---:|---|
| **Penn World Table 7.1** | 5,890 | Cross-country real GDP, PPPs, price levels, openness and per-worker output, for 1950–2010. Superseded by 11.0. |
| **Penn World Table 11.0** | 4,574 | Current edition, 1950–2023: GDP, capital stock, TFP, hours and labour share by country. |
| **NBER Macrohistory Database** | 3,036 | Pre-war and inter-war US (and some foreign) data, 1785–1974: production, prices, banking, construction, securities and transport. |
| **Banking and Monetary Statistics, 1914–1941** | 1,994 | Fed historical compilation of bank balance sheets, member banks and the number of banks. |
| **Economic Policy Uncertainty** | 677 | Baker-Bloom-Davis EPU indexes, the World Uncertainty Index (584, quarterly by country) and financial and macro uncertainty indexes. Live. |
| **Real-Time Population Survey** | 137 | Generative-AI adoption tracker: adoption rates, hours assisted and time saved by industry and worker group. Quarterly since 2024, and live. |
| **A Millennium of Macroeconomic Data for the UK** | 128 | Bank of England historical UK series: GDP, prices, rates and money. The earliest starts in 1086. |
| **Historical Federal Reserve Data** | 124 | The Fed's weekly balance sheet since 1914, plus old retail credit data. |
| **Data on the nominal term structure model from Kim and Wright** | 40 | Fed Board's daily fitted yields and term premia. Live. |
| **New England Textile Industry, 1815–1860** | 26 | Cotton output by individual mill. |
| **The Effects of the 1930s HOLC "Redlining" Maps** | 20 | Home values, rents and demographics by redlining grade, by decade 1910–2010. |
| **U.S. Survey of Working Arrangements and Attitudes** | 20 | Work-from-home and hybrid rates. Live. |
| **Recession Probabilities** | 9 | Sahm rule (real-time and revised), smoothed recession probabilities and the GDP-based recession indicator. |
| **Sticky Wages and Comovement** | 9 | Relative prices of investment and equipment, and deflators. |
| **Daily Federal Funds Rate, 1928–54** | 4 | High and low fed funds quotes as printed in the WSJ and NY Herald-Tribune. |
| **Weekly U.S. and State Bond Prices, 1855–1865** | 1 | Civil War–era bond price index. |

---

## Quirks worth knowing

- **Most series are fine-grained geography.** The bulk of FRED is county-, metro- and country-level versions of a handful of releases. SAIPE, Census population, state and metro CES, Realtor.com, BEA county GDP, LAUS, OECD MEI and the Z.1 Financial Accounts together cover well over half the 853k series. Popular national headline series number only in the thousands.
- **Series are filed in several places.** 853k series have 1.05M category links. International data is filed by country, by topic and by institution. NBER recession dates appear in both Academic Data and Business Cycle.
- **Two large categories are flat, not sorted into subcategories.** 53k series sit directly on Housing (all the metro and county listing data) and 46k directly on Flow of Funds, even though both have subcategories.
- **Odd tree shapes are FRED's, not the crawl's.** The deepest path, International Data › Indicators › Work Started › Construction › Buildings › Total Work Started › Construction › Buildings › Total, repeats itself because FRED's tree does. The 74 empty categories also exist in FRED itself.
- **Every series has exactly one release.** So `release_name` is a reliable grouping key for "which publication does this come from".
