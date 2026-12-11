# /// script
# requires-python = ">=3.15"
# dependencies = [
#     "cyclopts>=5.7.5",
#     "duckdata",
#     "duckdb>=2.0.1",
#     "loguru>=0.8.0",
# ]
#
# [tool.uv.sources]
# duckdata = { path = "../packages/duckdata", editable = true }
# ///

"""Benchmark the lake's QCEW and HMDA clean tables so a layout change can be judged by what it does.

``scripts/layout_eval.py`` predicts a layout off the lake; this measures the real one, read-only,
and is rerun unchanged after the layout is changed, ``--compare`` joining the two runs. It
pins the lake's current snapshot (every connection attaches at it) and records, with the threads and
memory limit fixed and written into the report:

- per table (the 20 of ``QUERIES``): live data files (as the catalog lists them), their bytes,
  largest and mean file, delete files, rows, row groups (``parquet_metadata`` of the live files),
  the largest row group, and ``sum(hash(row)::hugeint)`` of the whole table, the row-level identity
  a rewrite must keep (lineage columns included);
- per query: the result's row count and checksum (floats to 9 significant digits; ``checksum`` is
  order-insensitive, ``ordered_checksum`` is not), the wall time of the first run and the median of
  ``--warm-runs`` more, on the local files, and what a remote reader fetches. That last is
  measured, not modelled: the query runs ``--fetch-runs`` more times with the lake's data path
  overridden to a local HTTP server with Range (the way the published lake is read, as
  ``layout_eval.py`` does) and the server's log gives, per table the query touches, the files
  opened, the row groups any byte was read of (mapped from the byte ranges onto each live file's
  row group spans, from ``parquet_metadata``), the GETs and the bytes. DuckLake prunes files on the
  catalog's min/max stats without opening them and the parquet reader prunes row groups on theirs,
  so these are the files and row groups the query's predicates could not rule out (the same on
  every run). ``bytes`` is what the server sent, for the projected columns only, and varies
  between identical runs (read-ahead), so the median run is reported with every run's total;
  ``span_bytes`` is the touched row groups' whole spans, all columns, which does not vary.

The first run is the first in this process, not cold: the OS page cache is not dropped, and
DuckDB's own file cache is off so no run reuses another's reads.

Run from the repo root with the lake's ``.env`` loaded. The lake is only read. The JSON goes to
``<out>/<name>.json`` and a markdown table to ``<out>/<name>.md``.
"""

import hashlib
import json
import resource
import shutil
import statistics
import threading
import time
from datetime import UTC, datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Annotated, Final, Literal, NamedTuple, TypedDict

import duckdb
from cyclopts import App, Parameter
from layout_eval import RangeServer
from loguru import logger

from duckdata import LAKE, open_lake

BENCH_DIR: Final = Path("/tmp/claude-1000/s/356308408379/scratchpad/bench")  # noqa: S108
"""Where the reports go by default: the session's scratchpad."""

type Intent = Literal["targeted", "control"]
"""``targeted`` queries are the ones a layout should speed up, ``control`` ones should not slow."""


class Query(NamedTuple):
    """One benchmark query and the table it is about (a join's other tables are fetched too)."""

    table: str
    name: str
    intent: Intent
    sql: str


QUERY_TEXT: Final = """
-- lake.data.bls.qcew.county_quarterly | county_total_series | targeted
select year, quarter, employment_month3, total_wages, avg_weekly_wage from lake.data.bls.qcew.county_quarterly where area_code = '06075' and aggregation_level = 'total' order by year, quarter
-- lake.data.bls.qcew.county_quarterly | county_totals_cross_section | targeted
select area_code, area_name, employment_month3, avg_weekly_wage from lake.data.bls.qcew.county_quarterly where year = 2025 and quarter = 4 and aggregation_level = 'total' and area_code not like '__999' order by area_code
-- lake.data.bls.qcew.county_quarterly | state_counties_private_sectors | targeted
select area_code, industry_code, industry_name, employment_month3 from lake.data.bls.qcew.county_quarterly where year = 2025 and quarter = 4 and state_fips = '06' and ownership_code = '5' and aggregation_level = 'sector' order by area_code, industry_code
-- lake.data.bls.qcew.county_quarterly | year_rows_by_level_control | control
select aggregation_level, count(*) as n, sum(total_wages) as wages from lake.data.bls.qcew.county_quarterly where year = 2024 group by aggregation_level order by aggregation_level
-- lake.data.bls.qcew.county_annual | kb_large_counties_pay | targeted
select area_code, area_name, avg_employment, avg_annual_pay from lake.data.bls.qcew.county_annual where year = 2025 and aggregation_level = 'total' and in_us_total and area_code not like '__999' and avg_employment >= 75000 order by avg_annual_pay desc, area_code limit 10
-- lake.data.bls.qcew.county_annual | county_total_series | targeted
select year, avg_employment, avg_annual_pay from lake.data.bls.qcew.county_annual where area_code = '48453' and aggregation_level = 'total' order by year
-- lake.data.bls.qcew.county_annual | industry_across_counties | targeted
select area_code, avg_employment from lake.data.bls.qcew.county_annual where year = 2024 and industry_code = '722511' and aggregation_level = 'naics6' and ownership_code = '5' order by avg_employment desc nulls last, area_code limit 25
-- lake.data.bls.qcew.county_annual | county_all_levels_control | control
select year, count(*) as n from lake.data.bls.qcew.county_annual where area_code = '06037' group by year order by year
-- lake.data.bls.qcew.state_quarterly | state_totals_series | targeted
select area_code, year, quarter, employment_month3 from lake.data.bls.qcew.state_quarterly where aggregation_level = 'total' order by area_code, year, quarter
-- lake.data.bls.qcew.state_quarterly | state_private_sectors_since_2015 | targeted
select year, quarter, industry_code, employment_month3 from lake.data.bls.qcew.state_quarterly where area_code = '06000' and ownership_code = '5' and aggregation_level = 'sector' and year >= 2015 order by year, quarter, industry_code
-- lake.data.bls.qcew.state_quarterly | hospitals_across_states | targeted
select area_code, year, quarter, ownership_code, employment_month3 from lake.data.bls.qcew.state_quarterly where industry_code = '622' and aggregation_level = 'naics3' order by area_code, year, quarter, ownership_code
-- lake.data.bls.qcew.state_quarterly | one_state_all_levels_control | control
select year, quarter, count(*) as n from lake.data.bls.qcew.state_quarterly where area_code = '48000' group by year, quarter order by year, quarter
-- lake.data.bls.qcew.state_annual | kb_manufacturing_since_2019 | targeted
select area_code, area_name, max(avg_employment) filter (where year = 2019) as jobs_2019, max(avg_employment) filter (where year = 2025) as jobs_2025, round(100.0 * (jobs_2025 - jobs_2019) / jobs_2019, 1) as pct_chg from lake.data.bls.qcew.state_annual where year in (2019, 2025) and ownership = 'private' and industry_code = '31-33' and in_us_total group by area_code, area_name order by pct_chg desc nulls last, area_code
-- lake.data.bls.qcew.state_annual | states_total_one_year | targeted
select area_code, area_name, avg_employment, avg_annual_pay from lake.data.bls.qcew.state_annual where year = 2024 and aggregation_level = 'total' order by area_code
-- lake.data.bls.qcew.state_annual | one_state_all_levels_control | control
select year, count(*) as n, sum(total_wages) as wages from lake.data.bls.qcew.state_annual where area_code = '06000' group by year order by year
-- lake.data.bls.qcew.msa_quarterly | metro_total_series | targeted
select year, quarter, employment_month3, avg_weekly_wage from lake.data.bls.qcew.msa_quarterly where area_code = 'C1242' and aggregation_level = 'total' order by year, quarter
-- lake.data.bls.qcew.msa_quarterly | restaurants_across_metros | targeted
select area_code, year, quarter, employment_month3 from lake.data.bls.qcew.msa_quarterly where industry_code = '722511' and ownership_code = '5' and aggregation_level = 'naics6' and year >= 2020 order by area_code, year, quarter
-- lake.data.bls.qcew.msa_quarterly | whole_period_control | control
select aggregation_level, count(*) as n, sum(total_wages) as wages from lake.data.bls.qcew.msa_quarterly where year = 2024 and quarter = 4 group by aggregation_level order by aggregation_level
-- lake.data.bls.qcew.msa_annual | kb_usmsa_total | targeted
select year, sum(avg_employment) as jobs from lake.data.bls.qcew.msa_annual where aggregation_level = 'total' and in_us_total group by year order by year
-- lake.data.bls.qcew.msa_annual | health_sector_across_metros | targeted
select area_code, area_name, avg_employment from lake.data.bls.qcew.msa_annual where year = 2024 and aggregation_level = 'sector' and ownership_code = '5' and industry_code = '62' order by area_code
-- lake.data.bls.qcew.msa_annual | one_metro_all_levels_control | control
select year, count(*) as n from lake.data.bls.qcew.msa_annual where area_code = 'C1242' group by year order by year
-- lake.data.bls.qcew.national_quarterly | kb_private_sectors_yoy | targeted
select c.industry_code, c.industry_name, c.employment_month3 as jobs, round(100.0 * (c.employment_month3 - p.employment_month3) / p.employment_month3, 1) as jobs_pct_chg from lake.data.bls.qcew.national_quarterly c join lake.data.bls.qcew.national_quarterly p on p.year = c.year - 1 and p.quarter = c.quarter and p.ownership_code = c.ownership_code and p.industry_code = c.industry_code where c.year = 2025 and c.quarter = 4 and c.ownership = 'private' and c.aggregation_level = 'sector' order by jobs desc, c.industry_code
-- lake.data.bls.qcew.national_quarterly | industry_series | targeted
select year, quarter, employment_month3, avg_weekly_wage from lake.data.bls.qcew.national_quarterly where industry_code = '5415' and ownership_code = '5' order by year, quarter
-- lake.data.bls.qcew.national_quarterly | one_period_control | control
select aggregation_level, count(*) as n, sum(total_wages) as wages from lake.data.bls.qcew.national_quarterly where year = 2024 and quarter = 4 group by aggregation_level order by aggregation_level
-- lake.data.bls.qcew.national_annual | industry_series | targeted
select year, avg_employment, avg_annual_pay from lake.data.bls.qcew.national_annual where industry_code = '722511' and ownership_code = '5' order by year
-- lake.data.bls.qcew.national_annual | supersectors_since_2015 | targeted
select year, industry_code, avg_employment from lake.data.bls.qcew.national_annual where aggregation_level = 'supersector' and ownership_code = '5' and year >= 2015 order by year, industry_code
-- lake.data.bls.qcew.national_annual | one_year_control | control
select aggregation_level, count(*) as n from lake.data.bls.qcew.national_annual where year = 2025 group by aggregation_level order by aggregation_level
-- lake.data.bls.qcew.microsa_quarterly | latest_quarter | targeted
select area_code, area_name, establishments, avg_weekly_wage from lake.data.bls.qcew.microsa_quarterly where year = 2025 and quarter = 4 order by area_code
-- lake.data.bls.qcew.microsa_quarterly | area_series | targeted
select year, quarter, total_wages from lake.data.bls.qcew.microsa_quarterly where area_code = 'C1010' order by year, quarter
-- lake.data.bls.qcew.microsa_quarterly | in_us_by_period_control | control
select year, quarter, sum(establishments) as est from lake.data.bls.qcew.microsa_quarterly where in_us_total group by year, quarter order by year, quarter
-- lake.data.bls.qcew.microsa_annual | area_series | targeted
select year, avg_employment, avg_annual_pay from lake.data.bls.qcew.microsa_annual where area_code = 'C1014' order by year
-- lake.data.bls.qcew.microsa_annual | latest_year_control | control
select area_code, avg_employment from lake.data.bls.qcew.microsa_annual where year = 2025 order by area_code
-- lake.data.bls.qcew.csa_quarterly | area_series | targeted
select year, quarter, total_wages, avg_weekly_wage from lake.data.bls.qcew.csa_quarterly where area_code = 'CS104' order by year, quarter
-- lake.data.bls.qcew.csa_quarterly | latest_quarter_control | control
select area_code, area_name, total_wages from lake.data.bls.qcew.csa_quarterly where year = 2025 and quarter = 4 order by area_code
-- lake.data.bls.qcew.csa_annual | area_series | targeted
select year, avg_employment, avg_annual_pay from lake.data.bls.qcew.csa_annual where area_code = 'CS104' order by year
-- lake.data.bls.qcew.csa_annual | year_range_control | control
select year, sum(avg_employment) as jobs from lake.data.bls.qcew.csa_annual where year between 2010 and 2020 and in_us_total group by year order by year
-- lake.data.ffiec.hmda.loans | denials_by_loan_type | targeted
select loan_type, count(*) as n from lake.data.ffiec.hmda.loans where activity_year = 2024 and action_taken = 'denied' group by loan_type order by loan_type
-- lake.data.ffiec.hmda.loans | decisions_by_purpose | targeted
select loan_purpose, action_taken, count(*) as n, median(loan_amount_midpoint) as median_amount from lake.data.ffiec.hmda.loans where activity_year = 2025 and action_taken in ('originated', 'approved_not_accepted', 'denied') group by loan_purpose, action_taken order by loan_purpose, action_taken
-- lake.data.ffiec.hmda.loans | one_lender_control | control
select action_taken, count(*) as n from lake.data.ffiec.hmda.loans where activity_year = 2025 and lei = '3Y4U8VZURTYWI1W2K376' group by action_taken order by action_taken
-- lake.data.ffiec.hmda.loans | kb_yearly_summary_control | control
select activity_year, count(*) as records, count(*) filter (where action_taken = 'originated') as originations, round(100.0 * count(*) filter (where action_taken = 'denied') / count(*) filter (where action_taken in ('originated', 'approved_not_accepted', 'denied')), 1) as denial_pct from lake.data.ffiec.hmda.loans group by activity_year order by activity_year
-- lake.data.ffiec.hmda.applicants | co_applicants_by_sex | targeted
select sex, count(*) as n from lake.data.ffiec.hmda.applicants where activity_year = 2024 and applicant_role = 'co_applicant' group by sex order by sex
-- lake.data.ffiec.hmda.applicants | denial_rate_by_age_band | targeted
select a.age_band, round(100.0 * count(*) filter (where l.action_taken = 'denied') / count(*), 2) as denial_pct, count(*) as n from lake.data.ffiec.hmda.loans l join lake.data.ffiec.hmda.applicants a using (activity_year, loan_id) where l.activity_year = 2024 and a.applicant_role = 'applicant' and l.action_taken in ('originated', 'approved_not_accepted', 'denied') group by a.age_band order by a.age_band
-- lake.data.ffiec.hmda.applicants | one_lender_applicants | targeted
select a.age_band, count(*) as n from lake.data.ffiec.hmda.loans l join lake.data.ffiec.hmda.applicants a using (activity_year, loan_id) where l.activity_year = 2025 and l.lei = '3Y4U8VZURTYWI1W2K376' and a.applicant_role = 'applicant' group by a.age_band order by a.age_band
-- lake.data.ffiec.hmda.applicants | age_band_all_roles_control | control
select age_band, count(*) as n from lake.data.ffiec.hmda.applicants where activity_year = 2023 group by age_band order by age_band
-- lake.data.ffiec.hmda.underwriting | high_dti | targeted
select aus_status, count(*) as n, median(income_dollars) as median_income from lake.data.ffiec.hmda.underwriting where activity_year = 2025 and debt_to_income_band = '>60%' group by aus_status order by aus_status
-- lake.data.ffiec.hmda.underwriting | denial_reasons | targeted
select reason, count(*) as n from (select unnest(denial_reasons) as reason from lake.data.ffiec.hmda.underwriting where activity_year = 2025 and denial_reasons_status = 'reported') group by reason order by reason
-- lake.data.ffiec.hmda.underwriting | one_lender_income | targeted
select l.action_taken, median(u.income_dollars) as median_income, count(*) as n from lake.data.ffiec.hmda.loans l join lake.data.ffiec.hmda.underwriting u using (activity_year, loan_id) where l.activity_year = 2025 and l.lei = '254900ZFWS2106HWPH46' group by l.action_taken order by l.action_taken
-- lake.data.ffiec.hmda.underwriting | income_by_dti_control | control
select debt_to_income_band, median(income_dollars) as median_income, round(avg(combined_loan_to_value_ratio), 4) as avg_cltv from lake.data.ffiec.hmda.underwriting where activity_year = 2024 group by debt_to_income_band order by debt_to_income_band
-- lake.data.ffiec.hmda.repayment_terms | one_lender_rates | targeted
select l.loan_type, round(median(t.interest_rate) filter (where t.interest_rate <= 20), 3) as median_rate, count(*) as n from lake.data.ffiec.hmda.loans l join lake.data.ffiec.hmda.repayment_terms t using (activity_year, loan_id) where l.activity_year = 2025 and l.lei = '254900ZFWS2106HWPH46' and l.action_taken = 'originated' group by l.loan_type order by l.loan_type
-- lake.data.ffiec.hmda.repayment_terms | loan_id_band | targeted
select count(*) as n, round(avg(interest_rate), 4) as avg_rate from lake.data.ffiec.hmda.repayment_terms where activity_year = 2025 and loan_id between 130000000 and 130100000
-- lake.data.ffiec.hmda.repayment_terms | rates_by_term_control | control
select loan_term_months, count(*) as n from lake.data.ffiec.hmda.repayment_terms where activity_year = 2025 and interest_rate > 8 and interest_rate <= 20 group by loan_term_months order by loan_term_months
-- lake.data.ffiec.hmda.origination_fees | one_lender_costs | targeted
select median(f.total_loan_costs) as median_costs, count(*) as n from lake.data.ffiec.hmda.loans l join lake.data.ffiec.hmda.origination_fees f using (activity_year, loan_id) where l.activity_year = 2025 and l.lei = '549300121SF0K2LN2804'
-- lake.data.ffiec.hmda.origination_fees | loan_id_point | targeted
select * exclude (dd_effective_date, dd_as_at_date, dd_sourced_at) from lake.data.ffiec.hmda.origination_fees where activity_year = 2025 and loan_id = 130000123
-- lake.data.ffiec.hmda.origination_fees | fee_status_control | control
select activity_year, fee_total_status, count(*) as n from lake.data.ffiec.hmda.origination_fees group by activity_year, fee_total_status order by activity_year, fee_total_status
-- lake.data.ffiec.hmda.subject_properties | one_state_by_county | targeted
select county_code, count(*) as n, median(property_value_midpoint) as median_value from lake.data.ffiec.hmda.subject_properties where activity_year = 2025 and state_code = 'CA' group by county_code order by county_code
-- lake.data.ffiec.hmda.subject_properties | one_county_denials | targeted
select l.loan_purpose, round(100.0 * count(*) filter (where l.action_taken = 'denied') / count(*), 2) as denial_pct, count(*) as n from lake.data.ffiec.hmda.subject_properties p join lake.data.ffiec.hmda.loans l using (activity_year, loan_id) where p.activity_year = 2025 and p.county_code = '06037' and l.action_taken in ('originated', 'approved_not_accepted', 'denied') group by l.loan_purpose order by l.loan_purpose
-- lake.data.ffiec.hmda.subject_properties | one_msa | targeted
select occupancy_type, count(*) as n from lake.data.ffiec.hmda.subject_properties where activity_year = 2024 and msa_md_code = '12420' group by occupancy_type order by occupancy_type
-- lake.data.ffiec.hmda.subject_properties | loan_id_band_control | control
select count(*) as n, count(distinct state_code) as states from lake.data.ffiec.hmda.subject_properties where activity_year = 2025 and loan_id between 130000000 and 130500000
-- lake.data.ffiec.hmda.census_tracts | year_tract_join | targeted
select c.tract_to_msa_income_percent < 50 as low_income, count(*) as n from lake.data.ffiec.hmda.subject_properties p join lake.data.ffiec.hmda.census_tracts c using (activity_year, census_tract) where p.activity_year = 2024 and p.county_code = '06037' group by low_income order by low_income
-- lake.data.ffiec.hmda.census_tracts | one_state_tracts | targeted
select census_tract, population, tract_to_msa_income_percent from lake.data.ffiec.hmda.census_tracts where activity_year = 2023 and census_tract like '36%' order by census_tract
-- lake.data.ffiec.hmda.census_tracts | low_income_all_years_control | control
select activity_year, count(*) as n from lake.data.ffiec.hmda.census_tracts where tract_to_msa_income_percent < 50 group by activity_year order by activity_year
-- lake.data.ffiec.hmda.filers | lender_history | targeted
select activity_year, respondent_name, agency, lar_count from lake.data.ffiec.hmda.filers where lei = '3Y4U8VZURTYWI1W2K376' order by activity_year
-- lake.data.ffiec.hmda.filers | texas_filers | targeted
select activity_year, count(*) as n, sum(lar_count) as lars from lake.data.ffiec.hmda.filers where respondent_state = 'TX' group by activity_year order by activity_year
-- lake.data.ffiec.hmda.filers | one_year_by_agency_control | control
select agency, count(*) as n from lake.data.ffiec.hmda.filers where activity_year = 2023 group by agency order by agency
"""  # noqa: E501
"""The benchmark set: ``-- <table> | <name> | <targeted|control>`` then the query on one line. A
``targeted`` query is one a layout should help (a predicate on a sort or partition candidate), a
``control`` one a layout should leave alone, or at least not make slower."""


def parse_queries(text: str) -> tuple[Query, ...]:
    """``QUERY_TEXT`` as ``Query`` tuples, in order. ``ValueError`` for a malformed header."""
    found: list[Query] = []
    for block in text.strip().split("\n-- "):
        header, _, sql = block.removeprefix("-- ").partition("\n")
        match [part.strip() for part in header.split("|")]:
            case [table, name, "targeted" | "control" as intent]:
                found.append(Query(table, name, intent, sql.strip()))
            case _:
                raise ValueError(f"bad query header {header!r}")
    return tuple(found)


QUERIES: Final = parse_queries(QUERY_TEXT)
TABLES: Final = tuple(dict.fromkeys(q.table for q in QUERIES))
"""The 20 clean tables in scope, in query order."""


class LiveFile(NamedTuple):
    """A file the catalog lists as live for a table, its path under the lake's data path."""

    path: str
    table: str
    size: int
    kind: Literal["data", "delete"]
    footer: int  # the parquet footer's bytes (a data file's, with its 8-byte tail excluded)


class Fetch(TypedDict):
    """What a remote reader fetched, from the HTTP server's log."""

    files: int
    row_groups: int
    requests: int
    bytes: int  # what the server sent: varies between identical runs (read-ahead)
    span_bytes: int  # the touched row groups' spans, all columns: the same on every run


class TableStats(TypedDict):
    """One table's live layout and identity."""

    table: str
    files: int
    delete_files: int
    bytes: int
    max_file_mib: float
    avg_file_mib: float
    rows: int
    row_groups: int
    max_row_group_mib: float
    hash_sum: (
        str  # sum(hash(row)::hugeint) as text (a hugeint overflows JSON readers); "" if skipped
    )
    hash_s: float


class QueryResult(TypedDict):
    """One query's result, timing and fetch."""

    table: str
    name: str
    intent: Intent
    rows: int
    checksum: str  # order-insensitive
    ordered_checksum: str
    stable: bool  # every warm run's checksum equals the first run's
    first_s: float
    warm_s: list[float]
    median_s: float
    http_s: float  # the fetch run's wall time, through a Python HTTP server: indicative only
    bytes_runs: list[int]  # total bytes of every fetch run; touched and total are the median's
    touched: dict[str, Fetch]  # per table fetched
    total: Fetch


class Bench(TypedDict):
    """The whole run, written to ``<out>/<name>.json``."""

    name: str
    started: str
    duckdb_version: str
    snapshot: int
    threads: int
    fetch_threads: int
    fetch_runs: int
    memory_limit: str
    warm_runs: int
    peak_rss_mib: int
    elapsed_s: float
    tables: list[TableStats]
    queries: list[QueryResult]


def canon(value: object) -> str:
    """One result value as text that survives a layout change: floats to 9 significant digits."""
    if value is None:
        return "~"
    if isinstance(value, float):
        return f"{value:.9g}"
    return f"{type(value).__name__}:{value}"


def checksums(rows: list[tuple[object, ...]]) -> tuple[str, str]:
    """``(order-insensitive, ordered)`` checksums of a result."""
    lines: list[str] = ["|".join(canon(v) for v in row) for row in rows]
    digest = hashlib.blake2b
    return (
        digest("\n".join(sorted(lines)).encode(), digest_size=8).hexdigest(),
        digest("\n".join(lines).encode(), digest_size=8).hexdigest(),
    )


def connect(
    snapshot: int, *, threads: int, memory_limit: str, tmp: Path, data_url: str = ""
) -> duckdb.DuckDBPyConnection:
    """A connection with the lake attached read-only at ``snapshot`` as ``lake``.

    With ``data_url`` the lake's data path is overridden to it (a local HTTP server), the way the
    published lake is read. DuckDB's own file cache is off so no query reuses another's reads.
    """
    con: duckdb.DuckDBPyConnection = duckdb.connect(config={"TimeZone": "UTC"})
    con.execute(f"set memory_limit = '{memory_limit}'")
    con.execute(f"set threads = {threads}")
    con.execute(f"set temp_directory = '{tmp}'")
    con.execute("set enable_external_file_cache = false")
    if data_url:
        con.execute("load httpfs")
        con.execute(
            f"attach ? as lake (read_only, snapshot_version {snapshot}, "
            "data_path ?, override_data_path true)",
            [LAKE, data_url],
        )
    else:
        con.execute(f"attach ? as lake (read_only, snapshot_version {snapshot})", [LAKE])
    return con


def live_files(con: duckdb.DuckDBPyConnection, data_path: str) -> list[LiveFile]:
    """Every live data and delete file of ``TABLES`` as the catalog lists it."""
    found: list[LiveFile] = []
    for full in TABLES:
        schema, leaf = full.removeprefix("lake.").rsplit(".", 1)
        for data, size, footer, delete, delete_size, delete_footer in con.execute(
            "select data_file, data_file_size_bytes, data_file_footer_size, delete_file, "
            "delete_file_size_bytes, delete_file_footer_size "
            "from ducklake_list_files('lake', ?, schema => ?)",
            [leaf, schema],
        ).fetchall():
            if isinstance(data, str) and isinstance(size, int) and isinstance(footer, int):
                found.append(LiveFile(data.removeprefix(data_path), full, size, "data", footer))
            if (
                isinstance(delete, str)
                and isinstance(delete_size, int)
                and isinstance(delete_footer, int)
            ):
                found.append(
                    LiveFile(
                        delete.removeprefix(data_path), full, delete_size, "delete", delete_footer
                    )
                )
    return found


def row_group_spans(
    con: duckdb.DuckDBPyConnection, data_path: str, files: list[LiveFile]
) -> dict[str, list[tuple[int, int]]]:
    """Per live data file (path under the data path), each row group's byte span ``[lo, hi)``.

    From ``parquet_metadata`` of the live files only: the first page of any column to the end of
    the last, which is what maps a fetched byte range to the row groups it reads.
    """
    spans: dict[str, list[tuple[int, int]]] = {}
    paths: list[str] = [data_path + f.path for f in files if f.kind == "data"]
    for file, lo, hi in con.execute(
        "select file_name, min(coalesce(nullif(dictionary_page_offset, 0), data_page_offset)), "
        "max(coalesce(nullif(dictionary_page_offset, 0), data_page_offset) "
        "+ total_compressed_size) from parquet_metadata(?) group by file_name, row_group_id "
        "order by file_name, row_group_id",
        [paths],
    ).fetchall():
        if isinstance(file, str) and isinstance(lo, int) and isinstance(hi, int):
            spans.setdefault(file.removeprefix(data_path), []).append((lo, hi))
    return spans


def table_stats(
    files: list[LiveFile],
    spans: dict[str, list[tuple[int, int]]],
) -> list[TableStats]:
    """The live layout of each table of ``TABLES``; ``rows`` and ``hash_sum`` are filled later."""
    stats: list[TableStats] = []
    for full in TABLES:
        data: list[LiveFile] = [f for f in files if f.table == full and f.kind == "data"]
        groups: list[tuple[int, int]] = [g for f in data for g in spans.get(f.path, [])]
        total: int = sum(f.size for f in data)
        stats.append(
            TableStats(
                table=full,
                files=len(data),
                delete_files=sum(1 for f in files if f.table == full and f.kind == "delete"),
                bytes=total,
                max_file_mib=round(max((f.size for f in data), default=0) / 2**20, 2),
                avg_file_mib=round(total / max(len(data), 1) / 2**20, 2),
                rows=0,
                row_groups=len(groups),
                max_row_group_mib=round(max((hi - lo for lo, hi in groups), default=0) / 2**20, 2),
                hash_sum="",
                hash_s=0.0,
            )
        )
    return stats


def fetched(
    log: list[tuple[str, int, int]],
    owner: dict[str, LiveFile],
    spans: dict[str, list[tuple[int, int]]],
) -> dict[str, Fetch]:
    """A server log of ``(path, start, length)`` as one ``Fetch`` per table.

    A row group counts as read when any request overlaps its span; the footer read, which starts
    after the last row group, never does.
    """
    out: dict[str, Fetch] = {}
    for table in dict.fromkeys(owner[p].table if p in owner else "unknown" for p, _, _ in log):
        mine: list[tuple[str, int, int]] = [
            r for r in log if (owner[r[0]].table if r[0] in owner else "unknown") == table
        ]
        groups: set[tuple[str, int]] = {
            (p, g)
            for p, start, length in mine
            for g, (lo, hi) in enumerate(spans.get(p, []))
            if start < hi and lo < start + length
        }
        out[table] = Fetch(
            files=len({p for p, _, _ in mine}),
            row_groups=len(groups),
            requests=len(mine),
            bytes=sum(n for _, _, n in mine),
            span_bytes=sum(spans[p][g][1] - spans[p][g][0] for p, g in groups),
        )
    return out


def run_queries(
    local: duckdb.DuckDBPyConnection,
    remote: duckdb.DuckDBPyConnection,
    owner: dict[str, LiveFile],
    spans: dict[str, list[tuple[int, int]]],
    queries: list[Query],
    *,
    warm_runs: int,
    fetch_runs: int,
) -> list[QueryResult]:
    """Each query: first run and ``warm_runs`` more on ``local``, then ``fetch_runs`` on ``remote``.

    The fetch run reported is the one of median ``bytes``, the bytes varying between runs.
    """
    results: list[QueryResult] = []
    for q in queries:
        times: list[float] = []
        sums: list[tuple[str, str]] = []
        rows: list[tuple[object, ...]] = []
        for _ in range(warm_runs + 1):
            started: float = time.monotonic()
            rows = local.execute(q.sql).fetchall()
            times.append(time.monotonic() - started)
            sums.append(checksums(rows))
        fetches: list[tuple[int, float, dict[str, Fetch], Fetch]] = []
        for _ in range(fetch_runs):
            RangeServer.fetched.clear()
            started = time.monotonic()
            remote.execute(q.sql).fetchall()
            http_s: float = time.monotonic() - started
            per_table: dict[str, Fetch] = fetched(list(RangeServer.fetched), owner, spans)
            fetches.append(
                (
                    sum(f["bytes"] for f in per_table.values()),
                    http_s,
                    per_table,
                    Fetch(
                        files=sum(f["files"] for f in per_table.values()),
                        row_groups=sum(f["row_groups"] for f in per_table.values()),
                        requests=sum(f["requests"] for f in per_table.values()),
                        bytes=sum(f["bytes"] for f in per_table.values()),
                        span_bytes=sum(f["span_bytes"] for f in per_table.values()),
                    ),
                )
            )
        _, http_s, touched, total = sorted(fetches, key=lambda f: f[0])[len(fetches) // 2]
        results.append(
            QueryResult(
                table=q.table,
                name=q.name,
                intent=q.intent,
                rows=len(rows),
                checksum=sums[0][0],
                ordered_checksum=sums[0][1],
                stable=all(s == sums[0] for s in sums),
                first_s=round(times[0], 3),
                warm_s=[round(t, 3) for t in times[1:]],
                median_s=round(statistics.median(times[1:] or times), 3),
                http_s=round(http_s, 3),
                bytes_runs=[f[0] for f in fetches],
                touched=touched,
                total=total,
            )
        )
        logger.info(
            f"{q.table.rsplit('.', 1)[1]}.{q.name}: {len(rows)} rows, first {times[0]:.2f} s, "
            f"median {results[-1]['median_s']:.2f} s, {total['files']} files, "
            f"{total['row_groups']} row groups, {total['bytes'] / 1e6:.2f} MB"
        )
    return results


def render(bench: Bench) -> str:
    """The run as markdown: the tables, then the queries."""
    by_table: dict[str, TableStats] = {t["table"]: t for t in bench["tables"]}
    out: list[str] = [
        f"# Lake layout benchmark: {bench['name']}",
        "",
        (
            f"Snapshot {bench['snapshot']}, started {bench['started']}, duckdb "
            f"{bench['duckdb_version']}, threads={bench['threads']} (fetch runs: "
            f"{bench['fetch_threads']}), "
            f"memory_limit={bench['memory_limit']}, first run + median of "
            f"{bench['warm_runs']} more, "
            f"peak RSS {bench['peak_rss_mib']} MiB, {bench['elapsed_s']} s."
        ),
        "",
        "## Tables",
        "",
        (
            "| table | files | delete files | MB | max MiB | avg MiB | rows | row groups | "
            "max rg MiB | sum(hash(row)) |"
        ),
        "|---|--:|--:|--:|--:|--:|--:|--:|--:|---|",
    ]
    out += [
        f"| {t['table'].removeprefix('lake.data.')} | {t['files']:,} | {t['delete_files']} | "
        f"{t['bytes'] / 1e6:,.1f} | {t['max_file_mib']} | {t['avg_file_mib']} | {t['rows']:,} | "
        f"{t['row_groups']:,} | {t['max_row_group_mib']} | {t['hash_sum']} |"
        for t in bench["tables"]
    ]
    out += [
        "",
        "## Queries",
        "",
        (
            "Files, row groups and MB are what a remote reader fetches from the query's own "
            "table (of the table's live total); `MB` is what the server sent (median of "
            "the fetch runs), `span MB` the touched row groups' whole size, all columns "
            "(stable); `+MB` is the other tables of a join. Times are wall seconds on the "
            "local files."
        ),
        "",
        (
            "| table | query | intent | rows | first s | median s | files | row groups | MB | "
            "span MB | +MB | checksum | stable |"
        ),
        "|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|---|---|",
    ]
    for r in bench["queries"]:
        own: Fetch = r["touched"].get(
            r["table"], Fetch(files=0, row_groups=0, requests=0, bytes=0, span_bytes=0)
        )
        t: TableStats = by_table[r["table"]]
        out.append(
            f"| {r['table'].removeprefix('lake.data.')} | {r['name']} | {r['intent']} | "
            f"{r['rows']:,} | {r['first_s']} | {r['median_s']} | {own['files']}/{t['files']} | "
            f"{own['row_groups']:,}/{t['row_groups']:,} | {own['bytes'] / 1e6:,.2f} | "
            f"{own['span_bytes'] / 1e6:,.2f} | "
            f"{(r['total']['bytes'] - own['bytes']) / 1e6:,.2f} | {r['checksum']} | "
            f"{'yes' if r['stable'] else 'NO'} |"
        )
    return "\n".join(out) + "\n"


def compare_md(before: Path, after: Path) -> str:
    """Two runs' JSON joined: identity of every table and query result, then time and fetch."""
    con: duckdb.DuckDBPyConnection = duckdb.connect()
    for view, path in (("b", before), ("a", after)):
        quoted: str = str(path).replace("'", "''")
        con.execute(f"create view {view} as select * from read_json('{quoted}')")  # noqa: S608
    out: list[str] = [
        f"# Lake layout comparison: {before.stem} -> {after.stem}",
        "",
        "## Tables",
        "",
        "| table | same rows+hash | files | MB | max MiB | avg MiB | row groups |",
        "|---|---|--:|--:|--:|--:|--:|",
    ]
    for row in con.execute(
        """
        with x as (select unnest(tables) as t from b), y as (select unnest(tables) as t from a)
        select x.t.table, x.t.rows = y.t.rows and x.t.hash_sum = y.t.hash_sum,
            x.t.files, y.t.files, x.t.bytes / 1e6, y.t.bytes / 1e6,
            x.t.max_file_mib, y.t.max_file_mib, x.t.avg_file_mib, y.t.avg_file_mib,
            x.t.row_groups, y.t.row_groups
        from x join y on x.t.table = y.t.table order by x.t.table
        """
    ).fetchall():
        name, same, f0, f1, b0, b1, m0, m1, v0, v1, g0, g1 = row
        out.append(
            f"| {str(name).removeprefix('lake.data.')} | {'yes' if same else 'NO'} | "
            f"{f0:,} -> {f1:,} | {b0:,.1f} -> {b1:,.1f} | {m0} -> {m1} | {v0} -> {v1} | "
            f"{g0:,} -> {g1:,} |"
        )
    out += [
        "",
        "## Queries",
        "",
        (
            "| table | query | intent | same result | median s | files | row groups | MB fetched | "
            "span MB |"
        ),
        "|---|---|---|---|--:|--:|--:|--:|--:|",
    ]
    for row in con.execute(
        """
        with x as (select unnest(queries) as q from b), y as (select unnest(queries) as q from a)
        select x.q.table, x.q.name, x.q.intent, x.q.checksum = y.q.checksum,
            x.q.median_s, y.q.median_s, x.q."total".files, y."q"."total".files,
            x.q."total".row_groups, y.q."total".row_groups,
            x.q."total".bytes / 1e6, y.q."total".bytes / 1e6,
            x.q."total".span_bytes / 1e6, y.q."total".span_bytes / 1e6
        from x join y on x.q.table = y.q.table and x.q.name = y.q.name
        """
    ).fetchall():
        table, name, intent, same, t0, t1, f0, f1, g0, g1, b0, b1, s0, s1 = row
        out.append(
            f"| {str(table).removeprefix('lake.data.')} | {name} | {intent} | "
            f"{'yes' if same else 'NO'} | {t0} -> {t1} | {f0:,} -> {f1:,} | "
            f"{g0:,} -> {g1:,} | {b0:,.2f} -> {b1:,.2f} | "
            f"{s0:,.2f} -> {s1:,.2f} |"
        )
    return "\n".join(out) + "\n"


app: Final = App(
    name="layout_bench",
    help="Benchmark the lake's QCEW and HMDA clean tables: layout, identity, timing, fetches.",
    default_parameter=Parameter(negative_iterable=(), negative_bool=()),
)


@app.default
def bench(
    *,
    name: str = "baseline",
    out: Path = BENCH_DIR,
    compare: Path | None = None,
    threads: int = 8,
    fetch_threads: int = 1,
    fetch_runs: int = 3,
    memory_limit: str = "8GB",
    warm_runs: int = 5,
    only: Annotated[list[str], Parameter(name="--only")] = [],  # noqa: B006 cyclopts reads it
    skip_hash: bool = False,
) -> None:
    """Measure the lake as it is now (read-only) into ``<out>/<name>.json`` and ``<name>.md``.

    Run from the repo root with the lake's .env loaded, nothing else heavy running.

    Parameters
    ----------
    name
        The run's name: ``baseline`` before a layout change, ``optimised`` after.
    out
        The directory the reports are written to.
    compare
        A earlier run's JSON: also write ``<out>/<name>-vs-<its name>.md``, joining the two.
    threads, memory_limit
        DuckDB's, fixed for the run and recorded in the report.
    fetch_threads
        Threads of the connection that measures the fetches. One, as a browser's DuckDB reads.
    fetch_runs
        Fetch measurements per query. The files and row groups are the same on every run, the
        bytes are not (DuckDB's read-ahead: 221 and 136 MB for one query, 1 thread), so the
        median run is reported and ``span_bytes`` gives the stable figure.
    warm_runs
        Timed runs after the first.
    only
        Restrict the run to the tables whose name contains this, repeatable (a trial run).
    skip_hash
        Skip ``sum(hash(row))`` of each table (a trial run).
    """
    began: float = time.monotonic()
    out.mkdir(parents=True, exist_ok=True)
    tmp: Path = out / f"tmp-{name}"
    tmp.mkdir(exist_ok=True)
    with open_lake("read") as pin:
        ((snapshot,),) = pin.execute("select id from ducklake_current_snapshot('lake')").fetchall()
        ((data_path,),) = pin.execute(
            "select value from __ducklake_metadata_lake.ducklake_metadata where key = 'data_path'"
        ).fetchall()
    if not isinstance(snapshot, int) or not isinstance(data_path, str):
        raise TypeError("the lake's snapshot or data_path has an unexpected type")
    root: Path = Path(data_path).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"{root}: run from the repo root, the lake's data_path is relative")
    queries: list[Query] = [q for q in QUERIES if not only or any(o in q.table for o in only)]
    logger.info(f"snapshot {snapshot}, data {root}, {len(queries)} queries, threads={threads}")
    local: duckdb.DuckDBPyConnection = connect(
        snapshot, threads=threads, memory_limit=memory_limit, tmp=tmp
    )
    files: list[LiveFile] = [
        f for f in live_files(local, data_path) if not only or any(o in f.table for o in only)
    ]
    spans: dict[str, list[tuple[int, int]]] = row_group_spans(local, data_path, files)
    owner: dict[str, LiveFile] = {f.path: f for f in files}
    stats: list[TableStats] = [
        t for t in table_stats(files, spans) if not only or any(o in t["table"] for o in only)
    ]
    RangeServer.root = root
    server: ThreadingHTTPServer = ThreadingHTTPServer(("127.0.0.1", 0), RangeServer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        remote: duckdb.DuckDBPyConnection = connect(
            snapshot,
            threads=fetch_threads,
            memory_limit=memory_limit,
            tmp=tmp,
            data_url=f"http://127.0.0.1:{server.server_port}/",
        )
        results: list[QueryResult] = run_queries(
            local, remote, owner, spans, queries, warm_runs=warm_runs, fetch_runs=fetch_runs
        )
        remote.close()
    finally:
        server.shutdown()
        server.server_close()
    for t in stats:  # after the queries, so their first runs do not follow a full scan of the table
        started: float = time.monotonic()
        count, hashed = local.execute(
            f"select count(*), {'0' if skip_hash else 'sum(hash(t)::hugeint)'} "  # noqa: S608
            f"from {t['table']} t"
        ).fetchall()[0]
        t["rows"] = count if isinstance(count, int) else 0
        t["hash_sum"] = "" if skip_hash else str(hashed)
        t["hash_s"] = round(time.monotonic() - started, 1)
        logger.info(f"{t['table']}: {t['files']} files, {t['rows']:,} rows, {t['hash_s']} s")
    local.close()
    shutil.rmtree(tmp, ignore_errors=True)
    report: Bench = Bench(
        name=name,
        started=datetime.now(UTC).isoformat(timespec="seconds"),
        duckdb_version=duckdb.__version__,
        snapshot=snapshot,
        threads=threads,
        fetch_threads=fetch_threads,
        fetch_runs=fetch_runs,
        memory_limit=memory_limit,
        warm_runs=warm_runs,
        peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
        elapsed_s=round(time.monotonic() - began, 1),
        tables=stats,
        queries=results,
    )
    (out / f"{name}.json").write_text(json.dumps(report, indent=1))
    (out / f"{name}.md").write_text(render(report))
    logger.info(f"wrote {out / f'{name}.json'} and {out / f'{name}.md'}")
    if compare is not None:
        target: Path = out / f"{name}-vs-{compare.stem}.md"
        target.write_text(compare_md(compare, out / f"{name}.json"))
        logger.info(f"wrote {target}")


@app.command(name="compare")
def compare_runs(before: Path, after: Path, /) -> None:
    """Print the markdown comparison of two runs' JSON files."""
    print(compare_md(before, after))


if __name__ == "__main__":
    app()
