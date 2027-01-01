"""Every raw row landed again: the clean tables say what they said, only the lineage has moved."""

from collections.abc import Callable

import polars as pl
import pytest
from test_clean_orcl_accounts import FIGURES, PENALTIES

from dd_clean import cli
from dd_clean.orcl.rcl import _accounts
from duckdata import AS_AT_DATE, EFFECTIVE_DATE, LINEAGE, SOURCED_AT, open_lake, tables
from duckdata.registry import KnownDatasetName, LayerName, table

type Execute = Callable[[str], object]


def _names(layer: LayerName, dataset: KnownDatasetName) -> list[str]:
    with open_lake() as con:
        return [table(layer, dataset, name) for name in tables(con, layer, dataset)]


@pytest.mark.parametrize(
    "dataset",
    [
        "bls.ces",
        "fred.series",
        "gleif.golden_copy",
        "gleif.code_lists",
        "house.financial_disclosures",
        "senate.financial_disclosures",
        "house.gift_travel",
        "senate.gift_travel",
        "house.lobbying_disclosures",
        "house.disbursements",
        "house.members",
        "senate.members",
        "house.post_employment",
        "senate.post_employment",
        "house.foreign_travel",
        "senate.lobbying_disclosures",
        "house.disbursement_scans",
        "house.printed_financial_disclosures",
        "senate.disbursements",
        "orcl.rcl",
    ],
)
def test_rows_landed_again_change_nothing_but_the_lineage(
    lake: Execute,
    monkeypatch: pytest.MonkeyPatch,
    dataset: KnownDatasetName,
) -> None:
    monkeypatch.setattr(_accounts, "FIGURES", FIGURES)
    monkeypatch.setattr(_accounts, "PENALTIES", PENALTIES)

    def build() -> dict[str, tuple[pl.DataFrame, pl.DataFrame]]:
        """Each clean table's rows without their lineage, and the run its last row is from."""
        source, _, name = dataset.partition(".")
        cli.app([source, "build", name], result_action="return_value")
        with open_lake() as con:
            return {
                name: (
                    pl.DataFrame(
                        con.sql(f"select * exclude ({', '.join(LINEAGE)}) from {name} order by all")  # noqa: S608
                    ),
                    pl.DataFrame(con.sql(f"select max({SOURCED_AT}) as run from {name}")),  # noqa: S608
                )
                for name in _names("data", dataset)
            }

    before: dict[str, tuple[pl.DataFrame, pl.DataFrame]] = build()
    assert not any(rows.is_empty() for rows, _ in before.values())
    raw: list[str] = _names("raw", dataset)
    if dataset == "fred.series":  # built from both
        raw += _names("raw", "fred.catalog")
    for name in raw:
        # a day later in all; the day itself is a period's in CES, ORCL and an observation
        served: bool = dataset.startswith(("fred", "gleif")) and not name.endswith(".observations")
        lake(
            f"insert into {name} by name select * replace ("  # noqa: S608
            f"{EFFECTIVE_DATE} + {served:d} as {EFFECTIVE_DATE}, "
            f"{AS_AT_DATE} + interval {0 if dataset == 'orcl.rcl' else 1} day as {AS_AT_DATE}, "
            f"{SOURCED_AT} + interval 60 day as {SOURCED_AT}) from {name}"
        )
    after: dict[str, tuple[pl.DataFrame, pl.DataFrame]] = build()
    for name, (rows, run) in before.items():
        assert after[name][0].equals(rows), name
        assert after[name][1].equals(run.with_columns(pl.col("run").dt.offset_by("60d"))), name
