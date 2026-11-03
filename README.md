# DuckData - a sample ducklake project showing best practices

This is a uv monorepo for *duckdata*, a full scale prod-ready ducklake designed to showcase the end-to-end data lifecycle.

## Packages
### `packages/dd_scrape`
- Uses the publicly accesible BLS APIs to pull comprehensive OEWS data for all available timeseries
- Knows nothing about ducklake, simply enumerates series, and pulls them back as raw parquet files to raw/
- CLI+python package, containing functionality for discovery and download of series. Handles retries with tenacity, i/o and basic cleaning with polars

### The rest is //TODO
