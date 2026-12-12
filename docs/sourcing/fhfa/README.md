# FHFA: Federal Housing Finance Agency

The Federal Housing Finance Agency (<https://www.fhfa.gov/>) regulates Fannie Mae, Freddie Mac and the Federal Home Loan Banks, and publishes house price, mortgage and conforming-loan-limit data. We collect nothing from it directly yet. Part of its House Price Index reaches the lake through [FRED](../fred/datasets/housing_and_construction.md).

Access, observed 2026-12-12 on `www.fhfa.gov`: no account or key; curl's default User-Agent got 200. Most files under `/hpi/download/` send neither `Last-Modified` nor `ETag`.

## Datasets researched, not collected

| Dataset | Sourcing file | Lake tables |
|---|---|---|
| House Price Index: the files FRED lacks | [HPI_house_price_index.md](HPI_house_price_index.md) | None |

## Discovering more

| Link | Use |
|---|---|
| [Data](https://www.fhfa.gov/data) | Landing page for all FHFA public data |
| [HPI datasets](https://www.fhfa.gov/data/hpi/datasets) | Index of every House Price Index file |
| [Conforming loan limit values](https://www.fhfa.gov/data/conforming-loan-limit) | County limits by year: the input to HMDA's `conforming_loan_limit` |
